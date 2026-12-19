"""Figma REST documents for fixtures, and the evidence directory around them.

Imports nothing from verify mode, so suites about the extract path can run on
an interpreter without Pillow.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from exact_spec.util import safe_slug, sha256_file, write_json


# 1x1 white PNG, the smallest reference screenshot the MCP path accepts.
PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmM"
    "IQAAAABJRU5ErkJggg=="
)


def write_rest_input(root: Path, documents: dict[str, dict[str, Any]]) -> Path:
    """Write a collector-shaped canonical evidence directory."""

    directory = root / "rest-input"
    nodes_dir = directory / "rest" / "nodes"
    nodes_dir.mkdir(parents=True, exist_ok=True)
    per_node = {}
    for node_id, document in documents.items():
        path = nodes_dir / f"{safe_slug(node_id)}.json"
        write_json(
            path,
            {
                "name": "Fixture file",
                "version": "9001",
                "nodes": {
                    node_id: {
                        "document": document,
                        "components": {},
                        "componentSets": {},
                        "schemaVersion": 0,
                        "styles": {},
                    }
                },
            },
        )
        per_node[node_id] = {
            "path": str(path.relative_to(directory)),
            "sha256": sha256_file(path),
            "httpStatus": 200,
        }
    write_json(
        directory / "rest" / "collection-manifest.json",
        {
            "fileKey": "FILEKEY",
            "fileName": "Fixture file",
            "fileVersion": "9001",
            "expectedNodeIds": sorted(documents),
            "collectedNodeIds": sorted(documents),
            "perNode": per_node,
            "complete": True,
            "failures": [],
        },
    )
    return directory


def box(x: float, y: float, width: float, height: float) -> dict[str, Any]:
    return {"x": x, "y": y, "width": width, "height": height}


def solid(red: float, green: float, blue: float, **overrides: Any) -> dict[str, Any]:
    paint = {"type": "SOLID", "color": {"r": red, "g": green, "b": blue, "a": 1.0}}
    paint.update(overrides)
    return paint


def text_node(node_id: str, characters: str, **overrides: Any) -> dict[str, Any]:
    node = {
        "id": node_id,
        "name": characters or node_id,
        "type": "TEXT",
        "absoluteBoundingBox": box(0, 0, 100, 20),
        "characters": characters,
        "style": {
            "fontFamily": "Pretendard",
            "fontWeight": 500,
            "fontSize": 14.0,
            "letterSpacing": -0.35000000000000003,
            "lineHeightPx": 22.399999618530273,
        },
        "fills": [solid(1.0, 1.0, 1.0)],
    }
    node.update(overrides)
    return node


def frame_node(node_id: str, **overrides: Any) -> dict[str, Any]:
    node: dict[str, Any] = {
        "id": node_id,
        "name": "Frame",
        "type": "FRAME",
        "absoluteBoundingBox": box(0, 0, 200, 100),
    }
    node.update(overrides)
    return node
