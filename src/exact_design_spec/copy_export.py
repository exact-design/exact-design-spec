from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from .bundle import (
    copy_entries,
    describe_screen,
    has_verbatim_copy,
    load_selection,
    require_complete,
    unreadable_text_ids,
)
from .util import resolve_output_file, write_json

CSV_FIELDNAMES = [
    "screenNodeId",
    "screenName",
    "nodeId",
    "property",
    "value",
    "visible",
]


def export_copy(
    bundle_dir: Path,
    output_path: Path,
    *,
    format: str = "json",
    allow_incomplete: bool = False,
) -> dict[str, Any]:
    """Flatten every screen's copy into one locale-audit artifact.

    `value` is Figma's `characters` exactly, whitespace and line breaks
    included, and hidden layers are exported with `visible: false`. Refuses
    when a screen was never collected unless ``allow_incomplete`` is set.

    The returned summary has a `notes` list: what a reader of the file could
    not tell from the file.
    """

    if format not in ("json", "csv"):
        raise ValueError(f"Unsupported export format: {format!r}")

    selection = load_selection(bundle_dir)
    require_complete(selection, filtered=False, allow_incomplete=allow_incomplete)

    entries: list[dict[str, Any]] = []
    unreadable: list[dict[str, str]] = []
    notes = [
        f"missing screen {describe_screen(item)}: {item.get('reason')}"
        for item in selection.missing
    ]
    if not selection.collection_complete:
        notes.append("the collection did not declare its evidence complete")
    for screen in selection.screens:
        screen_node_id = screen["nodeId"]
        screen_name = screen.get("name") or ""
        for item in copy_entries(screen):
            entries.append(
                {
                    "screenNodeId": screen_node_id,
                    "screenName": screen_name,
                    "nodeId": item["nodeId"],
                    "property": item.get("property", "textContent"),
                    "value": item["value"],
                    "visible": bool(item.get("visible", True)),
                }
            )
        for node_id in unreadable_text_ids(screen):
            unreadable.append({"screenNodeId": screen_node_id, "nodeId": node_id})
            notes.append(
                f"text node {node_id} on screen {screen_node_id} has no "
                "readable characters and is not in the export"
            )
        if not has_verbatim_copy(screen):
            notes.append(
                f"screen {describe_screen(screen)} carries only trimmed copy, "
                "not verbatim (MCP evidence, or a bundle compiled before 1.0)"
            )

    entries.sort(
        key=lambda entry: (
            entry["screenName"],
            entry["screenNodeId"],
            entry["nodeId"],
            entry["property"],
        )
    )

    output_path = resolve_output_file(output_path)
    if format == "csv":
        _write_csv(output_path, entries)
    else:
        write_json(output_path, entries)

    return {
        "screens": len(selection.screens),
        "entries": len(entries),
        "missingScreens": selection.missing,
        "unreadableTextNodes": unreadable,
        "output": str(output_path),
        "notes": notes,
    }


def _write_csv(output_path: Path, entries: list[dict[str, Any]]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(
            {**entry, "visible": "true" if entry["visible"] else "false"}
            for entry in entries
        )
