"""Turn a compiled bundle into a design spec someone can hand to an agent.

The bundle is a verification contract: shaped for gates, addressed by node id,
split across a manifest and one JSON file per screen. That is the right shape
for `validate` and the wrong shape for a person who wants to say "build this"
and paste something.

So this writes the same evidence as one readable document. It invents nothing:
every position, size, color and string here came out of Figma through the
collector and compiler, which is the whole reason a spec written this way is
worth more than a screenshot and a description. The layers themselves are
written by `spec_lines`, one line each; this module adds what a reader needs
before them -- what to export, what is missing, how to read the lines.

Whatever it cannot say is said to be missing: a screen that was never
collected, a value CSS has no words for, a property this version does not
know, text that could not be read.

This is a one-way export. Nothing here is gated, and using it does not oblige
anyone to run a verification afterwards.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from . import __version__
from .bundle import (
    Selection,
    copy_entries,
    describe_screen,
    load_selection,
    require_complete,
    unreadable_text_ids,
)
from .css_values import fmt
from .spec_lines import (
    GRID_KEYS,
    NO_VALUE,
    Line,
    Options,
    ScreenWriter,
    raw_json,
    render,
)
from .spec_properties import visible_paints
from .spec_tree import READ_STYLE_KEYS, Node, style_variables
from .util import resolve_output_file, write_json


FORMATS = ("md", "json")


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


def _tokens(element: dict[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    """The element's (variable ids, variable names) by compiled CSS property.

    The gated contract keeps one color per box and the first variable of the
    paint list, which belong to different paints when several are stacked. Here
    the variable is the one on the paint whose color is shown.
    """

    ids = dict(element.get("tokenBindings") or {})
    names = dict(element.get("resolvedTokens") or {})
    fills = visible_paints((element.get("figma") or {}).get("fills"))
    solids = [paint for _, paint in fills if paint.get("type") == "SOLID"]
    if len(fills) > 1 and solids:
        own = (solids[-1].get("boundVariables") or {}).get("color") or {}
        for key in ("backgroundColor", "color"):
            if key in ids and ids[key] != own.get("id"):
                del ids[key]
                names.pop(key, None)
    return ids, names


def _variables(element: dict[str, Any]) -> list[dict[str, Any]]:
    """Every variable bound on an element; `name` is None when unresolved."""

    ids, names = _tokens(element)
    return [
        {"property": key, "variableId": ids.get(key), "name": names.get(key)}
        for key in {**ids, **names}
    ] + list(element.get("variableBindings") or [])


def _variable_names(screens: list[dict[str, Any]]) -> dict[str, str]:
    """Variable id -> name, for the ids whose name is known."""

    names = {}
    for screen in screens:
        for element in _elements(screen):
            resolved = element.get("resolvedTokens") or {}
            for key, variable_id in style_variables(element).items():
                if key in resolved:
                    names[variable_id] = resolved[key]
            for item in element.get("variableBindings") or []:
                if item.get("name"):
                    names[item["variableId"]] = item["name"]
    return names


# ---- what the compiler could not place ----------------------------------------


def _is_binding(item: dict[str, Any]) -> bool:
    """A variable binding names a value; it is never a missing one."""

    key = str(item.get("key"))
    return key.startswith("boundVariables.") or (
        key == "boundVariables" and str(item.get("reason")).startswith("binding for ")
    )


def _values_at(holder: Any, path: str) -> list[Any]:
    """Every value at an accounting path such as `fills[].gradientStops[].glow`."""

    found = [holder]
    for step in path.split("."):
        key = step.rstrip("[]")
        found = [item[key] for item in found if isinstance(item, dict) and key in item]
        if step.endswith("[]"):
            found = [item for items in found if isinstance(items, list) for item in items]
    return found


def _unknown_properties(screen: dict[str, Any]) -> dict[str, list[tuple[str, Any]]]:
    """Node id -> (property path, raw value) of what no table here knows."""

    sources = {element["nodeId"]: element.get("figma") for element in _elements(screen)}
    unknown: dict[str, list[tuple[str, Any]]] = {}
    for item in _tagged(screen, "violations"):
        node_id, key = str(item.get("nodeId")), str(item.get("key"))
        if _is_binding(item) or key in GRID_KEYS:
            continue
        listed = unknown.setdefault(node_id, [])
        if key in (known for known, _ in listed):
            continue
        values = _values_at(sources.get(node_id), key)
        listed.append((key, values[0] if len(values) == 1 else values or NO_VALUE))
    return unknown


def _gaps_without_source(screen: dict[str, Any]) -> dict[str, list[str]]:
    """The compiler's own notes on elements that keep no Figma properties.

    Bundles from an older version have only the compiled style, which cannot
    show what was left out of it.
    """

    gaps: dict[str, list[str]] = {}
    for element in _elements(screen):
        if isinstance(element.get("figma"), dict):
            continue
        listed = gaps.setdefault(element["nodeId"], [])
        listed.extend(
            f"{key} {raw_json(value)}"
            for key, value in sorted((element.get("style") or {}).items())
            if value is not None and key not in READ_STYLE_KEYS
        )
    for key in ("unsupported", "specGaps"):
        for item in _tagged(screen, key):
            if str(item.get("nodeId")) in gaps and not _is_binding(item):
                gaps[str(item["nodeId"])].append(f"{item.get('key')}: {item.get('reason')}")
    return {node_id: list(dict.fromkeys(items)) for node_id, items in gaps.items() if items}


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
        "notCompiled": [
            item
            for item in gather("unsupported") + gather("specGaps")
            if not _is_binding(item)
        ],
        "preservedOpaqueProperties": len(opaque),
        "accountingViolations": [
            item for item in gather("violations") if not _is_binding(item)
        ],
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
    node_ids: bool = False,
    exclude_names: list[str] | None = None,
    allow_incomplete: bool = False,
) -> dict[str, Any]:
    """Write one self-contained design spec for a whole bundle, or some screens.

    Refuses, unless ``allow_incomplete`` is set, when a selected screen was
    never collected or when there is no screen at all. With it set, the spec
    lists what is missing. A property this version does not know is no reason
    to refuse: it is written raw on its layer and counted.

    The returned summary has a `notes` list: what the document says about its
    own gaps, for a caller that only looks at the terminal.
    """

    if format not in FORMATS:
        raise ValueError(f"Unsupported export format: {format!r}")

    selection = load_selection(bundle_dir, screen_ids)
    require_complete(
        selection, filtered=bool(screen_ids), allow_incomplete=allow_incomplete
    )
    options = Options(
        node_ids=node_ids,
        # The JSON export has one entry per layer, so nothing can be merged.
        shorten=not all_properties and format == "md",
        all_properties=all_properties and format == "md",
    )
    names = _variable_names(selection.screens)
    excluded_names = set(exclude_names or [])
    screens: list[dict[str, Any]] = []
    writers: list[ScreenWriter] = []
    matched: set[str] = set()
    for screen in selection.screens:
        kept, found = _without_excluded(screen, excluded_names)
        screens.append(kept)
        matched |= found
        writers.append(
            ScreenWriter(
                kept,
                copy_entries(kept),
                unreadable_text_ids(kept),
                names,
                # From the whole screen: leaving a layer out does not make its
                # unknown property known.
                _unknown_properties(screen),
                options,
                _gaps_without_source(kept),
            )
        )
    unmatched = sorted(excluded_names - matched)
    fidelity = _fidelity(screens)
    fidelity["unknownProperties"] = [
        {"screenNodeId": screen.get("nodeId"), "property": key, "layers": count}
        for screen, writer in zip(screens, writers)
        for key, count in writer.unknown_keys.items()
    ]
    coverage = _coverage(selection)

    output_path = resolve_output_file(output_path)
    if format == "json":
        write_json(
            output_path,
            _json_document(
                selection.manifest,
                screens,
                writers,
                fidelity,
                coverage,
                sorted(excluded_names),
            ),
        )
    else:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            _markdown_document(
                selection.manifest,
                screens,
                writers,
                coverage,
                options=options,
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
            "unknownProperties": sum(
                item["layers"] for item in fidelity["unknownProperties"]
            ),
            "layersNotFullyExpressed": sum(len(writer.warned) for writer in writers),
        },
        "graphicsToExport": sum(len(writer.graphics) for writer in writers),
        "screens": len(screens),
        "screensInBundle": selection.total,
        "missingScreens": selection.missing,
        "elements": sum(len(_elements(screen)) for screen in screens),
        "texts": sum(len(copy_entries(screen)) for screen in screens),
        "format": format,
        "output": str(output_path),
        "notes": _coverage_lines(coverage, markdown=False)
        + [f"--exclude {name!r} matched no layer" for name in unmatched]
        + _gap_notes(fidelity),
    }


def _gap_notes(fidelity: dict[str, Any]) -> list[str]:
    notes = []
    unknown = fidelity["unknownProperties"]
    if unknown:
        counts: dict[str, int] = {}
        for item in unknown:
            counts[item["property"]] = counts.get(item["property"], 0) + item["layers"]
        listed = ", ".join(key + _times(count) for key, count in counts.items())
        notes.append(
            f"⚠ {sum(counts.values())} properties unknown to this version ({listed}). "
            "The spec shows each one raw on its layer."
        )
    unreadable = len(fidelity["unreadableTextNodes"])
    if unreadable:
        notes.append(
            f"⚠ {unreadable} text layer(s) could not be read; their copy is missing."
        )
    return notes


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
    bullet, nested = ("- ", "  - ") if markdown else ("", "")
    lines = []
    if covered < total:
        lines.append(f"{bullet}This spec covers {covered} of {total} screens.")
    if coverage["missingScreens"]:
        if markdown:
            lines.append(
                "- ⚠ **This spec is incomplete.** These screens were requested but "
                "never collected, so nothing about them is below:"
            )
        lines.extend(
            f"{nested}missing screen {describe_screen(item)}: {item.get('reason')}"
            for item in coverage["missingScreens"]
        )
    if coverage["unselectedScreensWithProblems"]:
        if markdown:
            lines.append("- Screens left out of this spec that have problems of their own:")
        lines.extend(
            f"{nested}screen {describe_screen(item)} is not in this spec, and has a "
            f"problem: {item['problem']}"
            for item in coverage["unselectedScreensWithProblems"]
        )
    if not coverage["collectionComplete"]:
        lines.append(
            f"{bullet}⚠ The collection did not declare its evidence complete, without "
            "naming a missing screen."
        )
    return lines


# ---- markdown ---------------------------------------------------------------


_HOW_TO_READ = (
    "Values are copied from Figma. Sizes and positions are CSS px; (x, y) is "
    "measured from the screen's top-left corner. Text is a JSON string: `\\n` is "
    "a line break. After it come font, weight, size/line height and color. Later "
    "layers are drawn on top of earlier ones."
)
_DEFAULTS = (
    "Not printed, because it is the default: a fixed width or height (the size "
    "says it), but on a text one that hugs it; `align` and `justify` start; and "
    "gap, padding, radius or tracking of 0."
)
# Said only when the word is used in this document.
_WORDS = {
    "repeat": (
        "`same as above` repeats the previous layer at the same indentation, with "
        "everything in it, moved to the new position. `texts` and `ids` after it "
        "replace the strings and node ids inside, in order."
    ),
    "line-height": (
        "`(Figma 22.4)` after a line height is Figma's own value (`normal`: the "
        "font's own line height). Figma drew each line of that text with the whole "
        "number of px in front of it, and its box has room for no more. Set the whole "
        "number, in px: the difference would add up line by line and move what is below."
    ),
    "border-room": (
        "`takes no room` on a border: padding and the layers inside are measured "
        "from the edge of the box, as if the border were drawn over it. A CSS "
        "border pushes them in by its width: draw it as a box-shadow instead, or "
        "take its width off the padding where there is enough."
    ),
    "outline": (
        "`outline` on a shape is its edge as a CSS `clip-path`, in px from the "
        "top-left corner of the layer before any rotation. A PNG of the layer "
        "already has it."
    ),
    "ratio": (
        "`aspect ratio locked`: when one side is resized, the other follows."
    ),
    "rotation": (
        "`rotation` is in CSS degrees. The size and position in front of it are "
        "those of the upright box around the rotated layer."
    ),
    "outside": (
        "`outside the visible area`: a parent cuts this layer off completely; it "
        "shows only after scrolling."
    ),
    "list": "The markers of a bullet or numbered list are not part of the string.",
    "drawn": (
        "`drawn W×H at (x, y)` is the area the exported picture of a layer covers "
        "when that is not its box, for example because of a shadow or because a "
        "parent cuts it off."
    ),
}


def _inline(value: Any) -> str:
    """A name on one line."""

    return " ".join(str(value).split())


def _markdown_document(
    manifest: dict[str, Any],
    screens: list[dict[str, Any]],
    writers: list[ScreenWriter],
    coverage: dict[str, Any],
    *,
    options: Options,
    excluded: tuple[list[str], list[str]],
) -> str:
    bodies = [render(writer.lines, shorten=options.shorten) for writer in writers]
    used = {word for writer in writers for word in writer.words}
    if any(re.match(r" *- same as above", line) for body in bodies for line in body):
        used.add("repeat")
    single = len(screens) == 1
    title = (
        _screen_title(screens[0])
        if single
        else f"{_inline(manifest.get('featureId') or 'Figma design')} — {len(screens)} screens"
    )
    lines = [
        f"# {title}",
        "",
        _provenance(screens),
        "",
        _HOW_TO_READ,
        "",
        *(f"- {text}" for text in (_DEFAULTS, *(_WORDS[word] for word in _WORDS if word in used))),
        "",
    ]
    level = "##" if single else "###"
    general = [*_coverage_lines(coverage, markdown=True), *_excluded_lines(*excluded)]
    if general and not single:
        lines.extend([*general, ""])
        general = []
    for screen, writer, body in zip(screens, writers, bodies):
        if not single:
            lines.extend(
                [f"## {_screen_title(screen)}", "", f"Node `{screen.get('nodeId')}`", ""]
            )
        start = general + _before_you_start(screen, writer)
        if start:
            lines.extend([f"{level} Before you start", "", *start, ""])
        lines.extend([f"{level} Layers", ""])
        lines.extend(body or ["_This screen has no layers in this spec._"])
        lines.append("")
        if writer.stray_unknown:
            lines.append("On layers that are not listed above (hidden or left out):")
            lines.append("")
            lines.extend(f"- {line}" for line in writer.stray_unknown)
            lines.append("")
    lines.extend(_variable_table(writers))
    return "\n".join(lines).rstrip() + "\n"


def _times(count: int) -> str:
    return f" ×{count}" if count > 1 else ""


def _screen_title(screen: dict[str, Any]) -> str:
    viewport = screen.get("viewport")
    size = viewport if isinstance(viewport, dict) else {}
    name = _inline(screen.get("name") or "(unnamed screen)")
    if size.get("width") is None or size.get("height") is None:
        return name
    return f"{name} — {fmt(size['width'])} × {fmt(size['height'])}"


def _provenance(screens: list[dict[str, Any]]) -> str:
    parts = [f"Exact Design Spec {__version__}"]
    sources = dict.fromkeys(
        (evidence.get("fileName"), evidence.get("fileVersion"))
        for screen in screens
        for evidence in [screen.get("canonicalEvidence")]
        if isinstance(evidence, dict)
    )
    for name, version in sources:
        if name:
            parts.append(f'file "{_inline(name)}"')
        if version:
            parts.append(f"version {version}")
    if len(screens) == 1:
        parts.append(f"node `{screens[0].get('nodeId')}`")
    return " · ".join(parts)


def _before_you_start(screen: dict[str, Any], writer: ScreenWriter) -> list[str]:
    lines = []
    if not _accounting(screen):
        lines.append(
            "- ⚠ This screen has no REST evidence (it comes from a Figma MCP capture), "
            "so this spec cannot say what is missing from it. Collect it with "
            "`exact-design-spec collect` for a complete one."
        )
    if writer.graphics:
        listed = ", ".join(
            f"`{node_id}`" + (f" {_inline(name)}" if name else "") + _times(count)
            for node_id, (name, count) in writer.graphics.items()
        )
        lines.append(
            f"- Graphics to export from Figma ({len(writer.graphics)}): {listed}. A "
            "`graphic` line gives place, size and colors, never the shape: export the "
            "node it names. The file already has its colors, opacity, effects and rotation."
        )
    if writer.images:
        filled = dict.fromkeys(node_id for node_id, _ in writer.images)
        listed = ", ".join(f"`{node_id}`" for node_id in filled)
        lines.append(
            f"- Layers filled with an image ({len(filled)}): {listed}. The image is not in "
            "this spec; `imageRef` on the line is Figma's id for it. A picture exported from "
            "the layer already has the opacity, radius, shadows and rotation on its line, and "
            "the layers inside it: do not add those again. The original image has none of them."
        )
    if writer.fonts:
        listed = "; ".join(
            f"{family} {', '.join(sorted(weights))}" for family, weights in writer.fonts.items()
        )
        lines.append(f"- Fonts: {listed}.")
    evidence = screen.get("canonicalEvidence")
    path = evidence.get("path") if isinstance(evidence, dict) else None
    raw = f" Figma's full answer is in `{path}` of the collected evidence." if path else ""
    if writer.unknown_keys:
        listed = ", ".join(
            key + _times(count) for key, count in writer.unknown_keys.items()
        )
        lines.append(
            f"- ⚠ Properties unknown to this version ({sum(writer.unknown_keys.values())}): "
            f"{listed}. They may change the picture. Each is shown raw on its layer.{raw}"
        )
        raw = ""
    if writer.warned:
        lines.append(
            f"- ⚠ Layers with a value this version cannot express ({len(writer.warned)}): "
            f"marked `⚠ not expressed` below.{raw}"
        )
    unreadable = unreadable_text_ids(screen)
    if unreadable:
        lines.append(
            f"- ⚠ Text that could not be read ({len(unreadable)}): "
            + ", ".join(f"`{node_id}`" for node_id in unreadable)
            + ". Its copy is missing from this spec."
        )
    if writer.variables:
        lines.append(
            f"- Variables ({len(writer.variables)}): their names were not available; "
            "the values are exact. Table at the end."
        )
    assets = [asset for asset in screen.get("assets") or [] if isinstance(asset, dict)]
    if assets:
        listed = ", ".join(
            f"`{asset.get('variable')}`"
            + (f" (`{asset['localPath']}`)" if asset.get("localPath") else "")
            for asset in assets
        )
        lines.append(f"- Asset files in the MCP capture ({len(assets)}): {listed}.")
    return lines


def _excluded_lines(matched: list[str], unmatched: list[str]) -> list[str]:
    lines = []
    if matched:
        lines.append(
            "- Excluded from this spec: "
            + ", ".join(f"`{name}`" for name in matched)
            + ", with everything inside."
        )
    if unmatched:
        lines.append(
            "- Asked to exclude, but no layer has this name: "
            + ", ".join(f"`{name}`" for name in unmatched)
            + "."
        )
    return lines


def _variable_table(writers: list[ScreenWriter]) -> list[str]:
    rows: dict[str, dict[str, set[str]]] = {}
    for writer in writers:
        for variable_id, row in writer.variables.items():
            merged = rows.setdefault(variable_id, {key: set() for key in row})
            for key, values in row.items():
                merged[key] |= values
    if not rows:
        return []

    def cell(values: set[str]) -> str:
        return ", ".join(sorted(values)).replace("|", "\\|")

    return [
        "## Variables",
        "",
        "Figma's variables behind the values above. Compile with `--variable-defs` to "
        "see their names next to the values instead.",
        "",
        "| Variable | Value | Sets | Layers |",
        "|---|---|---|---|",
        *(
            f"| `{variable_id}` | {cell(row['values'])} | {cell(row['kinds'])} "
            f"| {len(row['nodes'])} |"
            for variable_id, row in rows.items()
        ),
    ]


# ---- json -------------------------------------------------------------------


def _wrong_in_contract(node: Node | None) -> set[str]:
    """Gated style values that are not what Figma draws, so not for a reader.

    Figma ignores the stored spacing of a space-between row, and measures a
    gradient in the layer's own box, not in the one around it once rotated.
    """

    if node is None:
        return set()
    wrong = set()
    if node.source.get("primaryAxisAlignItems") == "SPACE_BETWEEN":
        wrong.add("rowGap" if node.source.get("layoutMode") == "VERTICAL" else "columnGap")
    if node.turned % 360:
        wrong.add("backgroundGradient")
    return wrong


def _spec_line(line: Line | None) -> dict[str, Any]:
    """Absent on layers without a line: hidden ones and parts of a graphic."""

    if line is None:
        return {}
    return {"specLine": line.text(), **({"specNotes": line.notes} if line.notes else {})}


def _json_document(
    manifest: dict[str, Any],
    screens: list[dict[str, Any]],
    writers: list[ScreenWriter],
    fidelity: dict[str, Any],
    coverage: dict[str, Any],
    excluded: list[str],
) -> dict[str, Any]:
    """The same content, for an agent that would rather parse than read.

    `specLine` is the layer's line in the markdown document. Where it and
    `style` differ, such as in the angle of a gradient on a rotated layer or in
    a line height Figma drew in whole px, the line is right: `style` is the
    contract the gates compare.
    """

    exported = []
    for screen, writer in zip(screens, writers):
        lines = {line.node.id: line for line in writer.walk_lines() if line.node}
        nodes = {node.id: node for root in writer.roots for node in root.walk()}
        copy: dict[str, list[dict[str, Any]]] = {}
        for entry in copy_entries(screen):
            copy.setdefault(entry["nodeId"], []).append(entry)
        elements = []
        for element in _elements(screen):
            omitted = {
                *(element.get("specOmittedStyle") or []),
                *_wrong_in_contract(nodes.get(element["nodeId"])),
            }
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
                    "designTokens": _tokens(element)[1],
                    "variables": _variables(element),
                    "copy": [
                        {
                            "property": text.get("property", "textContent"),
                            "value": text.get("value"),
                        }
                        for text in copy.get(element["nodeId"], [])
                    ],
                    **_spec_line(lines.get(element["nodeId"])),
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
