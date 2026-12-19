"""Read a compiled bundle for export, and refuse one with screens missing.

A collection that lost a screen still compiles: the other screens are fine.
What must not happen is an export of those others that looks like the whole
feature. Both exporters go through here, so both refuse in the same cases.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .util import read_json, resolve_within


class ExportRefused(ValueError):
    """The export would be incomplete without saying so. Exit code 2."""


class IncompleteBundleError(ExportRefused):
    """A requested screen is missing, or the bundle has none at all."""


@dataclass(frozen=True)
class Selection:
    """The screens one export covers, and what it leaves out."""

    manifest: dict[str, Any]
    screens: list[dict[str, Any]]
    # Requested but never collected: {"nodeId", "name", "reason"}.
    missing: list[dict[str, Any]]
    # Screens the bundle knows about, collected or not.
    total: int
    # Screens left out by --screens that have a problem: {"nodeId", "name", "problem"}.
    unselected_problems: list[dict[str, Any]]
    # False when the collection did not declare itself complete.
    collection_complete: bool

    @property
    def is_partial(self) -> bool:
        return len(self.screens) < self.total


def load_selection(
    bundle_dir: Path, screen_ids: list[str] | None = None
) -> Selection:
    bundle_dir = bundle_dir.resolve()
    manifest = read_json(bundle_dir / "manifest.json")
    items = manifest.get("screens", [])
    collection = manifest.get("collection")
    # Absent in bundles written before this record existed; nothing to refuse
    # on, and the spec says so.
    collection = collection if isinstance(collection, dict) else {}
    missing = [
        item for item in collection.get("missingScreens") or [] if isinstance(item, dict)
    ]
    wanted = set(screen_ids or [])
    known = {item.get("nodeId") for item in (*items, *missing)}
    unknown = sorted(wanted - known)
    if unknown:
        raise ValueError(
            "These screens are not in the bundle: " + ", ".join(unknown)
        )

    def selected(item: dict[str, Any]) -> bool:
        return not wanted or item.get("nodeId") in wanted

    violations: dict[Any, int] = {}
    accounting = manifest.get("propertyAccounting")
    for violation in (accounting or {}).get("violations") or []:
        screen_id = violation.get("screenNodeId")
        violations[screen_id] = violations.get(screen_id, 0) + 1
    problems = [
        {
            "nodeId": item.get("nodeId"),
            "name": item.get("name"),
            "problem": f"not collected: {item.get('reason')}",
        }
        for item in missing
        if not selected(item)
    ] + [
        {
            "nodeId": item.get("nodeId"),
            "name": item.get("name"),
            "problem": f"{violations[item.get('nodeId')]} accounting violation(s)",
        }
        for item in items
        if not selected(item) and violations.get(item.get("nodeId"))
    ]
    return Selection(
        manifest=manifest,
        screens=[
            read_json(
                resolve_within(
                    bundle_dir, item["compiledPath"], label="compiled screen"
                )
            )
            for item in items
            if selected(item)
        ],
        missing=[item for item in missing if selected(item)],
        total=len(items) + len(missing),
        unselected_problems=problems,
        collection_complete=collection.get("complete", True) is True
        or bool(missing),
    )


def describe_screen(item: dict[str, Any]) -> str:
    name = item.get("name")
    return f"{item.get('nodeId')}" + (f" ({name})" if name else "")


def require_complete(
    selection: Selection, *, filtered: bool, allow_incomplete: bool
) -> None:
    if allow_incomplete:
        return
    hint = (
        "Collect them and compile again, or pass --allow-incomplete to export "
        "anyway and have the gap reported."
    )
    if selection.missing:
        listed = "; ".join(
            f"{describe_screen(item)}: {item.get('reason')}"
            for item in selection.missing
        )
        raise IncompleteBundleError(
            f"refusing to export: {len(selection.missing)} of "
            f"{selection.total} requested screen(s) were never collected. "
            f"{hint} {listed}"
        )
    if not selection.screens:
        raise IncompleteBundleError(
            f"refusing to export: this bundle has no screens. {hint}"
        )
    if not selection.collection_complete and not filtered:
        raise IncompleteBundleError(
            "refusing to export: the collection manifest does not declare its "
            f"evidence complete, and names no missing screen. {hint}"
        )


def copy_entries(screen: dict[str, Any]) -> list[dict[str, Any]]:
    """Every string on a screen: {"nodeId", "property", "value", "visible"}.

    REST screens carry Figma's own characters. An MCP-only screen has just the
    trimmed text the MCP reference code showed.
    """

    entries = screen.get("copy")
    if isinstance(entries, list):
        return [item for item in entries if isinstance(item, dict) and item.get("nodeId")]
    hidden = {
        element.get("nodeId"): bool(
            element.get("effectiveHidden", element.get("hidden"))
        )
        for element in screen.get("elements", [])
        if isinstance(element, dict)
    }
    return [
        {
            "nodeId": item["nodeId"],
            "value": item.get("value"),
            "property": item.get("property", "textContent"),
            "visible": not hidden.get(item["nodeId"], False),
        }
        for item in screen.get("texts", [])
        if isinstance(item, dict) and item.get("nodeId")
    ]


def has_verbatim_copy(screen: dict[str, Any]) -> bool:
    return isinstance(screen.get("copy"), list)


def unreadable_text_ids(screen: dict[str, Any]) -> list[str]:
    """Text nodes whose characters could not be read, hidden ones included."""

    found = screen.get("unreadableTextNodeIds")
    if not isinstance(found, list):
        found = (screen.get("extractionAccounting") or {}).get(
            "unparsedTextNodeIds", []
        )
    return [str(item) for item in found]
