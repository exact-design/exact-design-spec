"""Turn a compiled bundle into a design spec someone can hand to an agent.

The bundle is a verification contract: shaped for gates, addressed by node id,
split across a manifest and one JSON file per screen. That is the right shape
for `validate` and the wrong shape for a person who wants to say "build this"
and paste something.

So this flattens the same evidence into one readable document. It invents
nothing and drops nothing measurable -- every position, size, colour and string
here came out of Figma through the collector and compiler, which is the whole
reason a spec written this way is worth more than a screenshot and a
description. What it adds is the structure a reader needs: the element tree in
parent/child order, each node's copy attached to the node that shows it, and
the hidden layers marked as "must not render" rather than silently dropped.

Whatever it cannot say is said to be missing: a screen that was never
collected, a value that was not compiled, a variable with no known name, text
that could not be read.

This is a one-way export. Nothing here is gated, and using it does not oblige
anyone to run a verification afterwards -- the node ids are carried along so
that staying with the harness remains possible, not so that it is required.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any

from .bundle import (
    ExportRefused,
    Selection,
    copy_entries,
    describe_screen,
    load_selection,
    require_complete,
    unreadable_text_ids,
)
from .util import resolve_output_file, write_json


FORMATS = ("md", "json")

# Properties whose absence and whose zero mean the same thing to whoever
# builds this. The compiler records them either way because a gate has to
# compare them; a reader drowning in `paddingTop: 0` learns nothing from them.
# Omitting these is stated in the document header, and `--all-properties`
# turns it off. The JSON export never omits anything.
ZERO_IS_ABSENT = frozenset(
    {
        "borderBottomWidth",
        "borderLeftWidth",
        "borderRadius",
        "borderRightWidth",
        "borderTopWidth",
        "borderWidth",
        "columnGap",
        "letterSpacing",
        "paddingBottom",
        "paddingLeft",
        "paddingRight",
        "paddingTop",
        "rowGap",
    }
)


def _is_noise(key: str, value: Any) -> bool:
    if isinstance(value, (list, dict)) and not value:
        return True
    if key in ZERO_IS_ABSENT and isinstance(value, (int, float)):
        return not isinstance(value, bool) and value == 0
    return False


class AccountingViolationsError(ExportRefused):
    """The bundle holds properties the compiler could not classify at all."""

    def __init__(self, violations: list[dict[str, Any]]) -> None:
        self.violations = violations
        shown = "; ".join(
            f'{item.get("screenNodeId")}/{item.get("nodeId")} '
            f'{item.get("key")}: {item.get("reason")}'
            for item in violations[:10]
        )
        more = (
            f" (and {len(violations) - 10} more)" if len(violations) > 10 else ""
        )
        super().__init__(
            f"refusing to export: {len(violations)} accounting violation(s) "
            "mean Figma returned properties the compiler could not classify, "
            "so the spec would silently omit them. Resolve them, or pass "
            f"--allow-incomplete to export anyway and list them in the spec. "
            f"{shown}{more}"
        )


def _accounting(screen: dict[str, Any]) -> dict[str, Any] | None:
    accounting = screen.get("propertyAccounting")
    return accounting if isinstance(accounting, dict) else None


def _tagged(screen: dict[str, Any], key: str) -> list[dict[str, Any]]:
    return [
        {"screenNodeId": screen.get("nodeId"), **item}
        for item in (_accounting(screen) or {}).get(key) or []
        if isinstance(item, dict)
    ]


def _elements(screen: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        element
        for element in screen.get("elements", [])
        if isinstance(element, dict) and element.get("nodeId")
    ]


def _is_hidden(element: dict[str, Any]) -> bool:
    return bool(element.get("effectiveHidden", element.get("hidden")))


def _excluded_nodes(screen: dict[str, Any], names: set[str]) -> dict[str, str]:
    """Node ids inside a named subtree, container included, with that name.

    The same vocabulary `excludedSubtreeNames` uses in gate config, for the
    same reason: a spec handed to an implementer should not ask them to build
    an iOS status bar. It differs in what it means -- the gate inverts the
    requirement to "must not render", while here the subtree simply is not
    part of what is being described.
    """

    if not names:
        return {}
    by_id = {element["nodeId"]: element for element in _elements(screen)}
    excluded: dict[str, str] = {}
    for node_id, element in by_id.items():
        cursor: dict[str, Any] | None = element
        seen: set[str] = set()
        while cursor is not None:
            current = cursor.get("nodeId")
            if not current or current in seen:
                break
            seen.add(current)
            if cursor.get("name") in names:
                excluded[node_id] = cursor["name"]
                break
            parent = cursor.get("parentNodeId")
            cursor = by_id.get(parent) if parent else None
    return excluded


def _without_excluded(
    screen: dict[str, Any], names: set[str]
) -> tuple[dict[str, Any], set[str]]:
    """The screen as this spec describes it, and the names that matched.

    Every reader downstream -- body, counts, JSON -- works from the result, so
    no two of them can disagree about which nodes are in. Accounting
    violations are the exception and always survive: a property nobody could
    classify is a defect in the evidence wherever it sits.
    """

    excluded = _excluded_nodes(screen, names)
    if not excluded:
        return screen, set()

    def kept(items: Any) -> list[Any]:
        return [
            item
            for item in items or []
            if not (isinstance(item, dict) and item.get("nodeId") in excluded)
        ]

    result = {
        **screen,
        "elements": kept(screen.get("elements")),
        "texts": kept(screen.get("texts")),
        "unreadableTextNodeIds": [
            node_id
            for node_id in unreadable_text_ids(screen)
            if node_id not in excluded
        ],
    }
    if isinstance(screen.get("copy"), list):
        result["copy"] = kept(screen["copy"])
    accounting = _accounting(screen)
    if accounting:
        result["propertyAccounting"] = {
            **accounting,
            "nodes": int(accounting.get("nodes") or 0) - len(excluded),
            **{
                key: kept(accounting.get(key))
                for key in (
                    "unsupported",
                    "specGaps",
                    "unresolvedTokenBindings",
                    "nonRenderingNodes",
                    "unverifiedImageFills",
                )
            },
        }
    return result, set(excluded.values())


def _property_kinds(screen: dict[str, Any]) -> tuple[set[str], set[str]]:
    """The (compiled, preserved) property kinds of the nodes on this screen."""

    accounting = _accounting(screen) or {}
    sets = accounting.get("kindSets")
    if not isinstance(sets, list):
        return (
            set(accounting.get("compiled") or []),
            set(accounting.get("preservedOpaque") or []),
        )
    used = {element.get("kindSet") for element in _elements(screen)}
    compiled: set[str] = set()
    preserved: set[str] = set()
    for index, kinds in enumerate(sets):
        if index in used:
            compiled.update(kinds.get("compiled", []))
            preserved.update(kinds.get("preservedOpaque", []))
    return compiled, preserved


def _variables(element: dict[str, Any]) -> list[dict[str, Any]]:
    """Every variable bound on an element; `name` is None when unresolved."""

    ids = element.get("tokenBindings") or {}
    names = element.get("resolvedTokens") or {}
    return [
        {"property": key, "variableId": ids.get(key), "name": names.get(key)}
        for key in {**ids, **names}
    ] + list(element.get("variableBindings") or [])


def _fidelity(screens: list[dict[str, Any]]) -> dict[str, Any]:
    """Count what the compiler did with every property, for the spec header."""

    accounted = [screen for screen in screens if _accounting(screen)]
    compiled: set[str] = set()
    opaque: set[str] = set()
    for screen in accounted:
        own_compiled, own_opaque = _property_kinds(screen)
        compiled |= own_compiled
        opaque |= own_opaque

    def gather(key: str) -> list[dict[str, Any]]:
        return [item for screen in accounted for item in _tagged(screen, key)]

    return {
        "accounted": len(accounted) == len(screens) and bool(screens),
        "screensWithoutAccounting": len(screens) - len(accounted),
        "nodes": sum(
            int((_accounting(screen) or {}).get("nodes") or 0) for screen in accounted
        ),
        "compiledProperties": len(compiled),
        "notCompiled": gather("unsupported") + gather("specGaps"),
        "preservedOpaqueProperties": len(opaque),
        "accountingViolations": gather("violations"),
        "imageFillsNotDownloaded": gather("unverifiedImageFills"),
        "unresolvedVariables": [
            {
                "screenNodeId": screen.get("nodeId"),
                "nodeId": element["nodeId"],
                "property": item.get("property"),
                "variableId": item.get("variableId"),
            }
            for screen in screens
            for element in _elements(screen)
            for item in _variables(element)
            if not item.get("name")
        ],
        "unreadableTextNodes": [
            {"screenNodeId": screen.get("nodeId"), "nodeId": node_id}
            for screen in screens
            for node_id in unreadable_text_ids(screen)
        ],
    }


def export_design(
    bundle_dir: Path,
    output_path: Path,
    *,
    format: str = "md",
    screen_ids: list[str] | None = None,
    all_properties: bool = False,
    exclude_names: list[str] | None = None,
    allow_incomplete: bool = False,
) -> dict[str, Any]:
    """Write one self-contained design spec for a whole bundle, or some screens.

    Refuses, unless ``allow_incomplete`` is set, when a selected screen was
    never collected, when there is no screen at all, or when a selected screen
    has accounting violations (properties Figma returned that the compiler
    could not classify). With it set, the spec lists them.

    The returned summary has a `notes` list: what the document says about its
    own coverage, for a caller that only looks at the terminal.
    """

    if format not in FORMATS:
        raise ValueError(f"Unsupported export format: {format!r}")

    selection = load_selection(bundle_dir, screen_ids)
    require_complete(
        selection, filtered=bool(screen_ids), allow_incomplete=allow_incomplete
    )
    violations = [
        item for screen in selection.screens for item in _tagged(screen, "violations")
    ]
    if violations and not allow_incomplete:
        raise AccountingViolationsError(violations)

    excluded_names = set(exclude_names or [])
    screens: list[dict[str, Any]] = []
    matched: set[str] = set()
    for screen in selection.screens:
        kept, names = _without_excluded(screen, excluded_names)
        screens.append(kept)
        matched |= names
    unmatched = sorted(excluded_names - matched)
    fidelity = _fidelity(screens)
    coverage = _coverage(selection)

    output_path = resolve_output_file(output_path)
    if format == "json":
        write_json(
            output_path,
            _json_document(
                selection.manifest, screens, fidelity, coverage, sorted(excluded_names)
            ),
        )
    else:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            _markdown_document(
                selection.manifest,
                screens,
                fidelity,
                coverage,
                all_properties=all_properties,
                excluded=(sorted(matched), unmatched),
            ),
            encoding="utf-8",
        )

    return {
        "fidelity": {
            "compiledProperties": fidelity["compiledProperties"],
            "notCompiled": len(fidelity["notCompiled"]),
            "preservedOpaqueProperties": fidelity["preservedOpaqueProperties"],
            "accountingViolations": len(fidelity["accountingViolations"]),
            "unresolvedVariables": len(fidelity["unresolvedVariables"]),
            "unreadableTextNodes": len(fidelity["unreadableTextNodes"]),
        },
        "screens": len(screens),
        "screensInBundle": selection.total,
        "missingScreens": selection.missing,
        "elements": sum(len(_elements(screen)) for screen in screens),
        "texts": sum(len(copy_entries(screen)) for screen in screens),
        "format": format,
        "output": str(output_path),
        "notes": _coverage_lines(coverage, markdown=False)
        + [f"--exclude {name!r} matched no layer" for name in unmatched],
    }


# ---- coverage ---------------------------------------------------------------


def _coverage(selection: Selection) -> dict[str, Any]:
    return {
        "screens": len(selection.screens),
        "screensInBundle": selection.total,
        "missingScreens": selection.missing,
        "unselectedScreensWithProblems": selection.unselected_problems,
        "collectionComplete": selection.collection_complete,
    }


def _coverage_lines(coverage: dict[str, Any], *, markdown: bool) -> list[str]:
    """Say what this spec does not cover, for the document and for stderr."""

    covered, total = coverage["screens"], coverage["screensInBundle"]
    lines = []
    if covered < total:
        lines.append(f"This spec covers {covered} of {total} screens.")
    bullet = "- " if markdown else ""
    if coverage["missingScreens"]:
        if markdown:
            lines.append(
                "⚠ **This spec is incomplete.** These screens were requested but "
                "never collected, so nothing about them is below:"
            )
        lines.extend(
            f"{bullet}missing screen {describe_screen(item)}: {item.get('reason')}"
            for item in coverage["missingScreens"]
        )
    if coverage["unselectedScreensWithProblems"]:
        if markdown:
            lines.append("Screens left out of this spec that have problems of their own:")
        lines.extend(
            f"{bullet}screen {describe_screen(item)} is not in this spec, and is "
            f"incomplete: {item['problem']}"
            for item in coverage["unselectedScreensWithProblems"]
        )
    if not coverage["collectionComplete"]:
        lines.append(
            "⚠ The collection did not declare its evidence complete, without "
            "naming a missing screen."
        )
    return lines


# ---- markdown ---------------------------------------------------------------


def _quote(value: Any) -> str:
    """A string as a JSON literal, with every invisible character escaped.

    Plain JSON leaves a no-break space or a Unicode line separator as is,
    where a reader cannot tell it from a space or does not see it at all.
    """

    return "".join(
        json.dumps(character)[1:-1]
        if character != " " and unicodedata.category(character) in _INVISIBLE
        else character
        for character in json.dumps(value, ensure_ascii=False)
    )


_INVISIBLE = frozenset({"Cc", "Cf", "Co", "Cs", "Zl", "Zp", "Zs"})


def _inline(value: Any) -> str:
    """A layer name on one line."""

    return " ".join(str(value).split())


def _children_by_parent(
    screen: dict[str, Any],
) -> tuple[dict[Any, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Group elements under their parent, and return the roots.

    An element whose `parentNodeId` names a node the screen does not contain is
    a root here rather than being dropped: the compiler records the parent it
    saw in Figma, and a subtree collected without its container is still part
    of the design.
    """

    elements = _elements(screen)
    known = {element["nodeId"] for element in elements}
    children: dict[Any, list[dict[str, Any]]] = {}
    roots: list[dict[str, Any]] = []
    for element in elements:
        parent = element.get("parentNodeId")
        if parent and parent in known:
            children.setdefault(parent, []).append(element)
        else:
            roots.append(element)
    return children, roots


def _format_value(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return _inline(value)


def _rect_text(element: dict[str, Any]) -> str:
    rect = element.get("rect")
    if not isinstance(rect, dict):
        return "no position recorded"
    parts = []
    width, height = rect.get("width"), rect.get("height")
    if width is not None or height is not None:
        parts.append(
            f"{_format_value(width) if width is not None else '?'}"
            f"×{_format_value(height) if height is not None else '?'}"
        )
    x, y = rect.get("x"), rect.get("y")
    if x is not None or y is not None:
        parts.append(
            f"at ({_format_value(x) if x is not None else '?'}, "
            f"{_format_value(y) if y is not None else '?'})"
        )
    return " ".join(parts) or "no position recorded"


def _style_lines(
    style: Any, variables: list[dict[str, Any]], *, all_properties: bool
) -> list[str]:
    """One line per style value, then the variables no printed line carries."""

    by_property = {item.get("property"): item for item in variables}
    lines = []
    printed = set()
    for key, value in sorted((style if isinstance(style, dict) else {}).items()):
        if value is None:
            continue
        variable = by_property.get(key)
        if not all_properties and not variable and _is_noise(key, value):
            continue
        printed.add(key)
        suffix = f"  ({_variable_text(variable)})" if variable else ""
        lines.append(f"{key}: {_format_value(value)}{suffix}")
    lines.extend(
        f"{item.get('property')}: {_variable_text(item)}"
        for item in variables
        if item.get("property") not in printed
    )
    return lines


def _variable_text(item: dict[str, Any]) -> str:
    if item.get("name"):
        return f"design token: {item['name']}"
    return f"⚠ unresolved variable: {item.get('variableId')}"


def _gap_line(kind: str, item: dict[str, Any]) -> str:
    return f'⚠ {kind}: {item.get("key")} — {item.get("reason")}; see evidence'


def _gaps_by_node(screen: dict[str, Any]) -> dict[str, list[str]]:
    gaps: dict[str, list[str]] = {}

    def add(kind: str, item: dict[str, Any]) -> None:
        gaps.setdefault(str(item.get("nodeId")), []).append(_gap_line(kind, item))

    for kind, key in (
        ("Not compiled", "unsupported"),
        ("Not compiled", "specGaps"),
        ("Accounting violation", "violations"),
    ):
        for item in _tagged(screen, key):
            add(kind, item)
    for item in _tagged(screen, "unverifiedImageFills"):
        add(
            "Image fill not downloaded",
            {
                **item,
                "key": "fills",
                "reason": f'IMAGE fill (imageRef {item.get("imageRef")}) '
                "was not fetched",
            },
        )
    for node_id in unreadable_text_ids(screen):
        add(
            "Text not readable",
            {
                "nodeId": node_id,
                "key": "characters",
                "reason": "this text node came back without readable characters",
            },
        )
    return gaps


# Stated, never dropped: a layer hidden in the design is a requirement that the
# implementation not paint it, and a reader who never sees it cannot honour
# that. The last two are not switched off, they just paint nothing themselves.
_HIDDEN_TEXT = "hidden in the design — must not render"
_NON_RENDERING_TEXT = {
    "mask": "a mask, paints nothing itself — must not render as a layer",
    "boolean-operand": (
        "an input of the boolean shape above — must not render as a layer"
    ),
}


def _element_block(
    element: dict[str, Any],
    children: dict[Any, list[dict[str, Any]]],
    copy: dict[str, list[dict[str, Any]]],
    depth: int,
    *,
    all_properties: bool,
    gaps: dict[str, list[str]],
) -> list[str]:
    pad = "  " * depth
    node_id = element["nodeId"]
    name = _inline(element.get("name") or "(unnamed)")
    kind = element.get("figmaType") or element.get("type") or "node"
    hidden = _is_hidden(element)
    header = f"{pad}- **{name}** `{node_id}` · {kind} · {_rect_text(element)}"
    if hidden:
        reason = _NON_RENDERING_TEXT.get(element.get("hiddenReason"), _HIDDEN_TEXT)
        header += f" · **{reason}**"
    lines = [header]

    # Values the compiler knew about but could not express. Stated on the
    # node, because a spec that stays silent about a gradient it could not
    # compile tells the implementer there was none.
    lines.extend(f"{pad}  - {line}" for line in gaps.get(node_id, []))

    for text in copy.get(node_id, []):
        prop = text.get("property", "textContent")
        label = "text" if prop == "textContent" else prop
        lines.append(f'{pad}  - {label}: {_quote(text.get("value"))}')

    variables = _variables(element)
    if not hidden or all_properties:
        omitted = element.get("specOmittedStyle") or []
        style = {
            key: value
            for key, value in (
                element.get("hiddenStyle" if hidden else "style") or {}
            ).items()
            if key not in omitted
        }
        sections = (
            (
                "style (hidden layer)" if hidden else "style",
                _style_lines(style, variables, all_properties=all_properties),
            ),
            (
                "also set in Figma",
                [
                    f"{key}: {_format_value(value)}"
                    for key, value in sorted(
                        (element.get("specProperties") or {}).items()
                    )
                ],
            ),
            (
                "text ranges (end exclusive; unlisted values and characters use "
                "the style above)",
                [_range_line(item) for item in element.get("textRanges") or []],
            ),
        )
    else:
        sections = (
            (
                "variables",
                _style_lines(
                    None,
                    [item for item in variables if not item.get("name")],
                    all_properties=False,
                ),
            ),
        )
    for title, section in sections:
        if section:
            lines.append(f"{pad}  - {title}")
            lines.extend(f"{pad}    - {line}" for line in section)

    for child in children.get(node_id, []):
        lines.extend(
            _element_block(
                child, children, copy, depth + 1,
                all_properties=all_properties,
                gaps=gaps,
            )
        )
    return lines


def _range_line(item: dict[str, Any]) -> str:
    style = "; ".join(
        f"{key}: {_format_value(value)}"
        for key, value in sorted((item.get("style") or {}).items())
    )
    return (
        f"{item.get('start')}-{item.get('end')} {_quote(item.get('text'))} — "
        f"{style or 'see the warnings on this node'}"
    )


def _screen_section(screen: dict[str, Any], *, all_properties: bool) -> list[str]:
    name = _inline(screen.get("name") or "(unnamed screen)")
    lines = [f'## {name}  `{screen.get("nodeId")}`', ""]
    evidence = screen.get("canonicalEvidence")
    if isinstance(evidence, dict) and evidence.get("path"):
        lines.append(f'Raw evidence: `{evidence["path"]}`')
        lines.append("")

    viewport = screen.get("viewport")
    if isinstance(viewport, dict) and (
        viewport.get("width") or viewport.get("height")
    ):
        lines.append(
            f'Viewport: {_format_value(viewport.get("width"))}'
            f' × {_format_value(viewport.get("height"))}'
        )
        lines.append("")

    children, roots = _children_by_parent(screen)
    copy: dict[str, list[dict[str, Any]]] = {}
    for entry in copy_entries(screen):
        copy.setdefault(entry["nodeId"], []).append(entry)
    gaps = _gaps_by_node(screen)
    if roots:
        for root in roots:
            lines.extend(
                _element_block(
                    root, children, copy, 0,
                    all_properties=all_properties,
                    gaps=gaps,
                )
            )
    else:
        lines.append("_This screen has no elements in this spec._")
    lines.append("")
    rendered = {element["nodeId"] for element in _elements(screen)}
    stray = [
        f"- `{node_id}` {line}"
        for node_id, node_lines in sorted(gaps.items())
        if node_id not in rendered
        for line in node_lines
    ]
    if stray:
        lines.append("Gaps on nodes that are not in the element tree above:")
        lines.extend(stray)
        lines.append("")

    assets = [
        asset for asset in screen.get("assets", []) if isinstance(asset, dict)
    ]
    if assets:
        lines.append("### Assets")
        lines.append("")
        for asset in assets:
            local = asset.get("localPath")
            where = f" — `{local}`" if local else ""
            lines.append(f'- `{asset.get("variable")}`{where}')
        lines.append("")
    return lines


def _fidelity_section(fidelity: dict[str, Any], screens: int) -> list[str]:
    lines = ["## Fidelity", ""]
    unaccounted = fidelity["screensWithoutAccounting"]
    if unaccounted:
        lines.append(
            "This bundle has no per-property accounting for "
            f"{unaccounted} screen(s) (MCP evidence only), so this document "
            "cannot say what was left uncompiled there. Compile from REST "
            "evidence for a complete account."
        )
        lines.append("")
    not_compiled = fidelity["notCompiled"]
    violations = fidelity["accountingViolations"]
    images = fidelity["imageFillsNotDownloaded"]
    variables = fidelity["unresolvedVariables"]
    unreadable = fidelity["unreadableTextNodes"]
    if unaccounted < screens:
        lines.append(
            f'- Compiled: {fidelity["compiledProperties"]} property kinds across '
            f'{fidelity["nodes"]} nodes; values below are exact.'
        )
        lines.append(
            f"- Not compiled: {len(not_compiled)}"
            + (
                " — each is marked `⚠ Not compiled` on its node; implement it "
                "from the raw evidence."
                if not_compiled
                else ""
            )
        )
        lines.append(
            f'- Preserved opaque: {fidelity["preservedOpaqueProperties"]} property '
            "kinds kept verbatim in the evidence. Metadata is not repeated here; "
            "one that changes the result is stated on its node unless it has "
            "its default value."
        )
        lines.append(
            f"- Accounting violations: {len(violations)}"
            + (
                " — **this spec is incomplete**; each is marked "
                "`⚠ Accounting violation` on its node."
                if violations
                else ""
            )
        )
    if images:
        lines.append(
            f"- Image fills not downloaded: {len(images)} — marked on their nodes."
        )
    if variables:
        lines.append(
            f"- Unresolved variables: {len(variables)} — the value is exact, only "
            "the token name is unknown; the variable id is on the node. Compile "
            "with `--variable-defs` to name them."
        )
    if unreadable:
        lines.append(
            f"- Unreadable text nodes: {len(unreadable)} — **their copy is "
            "missing from this spec**."
        )
    if lines[-1]:
        lines.append("")
    for title, items in (
        ("Accounting violations:", violations),
        ("Not compiled:", not_compiled),
        (
            "Unreadable text nodes:",
            [
                {**item, "key": "characters", "reason": "not readable"}
                for item in unreadable
            ],
        ),
    ):
        if items:
            lines.append(title)
            lines.extend(
                f'- `{item.get("nodeId")}` {item.get("key")}: {item.get("reason")}'
                for item in items
            )
            lines.append("")
    return lines


def _markdown_document(
    manifest: dict[str, Any],
    screens: list[dict[str, Any]],
    fidelity: dict[str, Any],
    coverage: dict[str, Any],
    *,
    all_properties: bool,
    excluded: tuple[list[str], list[str]],
) -> str:
    feature = manifest.get("featureId") or "(unnamed feature)"
    lines = [
        f"# Design spec — {feature}",
        "",
        "Every number and string below was read from Figma by the collector "
        "and compiled without interpretation, so it is the design, not a "
        "description of it. Positions are in CSS pixels; `x`/`y` are relative "
        "to the screen frame.",
        "",
        "Text is written as a JSON string: `\\n` is a line break, `\\u2028` a "
        "Figma line separator, `\\u00a0` a no-break space, and spaces next to "
        "the quotes belong to the text. Under \"also set in Figma\", names CSS "
        "has are CSS; the others are Figma's own names and values.",
        "",
        f"Screens: {len(screens)}",
        "",
    ]
    notes = _coverage_lines(coverage, markdown=True)
    if notes:
        lines.extend([*notes, ""])
    lines.extend(_fidelity_section(fidelity, len(screens)))
    matched, unmatched = excluded
    if matched:
        lines.append(
            "Excluded from this spec: "
            + ", ".join(f"`{name}`" for name in matched)
            + " and everything inside them."
        )
        lines.append("")
    if unmatched:
        lines.append(
            "Asked to exclude, but no layer has this name: "
            + ", ".join(f"`{name}`" for name in unmatched)
            + "."
        )
        lines.append("")
    if not all_properties:
        lines.append(
            "Omitted for readability: empty effect lists, spacing or border "
            "properties whose value is zero, and the style of hidden layers. "
            "Nothing else that was compiled is left out; `--all-properties`, or "
            "`--format json`, gives every compiled property."
        )
        lines.append("")
    sources = {
        screen.get("evidenceSource")
        for screen in screens
        if screen.get("evidenceSource")
    }
    if sources:
        lines.append(f'Evidence: {", ".join(sorted(sources))}')
        lines.append("")
    for screen in screens:
        lines.extend(_screen_section(screen, all_properties=all_properties))
    return "\n".join(lines).rstrip() + "\n"


# ---- json -------------------------------------------------------------------


def _json_document(
    manifest: dict[str, Any],
    screens: list[dict[str, Any]],
    fidelity: dict[str, Any],
    coverage: dict[str, Any],
    excluded: list[str],
) -> dict[str, Any]:
    """The same content, for an agent that would rather parse than read."""

    exported = []
    for screen in screens:
        copy: dict[str, list[dict[str, Any]]] = {}
        for entry in copy_entries(screen):
            copy.setdefault(entry["nodeId"], []).append(entry)
        elements = []
        for element in _elements(screen):
            omitted = element.get("specOmittedStyle") or []
            elements.append(
                {
                    "nodeId": element["nodeId"],
                    "name": element.get("name"),
                    "type": element.get("figmaType") or element.get("type"),
                    "parentNodeId": element.get("parentNodeId"),
                    "mustNotRender": _is_hidden(element),
                    "hiddenReason": element.get("hiddenReason"),
                    "rect": element.get("rect"),
                    **{
                        key: {
                            name: value
                            for name, value in (element.get(key) or {}).items()
                            if name not in omitted
                        }
                        for key in ("style", "hiddenStyle")
                    },
                    "properties": element.get("specProperties") or {},
                    "textRanges": element.get("textRanges") or [],
                    "designTokens": element.get("resolvedTokens") or {},
                    "variables": _variables(element),
                    "copy": [
                        {
                            "property": text.get("property", "textContent"),
                            "value": text.get("value"),
                        }
                        for text in copy.get(element["nodeId"], [])
                    ],
                }
            )
        exported.append(
            {
                "nodeId": screen.get("nodeId"),
                "name": screen.get("name"),
                "viewport": screen.get("viewport"),
                "evidenceSource": screen.get("evidenceSource"),
                "elements": elements,
                "assets": screen.get("assets") or [],
            }
        )
    return {
        "schemaVersion": "1.0",
        "featureId": manifest.get("featureId"),
        "coverage": coverage,
        "excludedLayerNames": excluded,
        "fidelity": fidelity,
        "screens": exported,
    }
