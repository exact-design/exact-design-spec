"""Figma REST documents for fixtures, and the evidence directory around them.

Imports nothing from verify mode, so suites about the extract path can run on
an interpreter without Pillow.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from exact_design_spec.util import safe_slug, sha256_file, write_json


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


def rgba(red: float, green: float, blue: float, alpha: float = 1.0) -> dict[str, float]:
    return {"r": red, "g": green, "b": blue, "a": alpha}


def _label(node_id: str, characters: str, y: float, **overrides: Any) -> dict[str, Any]:
    node = text_node(
        node_id,
        characters,
        absoluteBoundingBox=box(20, y, 120, 24),
        style={
            "fontFamily": "Rubik", "fontWeight": 500, "fontSize": 16.0, "letterSpacing": 0.0,
            "lineHeightPx": 24.0, "lineHeightUnit": "PIXELS", "textAutoResize": "WIDTH_AND_HEIGHT",
            "textAlignHorizontal": "LEFT", "textAlignVertical": "TOP",
        },
        fills=[solid(0.25, 0.25, 0.25)],
    )
    node["style"].update(overrides.pop("style", {}))
    node.update(overrides)
    return node


def _icon(node_id: str, x: float, y: float) -> dict[str, Any]:
    """An icon as Figma files have them: a frame with two outlines in it."""

    return frame_node(
        node_id,
        name="Mail",
        absoluteBoundingBox=box(x, y, 16, 16),
        children=[
            {
                "id": f"{node_id}:{part}", "name": "Vector", "type": "VECTOR",
                "absoluteBoundingBox": box(x + 1, y + 2 * part, 14, 8),
                "fills": [], "strokes": [solid(0.5, 0.5, 0.5)], "strokeWeight": 1.5,
            }
            for part in (1, 2)
        ],
    )


def _row(index: int, title: str) -> dict[str, Any]:
    y = 400.0 + 60 * index
    return frame_node(
        f"5:{index}",
        name="Row",
        absoluteBoundingBox=box(20, y, 353, 48),
        layoutMode="HORIZONTAL",
        itemSpacing=12.0,
        paddingLeft=16.0, paddingRight=16.0, paddingTop=12.0, paddingBottom=12.0,
        counterAxisAlignItems="CENTER",
        layoutSizingHorizontal="FILL",
        layoutSizingVertical="HUG",
        fills=[solid(1.0, 1.0, 1.0)],
        strokes=[solid(0.9, 0.9, 0.9)],
        strokeWeight=1.0,
        strokeAlign="INSIDE",
        cornerRadius=8.0,
        children=[
            _icon(f"5:{index}1", 36, y + 16),
            _label(f"5:{index}2", title, y + 12, absoluteBoundingBox=box(64, y + 12, 120, 24)),
        ],
    )


def showcase_screen() -> dict[str, Any]:
    """One screen with every kind of value a spec line can hold.

    Every name, text and number is made up.
    """

    note = "Questions? Contact support"
    return frame_node(
        "1:1",
        name="Create account",
        absoluteBoundingBox=box(0, 0, 393, 852),
        clipsContent=True,
        fills=[solid(1.0, 1.0, 1.0)],
        children=[
            frame_node(
                "1:2", name="Form", absoluteBoundingBox=box(20, 60, 353, 200),
                layoutMode="VERTICAL", itemSpacing=24.0, paddingTop=4.0,
                children=[
                    _label(
                        "1:3", "Create account", 64,
                        style={"fontWeight": 600, "fontSize": 36.0, "lineHeightPx": 44.0, "letterSpacing": -0.36},
                        absoluteBoundingBox=box(20, 64, 250, 44),
                    ),
                    _label("1:4", "First line\nsecond\u00a0line", 132),
                    _label(
                        "1:5", note, 180,
                        characterStyleOverrides=[0] * 11 + [1] * 15,
                        styleOverrideTable={
                            "1": {"fontWeight": 700, "fills": [solid(119 / 255, 151 / 255, 240 / 255)]}
                        },
                    ),
                ],
            ),
            {
                "id": "1:6", "name": "Card", "type": "RECTANGLE",
                "absoluteBoundingBox": box(20, 280, 160, 80),
                "fills": [
                    solid(1.0, 131 / 255, 131 / 255),
                    {
                        "type": "GRADIENT_LINEAR", "opacity": 0.5,
                        "gradientHandlePositions": [{"x": 0, "y": 0}, {"x": 1, "y": 1}, {"x": -0.5, "y": 0.5}],
                        "gradientStops": [
                            {"position": 0.0, "color": rgba(0, 0, 0)},
                            {"position": 1.0, "color": rgba(1, 1, 1, 0)},
                        ],
                    },
                ],
                "rectangleCornerRadii": [12.0, 12.0, 0.0, 0.0],
                "strokes": [solid(0, 0, 0, opacity=0.1)],
                "strokeWeight": 1.0,
                "individualStrokeWeights": {"top": 0.0, "right": 0.0, "bottom": 2.0, "left": 0.0},
                "strokeAlign": "OUTSIDE",
                "effects": [
                    {
                        "type": "DROP_SHADOW", "visible": True, "radius": 12.0, "spread": 0.0,
                        "offset": {"x": 0.0, "y": 4.0}, "color": rgba(0, 0, 0, 0.25),
                    },
                    {"type": "LAYER_BLUR", "visible": True, "radius": 8.0},
                ],
            },
            {
                "id": "1:7", "name": "Photo", "type": "RECTANGLE", "opacity": 0.8,
                "absoluteBoundingBox": box(200, 280, 80, 80),
                "fills": [{"type": "IMAGE", "scaleMode": "FILL", "imageRef": "0a1b2c"}],
                "cornerRadius": 40.0,
            },
            _row(0, "Email"),
            _row(1, "Phone"),
            _row(2, "Password"),
            {
                "id": "1:8", "name": "Divider", "type": "LINE",
                "absoluteBoundingBox": box(20, 600, 353, 0),
                "strokes": [solid(0.8, 0.8, 0.8)], "strokeWeight": 1.0,
            },
            *(
                {
                    "id": f"1:9{index}", "name": "Dot", "type": "ELLIPSE",
                    "absoluteBoundingBox": box(180 + 12 * index, 620, 8, 8),
                    "fills": [solid(0.2, 0.2, 0.2)],
                }
                for index in range(3)
            ),
            text_node("1:10", "Old title", visible=False),
        ],
    )
