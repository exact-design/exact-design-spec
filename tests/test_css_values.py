"""CSS in the spec paints what Figma paints.

A gradient is compared by its colors, not by its numbers: the CSS text is
parsed and drawn by the rules of the CSS specification, Figma's handles by
Figma's, and both are sampled over a box that is not square -- the case in
which copying the handle positions into CSS goes wrong.
"""

from __future__ import annotations

import math
import re
import unittest
from typing import Any

from exact_design_spec.css_values import (
    collapse,
    css_color,
    css_gradient,
    css_shadow,
    fine,
    fmt,
    gradient_in_words,
    unrotated_size,
)

from figma_fixture import rgba


WIDTH, HEIGHT = 320.0, 90.0
STOPS = [
    {"position": 0.0, "color": rgba(1, 0, 0)},
    {"position": 0.35, "color": rgba(0, 1, 0)},
    {"position": 1.0, "color": rgba(0, 0, 1)},
]


def paint(kind: str, *handles: tuple[float, float], stops: Any = None) -> dict[str, Any]:
    return {
        "type": f"GRADIENT_{kind}",
        "gradientHandlePositions": [{"x": x, "y": y} for x, y in handles],
        "gradientStops": stops or STOPS,
    }


def blend(stops: list[tuple[float, tuple[float, ...]]], at: float) -> tuple[float, ...]:
    if at <= stops[0][0]:
        return stops[0][1]
    for (low, one), (high, other) in zip(stops, stops[1:]):
        if at <= high:
            part = (at - low) / (high - low)
            return tuple(a + (b - a) * part for a, b in zip(one, other))
    return stops[-1][1]


def figma_color(gradient: dict[str, Any], x: float, y: float) -> tuple[float, ...]:
    """The three handles span a coordinate system; the kind reads a value off it."""

    (ox, oy), (ax, ay), (bx, by) = (
        (handle["x"] * WIDTH, handle["y"] * HEIGHT)
        for handle in gradient["gradientHandlePositions"]
    )
    ax, ay, bx, by = ax - ox, ay - oy, bx - ox, by - oy
    size = ax * by - ay * bx
    u = ((x - ox) * by - (y - oy) * bx) / size
    v = (ax * (y - oy) - ay * (x - ox)) / size
    at = {
        "GRADIENT_LINEAR": u,
        "GRADIENT_RADIAL": math.hypot(u, v),
        "GRADIENT_ANGULAR": math.atan2(v, u) / (2 * math.pi) % 1,
    }[gradient["type"]]
    return blend(
        [(stop["position"], tuple(stop["color"][key] for key in "rgb")) for stop in gradient["gradientStops"]],
        at,
    )


def drawn_color(css: str, x: float, y: float) -> tuple[float, ...]:
    """The color of a CSS gradient at a point, by the CSS Images rules."""

    found = re.fullmatch(r"(\w+)-gradient\(([^#]*), (#.*)\)", css)
    assert found is not None, css
    kind, shape, listed = found.groups()
    stops = [
        (float(percent) / 100, tuple(int(color[i : i + 2], 16) / 255 for i in (0, 2, 4)))
        for color, percent in re.findall(r"#(\w{6}) (-?[\d.]+)%", listed)
    ]
    if kind == "linear":
        angle = math.radians(float(shape[: -len("deg")]))
        across, down = math.sin(angle), -math.cos(angle)
        length = abs(WIDTH * across) + abs(HEIGHT * down)
        at = ((x - WIDTH / 2) * across + (y - HEIGHT / 2) * down) / length + 0.5
        return blend(stops, at)
    center = re.search(r"at (-?[\d.]+)% (-?[\d.]+)%", shape)
    assert center is not None, css
    dx, dy = x - float(center[1]) / 100 * WIDTH, y - float(center[2]) / 100 * HEIGHT
    if kind == "conic":
        start = float(shape.split("from ")[1].split("deg")[0])
        return blend(stops, (math.degrees(math.atan2(dx, -dy)) - start) % 360 / 360)
    circle = re.match(r"circle ([\d.]+)px", shape)
    if circle:
        return blend(stops, math.hypot(dx, dy) / float(circle[1]))
    radii = re.match(r"([\d.]+)% ([\d.]+)% at", shape)
    assert radii is not None, css
    return blend(
        stops,
        math.hypot(dx / (float(radii[1]) / 100 * WIDTH), dy / (float(radii[2]) / 100 * HEIGHT)),
    )


class GradientTest(unittest.TestCase):
    def _same_picture(self, gradient: dict[str, Any]) -> str:
        css = css_gradient(gradient, WIDTH, HEIGHT)
        self.assertIsNotNone(css)
        assert css is not None
        for column in range(21):
            for row in range(11):
                # Off the edges, where a conic gradient jumps.
                x, y = WIDTH * (column + 0.31) / 22, HEIGHT * (row + 0.31) / 12
                figma, drawn = figma_color(gradient, x, y), drawn_color(css, x, y)
                for one, other in zip(figma, drawn):
                    self.assertAlmostEqual(one, other, delta=0.006, msg=f"{css} at {x}, {y}")
        return css

    def test_linear_along_an_edge(self) -> None:
        css = self._same_picture(paint("LINEAR", (0.5, 0.0), (0.5, 1.0), (0.0, 0.0)))
        self.assertEqual(css, "linear-gradient(180deg, #FF0000 0%, #00FF00 35%, #0000FF 100%)")

    def test_linear_from_corner_to_corner_of_a_wide_box(self) -> None:
        """The handles were set on a square, so their bands lean with the box."""

        css = self._same_picture(paint("LINEAR", (0.0, 0.0), (1.0, 1.0), (-0.5, 0.5)))
        # 45 degrees, or the corner's own angle, are the two wrong answers.
        self.assertNotIn("(135deg", css)
        self.assertNotIn(f"({fmt(90 + math.degrees(math.atan2(HEIGHT, WIDTH)))}deg", css)

    def test_linear_that_starts_and_ends_away_from_the_box(self) -> None:
        css = self._same_picture(paint("LINEAR", (0.2, -0.3), (0.7, 1.6), (-0.4, 0.1)))
        percentages = [float(item) for item in re.findall(r" (-?[\d.]+)%", css)]
        self.assertLess(percentages[0], 0)

    def test_radial_circle_and_ellipse(self) -> None:
        ratio = WIDTH / HEIGHT
        circle = paint("RADIAL", (0.5, 0.5), (0.75, 0.5), (0.5, 0.5 + 0.25 * ratio))
        self.assertIn("circle 80px at 50% 50%", self._same_picture(circle))
        ellipse = paint("RADIAL", (0.4, 0.3), (0.4, 0.9), (0.1, 0.3))
        self.assertIn("radial-gradient(30% 60% at 40% 30%", self._same_picture(ellipse))

    def test_angular(self) -> None:
        ratio = WIDTH / HEIGHT
        self._same_picture(paint("ANGULAR", (0.5, 0.5), (0.7, 0.5), (0.5, 0.5 + 0.2 * ratio)))

    def test_what_css_cannot_draw_is_not_approximated(self) -> None:
        tilted = paint("RADIAL", (0.5, 0.5), (0.9, 0.9), (0.45, 0.6))
        oval = paint("ANGULAR", (0.5, 0.5), (0.9, 0.5), (0.5, 0.9))
        diamond = paint("DIAMOND", (0.5, 0.5), (0.9, 0.5), (0.5, 0.9))
        for gradient in (tilted, oval, diamond):
            self.assertIsNone(css_gradient(gradient, WIDTH, HEIGHT))
        self.assertEqual(
            gradient_in_words(diamond),
            "diamond gradient, stops #FF0000 0%, #00FF00 35%, #0000FF 100%, "
            "handles (0.5, 0.5) (0.9, 0.5) (0.5, 0.9)",
        )

    def test_paint_opacity_is_in_every_stop(self) -> None:
        gradient = {**paint("LINEAR", (0, 0), (1, 0), (0, 1)), "opacity": 0.5}
        css = css_gradient(gradient, WIDTH, HEIGHT)
        self.assertEqual(css.count(", 0.5)"), 3)  # type: ignore[union-attr]


class NumberAndColorTest(unittest.TestCase):
    def test_numbers(self) -> None:
        self.assertEqual(
            [fmt(value) for value in (20.0, 26.5, 314.4700012, -0.001, 1234.0)],
            ["20", "26.5", "314.47", "0", "1234"],
        )
        self.assertEqual(fine(-0.0351), "-0.0351")

    def test_colors(self) -> None:
        self.assertEqual(css_color(rgba(1, 1, 1)), "#FFFFFF")
        self.assertEqual(css_color(rgba(1, 1, 1, 0.9999)), "#FFFFFF")
        self.assertEqual(css_color(rgba(0, 0.5, 1, 0.5), 0.5), "rgba(0, 128, 255, 0.25)")
        self.assertIsNone(css_color({"r": "x"}))

    def test_shadow_leaves_out_a_spread_of_zero(self) -> None:
        shadow = {"offset": {"x": 0, "y": 4}, "radius": 12, "spread": 0, "color": rgba(0, 0, 0, 0.25)}
        self.assertEqual(css_shadow(shadow), "0 4 12 rgba(0, 0, 0, 0.25)")
        self.assertEqual(css_shadow({**shadow, "spread": -2}), "0 4 12 -2 rgba(0, 0, 0, 0.25)")

    def test_four_sides(self) -> None:
        for values, text in (
            (("8", "8", "8", "8"), "8"),
            (("4", "8", "4", "8"), "4 8"),
            (("0", "0", "8", "0"), "0 0 8 0"),
        ):
            self.assertEqual(collapse(values), text)

    def test_the_size_before_a_rotation(self) -> None:
        for degrees in (0, 30, 90, 120, -70, 180):
            turn = math.radians(degrees)
            width = abs(200 * math.cos(turn)) + abs(100 * math.sin(turn))
            height = abs(200 * math.sin(turn)) + abs(100 * math.cos(turn))
            own = unrotated_size(width, height, degrees)
            assert own is not None
            self.assertAlmostEqual(own[0], 200)
            self.assertAlmostEqual(own[1], 100)
        # Every box of one perimeter has the same outer box at 45 degrees.
        self.assertIsNone(unrotated_size(212.13, 212.13, 45))


if __name__ == "__main__":
    unittest.main()
