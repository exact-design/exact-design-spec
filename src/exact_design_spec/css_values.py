"""Figma paints, effects and numbers as the CSS that draws the same thing.

Pure functions for spec.md. The gated contract has its own conversions in
`figma_values`, where a gradient is an angle and a list of stops; nothing here
feeds a gate.

Every function answers in one of two ways: the CSS text, or None when CSS has
no exact form. The caller then shows Figma's own values behind a warning, so an
approximation never reads like the design.
"""

from __future__ import annotations

import math
from typing import Any, Iterable

from .figma_values import channel_byte, number


# Relative tolerance for "these two handles are perpendicular" and the like.
# Figma's handles are float32, so an exact comparison would reject circles.
_SHAPE_TOLERANCE = 1e-3


# ---- numbers ----------------------------------------------------------------


def fmt(value: float, places: int = 2) -> str:
    """A number with at most `places` decimals and no trailing zeros."""

    text = f"{float(value):.{places}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def fine(value: float) -> str:
    """For opacity, letter spacing and ratios, where 0.004 can be seen."""

    return fmt(value, 4)


# ---- color ------------------------------------------------------------------


def css_color(color: Any, opacity: float = 1.0) -> str | None:
    """`#RRGGBB`, or `rgba()` with the paint opacity multiplied in."""

    if not isinstance(color, dict):
        return None
    channels = [number(color.get(key)) for key in "rgb"]
    if any(value is None for value in channels):
        return None
    red, green, blue = (channel_byte(value) for value in channels)  # type: ignore[arg-type]
    alpha = color_alpha(color, opacity)
    if channel_byte(alpha) >= 255:
        return f"#{red:02X}{green:02X}{blue:02X}"
    return f"rgba({red}, {green}, {blue}, {fine(alpha)})"


def color_alpha(color: Any, opacity: float = 1.0) -> float:
    own = number(color.get("a")) if isinstance(color, dict) else None
    return (1.0 if own is None else own) * opacity


def paint_opacity(paint: dict[str, Any]) -> float:
    value = number(paint.get("opacity"))
    return 1.0 if value is None else value


# ---- gradients --------------------------------------------------------------


def _handles(paint: dict[str, Any], width: float, height: float) -> list[Any]:
    """The gradient handles in pixels, or [] when they cannot be read."""

    points = []
    for handle in paint.get("gradientHandlePositions") or []:
        x = number(handle.get("x")) if isinstance(handle, dict) else None
        y = number(handle.get("y")) if isinstance(handle, dict) else None
        if x is None or y is None:
            return []
        points.append((x * width, y * height))
    return points


def _stops(paint: dict[str, Any]) -> list[tuple[float, str]]:
    """(position, CSS color) per stop, or [] when one cannot be read."""

    opacity = paint_opacity(paint)
    found = []
    for stop in paint.get("gradientStops") or []:
        position = number(stop.get("position")) if isinstance(stop, dict) else None
        color = css_color(stop.get("color"), opacity) if position is not None else None
        if color is None:
            return []
        found.append((position, color))
    return found


def css_gradient(paint: dict[str, Any], width: float, height: float) -> str | None:
    """The CSS gradient for a box of this size, or None if CSS has no exact one.

    `width` and `height` are the node's own size, before any rotation: the
    handles are fractions of that box.
    """

    if width <= 0 or height <= 0:
        return None
    stops = _stops(paint)
    handles = _handles(paint, width, height)
    if not stops or len(handles) < 2 or handles[0] == handles[1]:
        return None
    draw = {
        "GRADIENT_LINEAR": _linear,
        "GRADIENT_RADIAL": _radial,
        "GRADIENT_ANGULAR": _angular,
    }.get(str(paint.get("type")))
    return draw(handles, stops, width, height) if draw else None


def _linear(
    handles: list[Any], stops: list[tuple[float, str]], width: float, height: float
) -> str | None:
    """Project the stops onto the CSS gradient line.

    A linear gradient is an even slope of color across the plane. The first two
    handles say where it starts and ends, the third which way the bands of
    equal color run. That is perpendicular to the axis until someone resizes
    the node to other proportions, so the slope is taken across the bands, not
    along the axis.
    """

    (x0, y0), (x1, y1) = handles[:2]
    axis_x, axis_y = x1 - x0, y1 - y0
    slope_x, slope_y = axis_x, axis_y
    if len(handles) > 2:
        band_x, band_y = handles[2][0] - x0, handles[2][1] - y0
        across = band_y * axis_x - band_x * axis_y
        if abs(across) > 1e-9:
            sign = 1 if across > 0 else -1
            slope_x, slope_y = band_y * sign, -band_x * sign
    length = math.hypot(slope_x, slope_y)
    slope_x, slope_y = slope_x / length, slope_y / length
    # CSS angles run clockwise from "to top", and the CSS line is centred on
    # the box and just long enough to reach its corners.
    angle = math.degrees(math.atan2(slope_x, -slope_y)) % 360
    line = width * abs(slope_x) + height * abs(slope_y)
    start = (x0 - width / 2) * slope_x + (y0 - height / 2) * slope_y + line / 2
    span = axis_x * slope_x + axis_y * slope_y
    listed = ", ".join(
        f"{color} {fmt((start + position * span) / line * 100)}%"
        for position, color in stops
    )
    return f"linear-gradient({fmt(angle % 360)}deg, {listed})"


def _axes(handles: list[Any]) -> tuple[Any, Any] | None:
    """The two half-axes of a radial or angular gradient, if perpendicular."""

    if len(handles) < 3:
        return None
    (x0, y0), (x1, y1), (x2, y2) = handles[:3]
    one, two = (x1 - x0, y1 - y0), (x2 - x0, y2 - y0)
    lengths = math.hypot(*one) * math.hypot(*two)
    if not lengths or abs(one[0] * two[0] + one[1] * two[1]) > _SHAPE_TOLERANCE * lengths:
        return None
    return one, two


def _is_circle(one: Any, two: Any) -> bool:
    return math.isclose(
        math.hypot(*one), math.hypot(*two), rel_tol=_SHAPE_TOLERANCE
    )


def _radial(
    handles: list[Any], stops: list[tuple[float, str]], width: float, height: float
) -> str | None:
    axes = _axes(handles)
    if axes is None:
        return None
    one, two = axes
    if _is_circle(one, two):
        shape = f"circle {fmt(math.hypot(*one))}px"
    else:
        # A CSS ellipse cannot be tilted.
        tilt = min(abs(one[0]), abs(one[1])) / math.hypot(*one)
        if tilt > _SHAPE_TOLERANCE:
            return None
        across = abs(one[0]) > abs(one[1])
        radius_x = math.hypot(*(one if across else two))
        radius_y = math.hypot(*(two if across else one))
        shape = f"{fmt(radius_x / width * 100)}% {fmt(radius_y / height * 100)}%"
    listed = ", ".join(f"{color} {fmt(position * 100)}%" for position, color in stops)
    return f"radial-gradient({shape} at {_center(handles, width, height)}, {listed})"


def _angular(
    handles: list[Any], stops: list[tuple[float, str]], width: float, height: float
) -> str | None:
    axes = _axes(handles)
    # On an ellipse equal angles are not equal turns, which CSS cannot say, and
    # between the last stop and the first Figma blends where CSS cuts.
    if axes is None or not _is_circle(*axes):
        return None
    if abs(stops[0][0]) > 1e-4 or abs(stops[-1][0] - 1) > 1e-4:
        return None
    one, two = axes
    if one[0] * two[1] - one[1] * two[0] <= 0:
        return None
    start = math.degrees(math.atan2(one[0], -one[1])) % 360
    listed = ", ".join(f"{color} {fmt(position * 100)}%" for position, color in stops)
    return (
        f"conic-gradient(from {fmt(start)}deg at "
        f"{_center(handles, width, height)}, {listed})"
    )


def _center(handles: list[Any], width: float, height: float) -> str:
    x, y = handles[0]
    return f"{fmt(x / width * 100)}% {fmt(y / height * 100)}%"


def gradient_in_words(paint: dict[str, Any]) -> str:
    """A gradient CSS cannot draw: its kind, stops and handles, as Figma has them."""

    kind = str(paint.get("type", "")).replace("GRADIENT_", "").lower()
    stops = ", ".join(
        f"{color} {fmt(position * 100)}%" for position, color in _stops(paint)
    )
    handles = " ".join(
        f"({fine(x)}, {fine(y)})" for x, y in _handles(paint, 1.0, 1.0)
    )
    return (
        f"{kind} gradient, stops {stops or 'not readable'}, "
        f"handles {handles or 'not given'}"
    )


# ---- effects ----------------------------------------------------------------


def css_shadow(effect: dict[str, Any]) -> str | None:
    """`x y blur [spread] color`, the order CSS uses."""

    color = css_color(effect.get("color"))
    if color is None:
        return None
    offset = effect.get("offset")
    offset = offset if isinstance(offset, dict) else {}
    lengths = [
        number(offset.get("x")) or 0.0,
        number(offset.get("y")) or 0.0,
        number(effect.get("radius")) or 0.0,
    ]
    spread = number(effect.get("spread")) or 0.0
    if spread:
        lengths.append(spread)
    return " ".join([*(fmt(value) for value in lengths), color])


# ---- boxes ------------------------------------------------------------------


def unrotated_size(
    width: float, height: float, degrees: float
) -> tuple[float, float] | None:
    """The size of a box before rotation, from the box around it afterwards.

    The REST API gives only the outer box. Near 45 degrees every rectangle of
    the same perimeter has the same one, so there is no answer.
    """

    cosine = abs(math.cos(math.radians(degrees)))
    sine = abs(math.sin(math.radians(degrees)))
    if sine < 1e-6:
        return width, height
    if cosine < 1e-6:
        return height, width
    determinant = cosine**2 - sine**2
    if abs(determinant) < 0.05:
        return None
    own_width = (width * cosine - height * sine) / determinant
    own_height = (height * cosine - width * sine) / determinant
    if own_width < -0.01 or own_height < -0.01:
        return None
    return max(own_width, 0.0), max(own_height, 0.0)


def collapse(values: Iterable[str]) -> str:
    """Four sides in CSS order, shortened when the pairs are equal."""

    top, right, bottom, left = values
    if top == right == bottom == left:
        return top
    if top == bottom and left == right:
        return f"{top} {right}"
    return f"{top} {right} {bottom} {left}"
