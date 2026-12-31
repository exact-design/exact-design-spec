"""Shared conversions from Figma REST values to plain numbers, colors and CSS.

Pure functions and enum tables. The compiler uses them for the gated style
contract and `spec_properties` uses them for what only the spec states, so a
color or a gradient reads the same in both.
"""

from __future__ import annotations

import math
from typing import Any

from .util import normalize_number


TEXT_ALIGN_TO_CSS = {
    "LEFT": "left",
    "CENTER": "center",
    "RIGHT": "right",
    "JUSTIFIED": "justify",
}
TEXT_CASE_TO_CSS = {
    "ORIGINAL": "none",
    "UPPER": "uppercase",
    "LOWER": "lowercase",
    "TITLE": "capitalize",
}
TEXT_DECORATION_TO_CSS = {
    "NONE": "none",
    "UNDERLINE": "underline",
    "STRIKETHROUGH": "line-through",
}


def number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def channel_byte(value: float) -> int:
    """Quantise a 0..1 channel the way `Math.round` does in the adapter.

    Python's `round` is half-to-even, so 0.3 and 0.7 would land one byte below
    the browser's value and every translucent color would mismatch.
    """

    return max(0, min(255, math.floor(value * 255 + 0.5)))


def _channel_hex(value: float) -> str:
    return f"{channel_byte(value):02X}"


def rgba_hex(color: Any, opacity: float = 1.0) -> str | None:
    """Format a Figma color in the adapter's #RRGGBB / #RRGGBBAA vocabulary."""

    if not isinstance(color, dict):
        return None
    red = number(color.get("r"))
    green = number(color.get("g"))
    blue = number(color.get("b"))
    if red is None or green is None or blue is None:
        return None
    own_alpha = number(color.get("a"))
    alpha = (1.0 if own_alpha is None else own_alpha) * opacity
    value = f"#{_channel_hex(red)}{_channel_hex(green)}{_channel_hex(blue)}"
    # An alpha that quantises to 255 is opaque to the browser: Chromium
    # serializes it as rgb(), which the adapter renders as plain 6-digit hex.
    if channel_byte(alpha) >= 255:
        return value
    return f"{value}{_channel_hex(alpha)}"


def paint_hex(paint: dict[str, Any]) -> str | None:
    opacity = number(paint.get("opacity"))
    return rgba_hex(paint.get("color"), 1.0 if opacity is None else opacity)


def has_positive_dimensions(width: Any, height: Any) -> bool:
    """Report whether a node box can carry a gradient conversion at all."""

    return (
        isinstance(width, (int, float))
        and isinstance(height, (int, float))
        and width > 0
        and height > 0
    )


def linear_gradient(
    paint: dict[str, Any], width: float, height: float
) -> dict[str, Any] | None:
    """Convert a Figma linear gradient into the CSS angle convention."""

    if not has_positive_dimensions(width, height):
        return None
    handles = paint.get("gradientHandlePositions")
    if not isinstance(handles, list) or len(handles) < 2:
        return None
    start, end = handles[0], handles[1]
    if not isinstance(start, dict) or not isinstance(end, dict):
        return None
    # Handles are normalized to the node box, so the rendered direction only
    # matches the handle direction on a square node. Working in pixel space is
    # what makes a diagonal on a wide node flatten toward horizontal.
    start_x = (number(start.get("x")) or 0.0) * width
    start_y = (number(start.get("y")) or 0.0) * height
    end_x = (number(end.get("x")) or 0.0) * width
    end_y = (number(end.get("y")) or 0.0) * height
    delta_x = end_x - start_x
    delta_y = end_y - start_y
    if delta_x == 0.0 and delta_y == 0.0:
        return None
    # CSS measures gradient angles clockwise from "to top"; Figma handle space
    # has y growing downwards, so "to bottom" must come out as 180.
    angle = math.degrees(math.atan2(delta_x, -delta_y)) % 360.0
    radians = math.radians(angle)
    direction_x = math.sin(radians)
    direction_y = -math.cos(radians)
    # A CSS gradient line is centred on the box and long enough to cover it,
    # while Figma's handles set their own start and end. Positions therefore
    # have to be re-projected onto the CSS line, not copied across.
    line_length = width * abs(direction_x) + height * abs(direction_y)
    origin_x = width / 2 - direction_x * line_length / 2
    origin_y = height / 2 - direction_y * line_length / 2
    paint_opacity = number(paint.get("opacity"))
    paint_opacity = 1.0 if paint_opacity is None else paint_opacity
    stops = []
    for stop in paint.get("gradientStops") or []:
        if not isinstance(stop, dict):
            continue
        offset = number(stop.get("position")) or 0.0
        point_x = start_x + offset * delta_x
        point_y = start_y + offset * delta_y
        # Handles may extend past the box, so a converted position outside
        # [0, 1] is legitimate and CSS renders it.
        position = (
            (point_x - origin_x) * direction_x
            + (point_y - origin_y) * direction_y
        ) / line_length
        stops.append(
            {
                "color": rgba_hex(stop.get("color"), paint_opacity),
                "position": normalize_number(round(position, 4)),
            }
        )
    return {
        "type": "linear",
        "angleDeg": normalize_number(round(angle, 4)),
        "stops": stops,
    }


def alias_id(value: Any) -> str | None:
    """Return the first VARIABLE_ALIAS id inside a boundVariables entry."""

    if isinstance(value, dict):
        if value.get("type") == "VARIABLE_ALIAS" and value.get("id"):
            return str(value["id"])
        return None
    if isinstance(value, list):
        for item in value:
            found = alias_id(item)
            if found:
                return found
    return None
