"""One line per layer: the values it states, and the ones it must not get wrong.

`test_spec_audit` guards against a value going missing and
`test_spec_properties` holds every known property to a phrase. This suite is
about what a phrase says: the traps where the number Figma stores is not the
number Figma draws, and the rules that keep a line short.
"""

from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path
from typing import Any

from exact_design_spec.compiler import CompileOptions, DesignCompiler
from exact_design_spec.design_export import export_design
from exact_design_spec.util import read_json, write_json

from figma_fixture import box, frame_node, rgba, solid, text_node, write_rest_input


RED, BLUE = solid(1.0, 0.0, 0.0), solid(0.0, 0.0, 1.0)
WHITE, BLACK = rgba(1, 1, 1), rgba(0, 0, 0)


IMAGE = {"type": "IMAGE", "imageRef": "abc", "scaleMode": "FILL"}


def alias(number: int) -> dict[str, str]:
    return {"type": "VARIABLE_ALIAS", "id": f"VariableID:{number}:1"}


def shape(node_id: str = "1:2", kind: str = "RECTANGLE", **overrides: Any) -> dict[str, Any]:
    return {
        "id": node_id, "name": "Target", "type": kind,
        "absoluteBoundingBox": box(20, 30, 100, 50), "fills": [RED], **overrides,
    }


def vector(node_id: str, **overrides: Any) -> dict[str, Any]:
    return shape(
        node_id, "VECTOR",
        **{"name": "Vector", "absoluteBoundingBox": box(20, 30, 12, 12), **overrides},
    )


def gradient(*handles: tuple[float, float], **overrides: Any) -> dict[str, Any]:
    return {
        "type": "GRADIENT_LINEAR",
        "gradientHandlePositions": [{"x": x, "y": y} for x, y in handles],
        "gradientStops": [
            {"position": 0.0, "color": BLACK}, {"position": 1.0, "color": WHITE},
        ],
        **overrides,
    }


def label(node_id: str, characters: str, **overrides: Any) -> dict[str, Any]:
    return text_node(node_id, characters, absoluteBoundingBox=box(20, 30, 60, 20), **overrides)


class LineTestCase(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def bundle(self, *children: dict[str, Any], names: dict[str, str] | None = None, **screen: Any) -> Path:
        document = frame_node(
            "1:1", name="Screen", children=list(children),
            **{"absoluteBoundingBox": box(0, 0, 400, 800), **screen},
        )
        defs = None
        if names:
            defs = self.root / "defs.json"
            write_json(defs, {key: {"name": name} for key, name in names.items()})
        DesignCompiler(
            CompileOptions(
                feature_id="lines", input_dir=None, output_dir=self.root / "bundle",
                rest_input=write_rest_input(self.root, {"1:1": document}), variable_defs=defs,
            )
        ).compile()
        return self.root / "bundle"

    def spec(self, *children: dict[str, Any], options: dict[str, Any] | None = None, **kwargs: Any) -> str:
        output = self.root / "spec.md"
        export_design(self.bundle(*children, **kwargs), output, **(options or {}))
        return output.read_text(encoding="utf-8")

    def lines(self, *children: dict[str, Any], **kwargs: Any) -> list[str]:
        """The lines under the screen's own, without the list marker."""

        text = self.spec(*children, **kwargs).partition("## Layers\n\n")[2]
        body = text.partition("\n\n## ")[0].rstrip().split("\n")[1:]
        return [line[2:].replace("- ", "", 1) for line in body]

    def line(self, node: dict[str, Any], **kwargs: Any) -> str:
        return self.lines(node, **kwargs)[0]


class WrongValueTest(LineTestCase):
    """Values that were stated wrongly, or lost, in an earlier layout of the spec."""

    def test_space_between_has_no_gap(self) -> None:
        def row(align: str) -> dict[str, Any]:
            return frame_node(
                "1:2", name="Bar", layoutMode="HORIZONTAL", itemSpacing=8.0,
                primaryAxisAlignItems=align,
                children=[label("1:3", "One"), label("1:4", "Two")],
            )

        self.assertIn("row; gap 8;", self.line(row("MIN")))
        self.assertIn("row; justify space-between;", self.line(row("SPACE_BETWEEN")))
        export_design(self.root / "bundle", self.root / "spec.json", format="json")
        element = read_json(self.root / "spec.json")["screens"][0]["elements"][1]
        self.assertNotIn("columnGap", element["style"])

    def test_a_gradient_is_measured_in_the_box_before_rotation(self) -> None:
        fills = [gradient((0.0, 0.0), (1.0, 1.0))]
        flat = shape(absoluteBoundingBox=box(0, 0, 200, 100), fills=fills)
        css = "linear-gradient(116.57deg, #000000 0%, #FFFFFF 100%)"
        self.assertIn(css, self.line(flat))
        turned = shape(
            absoluteBoundingBox=box(0, 0, 100, 200), fills=fills, rotation=math.pi / 2
        )
        self.assertIn(f"background {css}; rotation 90deg of a 200×100 box", self.line(turned))
        export_design(self.root / "bundle", self.root / "spec.json", format="json")
        element = read_json(self.root / "spec.json")["screens"][0]["elements"][1]
        self.assertNotIn("backgroundGradient", element["style"])
        self.assertIn(css, element["specLine"])

    def test_a_gradient_in_a_box_of_unknown_size_is_marked(self) -> None:
        # At 45 degrees the outer box does not say how long the sides are.
        node = shape(fills=[gradient((0.0, 0.0), (1.0, 1.0))], rotation=-math.pi / 4)
        line = self.line(node)
        self.assertIn("⚠ not expressed: linear gradient, stops #000000 0%, #FFFFFF 100%", line)
        self.assertIn("on a rotated box whose own size is unknown", line)
        self.assertNotIn("linear-gradient(", line)
        # The evidence can also give the size outright.
        self.assertIn("linear-gradient(", self.line({**node, "size": {"x": 80.0, "y": 61.0}}))

    def test_a_box_under_a_rotated_parent_keeps_its_own_size(self) -> None:
        def spec(width: float, height: float) -> str:
            return self.spec(
                shape(
                    size={"x": width, "y": height},
                    absoluteBoundingBox=box(100, 100, 56.56854, 56.56854),
                ),
                rotation=-math.pi / 4, size={"x": 200, "y": 200},
                absoluteBoundingBox=box(0, 0, 282.84271, 282.84271),
            )

        self.assertIn("a 20×60 box turned with its parent", spec(20, 60))
        self.assertIn("a 60×20 box turned with its parent", spec(60, 20))

    def test_a_blur_that_is_cut_off_says_so(self) -> None:
        blurred = shape(effects=[{"type": "LAYER_BLUR", "radius": 20, "visible": True}])
        for clips in (True, False):
            spec = self.spec(
                blurred, absoluteBoundingBox=box(20, 30, 100, 50), clipsContent=clips
            )
            self.assertEqual("clips content" in spec.split("## Layers")[1], clips)

    def test_a_range_that_resets_a_setting_says_so(self) -> None:
        node = label(
            "1:2", "A\nB", paragraphIndent=9.0, paragraphSpacing=12.0,
            characterStyleOverrides=[0, 0, 1],
            styleOverrideTable={
                "1": {
                    "fontWeight": 700, "paragraphIndent": 0.0, "paragraphSpacing": 0.0,
                    "textDecoration": "NONE", "letterSpacing": 0.0,
                }
            },
        )
        node["style"]["textDecoration"] = "STRIKETHROUGH"
        text, part = self.lines(node)
        self.assertIn("line-through; paragraph spacing 12; first-line indent 9", text)
        self.assertEqual(
            part,
            '  "B" → weight 700; tracking 0; no line-through; paragraph spacing 0; '
            "first-line indent 0",
        )
        export_design(self.root / "bundle", self.root / "spec.json", format="json")
        element = read_json(self.root / "spec.json")["screens"][0]["elements"][1]
        self.assertEqual(element["textRanges"][0]["style"]["paragraphSpacing"], 0)

    def test_a_decoration_on_every_character_is_one_style(self) -> None:
        node = label(
            "1:2", "Sign up", characterStyleOverrides=[4] * 7,
            styleOverrideTable={"4": {"textDecoration": "UNDERLINE"}},
        )
        self.assertEqual(
            self.lines(node),
            [
                'text "Sign up" 60×20 at (20, 30): Pretendard 500 14/22.4; '
                "tracking -0.35; #FFFFFF; underline (color not in REST data); "
                "width fixed; height fixed"
            ],
        )

    def test_the_variable_belongs_to_the_paint_it_is_shown_with(self) -> None:
        node = shape(
            fills=[
                {**RED, "boundVariables": {"color": alias(1)}},
                {**BLUE, "opacity": 0.5, "boundVariables": {"color": alias(2)}},
            ],
            boundVariables={"fills": [alias(1), alias(2)]},
        )
        names = {"VariableID:1:1": "red/500", "VariableID:2:1": "blue/500"}
        self.assertIn(
            "background top rgba(0, 0, 255, 0.5) (blue/500), below #FF0000 (red/500)",
            self.line(node, names=names),
        )
        export_design(self.root / "bundle", self.root / "spec.json", format="json")
        element = read_json(self.root / "spec.json")["screens"][0]["elements"][1]
        self.assertNotEqual(element["designTokens"].get("backgroundColor"), "red/500")


class VariableTest(LineTestCase):
    NESTED = {
        "rectangleCornerRadii": {
            f"RECTANGLE_{corner}_CORNER_RADIUS": alias(3)
            for corner in ("TOP_LEFT", "TOP_RIGHT", "BOTTOM_LEFT", "BOTTOM_RIGHT")
        },
        "individualStrokeWeights": {
            f"BORDER_{side}_WEIGHT": alias(4) for side in ("TOP", "RIGHT", "BOTTOM", "LEFT")
        },
        "size": {"x": alias(5), "y": alias(6)},
        "somethingNew": {"INNER": {"DEEPER": alias(7)}},
    }

    def _node(self) -> dict[str, Any]:
        return shape(
            cornerRadius=8.0, strokes=[BLUE], strokeWeight=1.0,
            fills=[
                gradient(
                    (0.5, 0.0), (0.5, 1.0),
                    gradientStops=[
                        {"position": 0.0, "color": BLACK, "boundVariables": {"color": alias(1)}},
                        {"position": 1.0, "color": WHITE},
                    ],
                )
            ],
            boundVariables=self.NESTED,
        )

    def test_a_binding_is_never_a_gap(self) -> None:
        bundle = self.bundle(self._node())
        self.assertEqual(read_json(bundle / "property-accounting.json")["violations"], [])
        result = export_design(bundle, self.root / "spec.md")
        self.assertEqual(result["fidelity"]["notCompiled"], 0)
        self.assertEqual(result["fidelity"]["unknownProperties"], 0)
        self.assertEqual(result["notes"], [])

    def test_unknown_names_are_in_one_table(self) -> None:
        text = self.spec(self._node())
        body, _, table = text.partition("## Variables\n")
        self.assertNotIn("VariableID", body)
        self.assertIn("- Variables (6): their names were not available", body)
        for row in (
            "| `VariableID:1:1` | #000000 | fill color | 1 |",
            "| `VariableID:3:1` | 8 | radius | 1 |",
            "| `VariableID:4:1` | 1 | border width | 1 |",
            "| `VariableID:5:1` | 100 | width | 1 |",
            "| `VariableID:6:1` | 50 | height | 1 |",
        ):
            self.assertIn(row, table)

    def test_known_names_are_next_to_their_values(self) -> None:
        names = {
            f"VariableID:{number}:1": name
            for number, name in enumerate(("ink", "", "corner/m", "line", "card/w", "card/h", "x"), 1)
            if name
        }
        text = self.spec(self._node(), names=names)
        line = next(line for line in text.splitlines() if '"Target"' in line)
        self.assertIn("radius 8 (corner/m)", line)
        self.assertIn("border 1 (line) solid #0000FF inside", line)
        self.assertIn("#FFFFFF 100%) (ink)", line)
        self.assertNotIn("VariableID", text)
        self.assertNotIn("## Variables", text)

    def test_names_on_text(self) -> None:
        node = label(
            "1:2", "Price", fills=[{**RED, "boundVariables": {"color": alias(1)}}],
            boundVariables={"fontSize": [alias(2)], "fontFamily": [alias(3)]},
        )
        names = {"VariableID:1:1": "ink", "VariableID:2:1": "type/m", "VariableID:3:1": "sans"}
        self.assertIn(
            "Pretendard 500 14/22.4 (family sans, size type/m); tracking -0.35; #FF0000 (ink)",
            self.line(node, names=names),
        )

    def test_a_variable_inside_a_text_range_counts(self) -> None:
        stops = [{"position": 0.0, "color": BLACK, "boundVariables": {"color": alias(8)}}]
        node = label(
            "1:2", "AB", characterStyleOverrides=[0, 1],
            styleOverrideTable={
                "1": {"fills": [gradient((0.0, 0.0), (1.0, 0.0), gradientStops=stops)]}
            },
        )
        self.assertIn("| `VariableID:8:1` | #000000 | fill color | 1 |", self.spec(node))


class PaintTest(LineTestCase):
    def test_what_cannot_be_seen_is_not_printed(self) -> None:
        node = shape(
            opacity=1.0, blendMode="NORMAL",
            fills=[RED, solid(0, 0, 0, opacity=0.0), solid(0, 0, 0, visible=False)],
            strokes=[BLUE], strokeWeight=0.0,
            effects=[{"type": "DROP_SHADOW", "visible": True, "radius": 4, "color": rgba(0, 0, 0, 0)}],
            constraints={"horizontal": "LEFT", "vertical": "TOP"},
        )
        self.assertEqual(
            self.line(node), 'rectangle "Target" 100×50 at (20, 30): background #FF0000'
        )

    def test_image_over_color(self) -> None:
        image = {"type": "IMAGE", "imageRef": "abc", "scaleMode": "FIT", "opacity": 0.2}
        text = self.spec(shape(fills=[RED, image]))
        self.assertIn(
            "background top image fill contain (imageRef abc, opacity 0.2, which an export of "
            "this layer already has), below #FF0000; `1:2`",
            text,
        )
        self.assertIn("- Layers filled with an image (1): `1:2`.", text)

    def test_an_exported_picture_already_has_the_opacity_of_its_layer(self) -> None:
        had = "opacity 0.8, which an export of this layer already has"
        photo = shape(fills=[IMAGE], opacity=0.8)
        text = self.spec(photo)
        self.assertIn(f"image fill cover (imageRef abc); {had}; `1:2`", text)
        self.assertIn(
            "A picture exported from the layer already has the opacity, radius, shadows and "
            "rotation on its line, and the layers inside it: do not add those again. The "
            "original image has none of them.",
            text,
        )
        icon = vector("1:2", opacity=0.8)
        text = self.spec(icon)
        self.assertIn(f"; {had}; export `1:2`", text)
        # The picture can also be in the letters, of a text or of a part of it.
        text = label(
            "1:2", "AB", opacity=0.8, characterStyleOverrides=[1, 1],
            styleOverrideTable={"1": {"fills": [IMAGE]}},
        )
        self.assertIn(had, self.line(text))

    def test_only_a_picture_has_an_export_with_its_opacity(self) -> None:
        # What a frame fades is built from parts, and each part is exported unfaded.
        frame, photo, icon = self.lines(
            frame_node(
                "1:2", name="Card", opacity=0.8, absoluteBoundingBox=box(20, 30, 300, 200),
                children=[shape("1:3", fills=[IMAGE]), vector("1:4", name="Bell")],
            )
        )
        self.assertTrue(frame.endswith(": opacity 0.8"), frame)
        for line in (frame, photo, icon):
            self.assertNotIn("already has", line)

    def test_borders(self) -> None:
        node = shape(strokes=[BLUE], strokeWeight=2.0, strokeAlign="CENTER")
        self.assertIn("border 2 solid #0000FF center", self.line(node))
        sides = {"top": 0.0, "right": 0.0, "bottom": 1.5, "left": 0.0}
        self.assertIn(
            "border-bottom 1.5 solid #0000FF outside",
            self.line({**node, "individualStrokeWeights": sides, "strokeAlign": "OUTSIDE"}),
        )
        self.assertIn(
            "border 1 0 1.5 0 solid #0000FF outside",
            self.line(
                {**node, "individualStrokeWeights": {**sides, "top": 1.0}, "strokeAlign": "OUTSIDE"}
            ),
        )

    def test_opacity_is_its_own_phrase(self) -> None:
        node = shape(fills=[{**RED, "opacity": 0.5}], opacity=0.5)
        self.assertTrue(
            self.line(node).endswith("background rgba(255, 0, 0, 0.5); opacity 0.5")
        )

    def test_mask_and_blend_mode(self) -> None:
        mask = shape("1:2", isMask=True, name="Window")
        photo = shape("1:3", blendMode="LINEAR_BURN")
        first, second = self.lines(mask, photo)
        self.assertIn(
            "⚠ not expressed: mask (ALPHA): paints nothing itself, and cuts the layers "
            "after it in the same parent to its shape; `1:2`",
            first,
        )
        self.assertIn("⚠ not expressed: blend mode LINEAR_BURN; `1:3`", second)

    def test_grid(self) -> None:
        node = frame_node(
            "1:2", name="Board", layoutMode="GRID", gridColumnCount=2, gridRowCount=1,
            gridColumnGap=12.0, gridColumnsSizing="repeat(2,minmax(0,1fr))",
            children=[label("1:3", "A", gridColumnAnchorIndex=1, gridRowAnchorIndex=0)],
        )
        text = self.spec(node)
        self.assertIn("grid; columns repeat(2,minmax(0,1fr)); rows 1; column-gap 12", text)
        self.assertIn("grid-column 2; grid-row 1", text)
        # The spec can say these, so here they are not unknown.
        self.assertNotIn("Unknown", text)


class TextTest(LineTestCase):
    def test_a_font_with_its_own_line_height(self) -> None:
        node = label("1:2", "Hi")
        node["style"].update(
            lineHeightUnit="INTRINSIC_%", lineHeightPx=16.8, letterSpacing=0.0, fontSize=14.0
        )
        self.assertEqual(
            self.line(node),
            'text "Hi" 60×20 at (20, 30): Pretendard 500 14/normal (16.8); #FFFFFF; '
            "width fixed; height fixed",
        )

    def hugging(self, height: float, characters: str = "Hi", **style: Any) -> dict[str, Any]:
        """A text whose box follows its lines, as most in a design do."""

        node = label("1:2", characters)
        node["absoluteBoundingBox"] = box(20, 30, 60, height)
        node["style"].update(
            {"lineHeightUnit": "FONT_SIZE_%", "textAutoResize": "HEIGHT", **style}
        )
        return node

    def test_a_line_height_is_the_one_the_box_was_made_with(self) -> None:
        # Figma gives every line whole px. Stacked with 22.4 each line would add 0.4.
        both = {"textAutoResize": "WIDTH_AND_HEIGHT"}
        for text, height, style, expected in (
            ("Hi", 22, {}, "14/22 (Figma 22.4)"),
            ("Hi", 22, both, "14/22 (Figma 22.4)"),
            ("One long text on four lines", 88, {}, "14/22 (Figma 22.4)"),
            ("A\nB\u2028C", 66, both, "14/22 (Figma 22.4)"),
            ("Hi", 29, {"lineHeightPx": 28.8}, "14/29 (Figma 28.8)"),
            ("On two lines", 57.999996, {"lineHeightPx": 28.8}, "14/29 (Figma 28.8)"),
            # Halves go either way; the box says which.
            ("Hi", 25, {"lineHeightPx": 24.5}, "14/25 (Figma 24.5)"),
            ("Hi", 24, {"lineHeightPx": 24.5}, "14/24 (Figma 24.5)"),
            # 24 and 25, or 22 and 22.4, both divide these: the typed lines decide.
            ("\n" * 23, 600, {"lineHeightPx": 24.5, **both}, "14/25 (Figma 24.5)"),
            ("\n" * 55, 1232, both, "14/22 (Figma 22.4)"),
            ("Hi", 17, {"lineHeightPx": 16.8, "lineHeightUnit": "INTRINSIC_%"},
             "14/17 (Figma normal 16.8)"),
            # Only between paragraphs, and there is one.
            ("Hi", 22, {"paragraphSpacing": 20}, "14/22 (Figma 22.4)"),
            ("A\u2028B", 44, {"paragraphSpacing": 4}, "14/22 (Figma 22.4)"),
            # No more lines than it may have, however many are typed.
            ("A\nB\nC", 44, {"maxLines": 2, "textTruncation": "ENDING"}, "14/22 (Figma 22.4)"),
            ("\n" * 24, 600, {"lineHeightPx": 24.5, "maxLines": 24, "textTruncation": "ENDING"},
             "14/25 (Figma 24.5)"),
        ):
            with self.subTest(text=text, height=height, style=style):
                printed = self.spec(self.hugging(height, text, **style))
                self.assertIn(f"Pretendard 500 {expected}; ", printed)
                self.assertIn(
                    "- `(Figma 22.4)` after a line height is Figma's own value", printed
                )

    def test_a_line_height_without_proof_stays_as_it_was(self) -> None:
        both = {"textAutoResize": "WIDTH_AND_HEIGHT"}
        for text, height, style, layer in (
            ("Hi", 22, {"textAutoResize": "NONE"}, {}),
            ("Hi", 44, {"textAutoResize": "TRUNCATE"}, {}),
            ("Hi", 22, {"textAutoResize": None}, {}),
            ("Hi", 22, {}, {"layoutSizingVertical": "FIXED"}),
            ("Hi", 44, {}, {"layoutSizingVertical": "FILL"}),
            ("Hi", 44, {}, {"minHeight": 44}),
            ("Hi", 44, {}, {"minHeight": 44, "size": {"x": 60, "y": 43.999996}}),
            ("Hi", 44, {"maxLines": 1, "textTruncation": "ENDING"}, {}),
            # Whole lines of 22 do not fill these, or the text has another number of them.
            ("Hi", 30, {}, {}),
            ("Hi", 22.4, {}, {}),
            ("On two lines", 44.8, {}, {}),
            ("Hi", 44, both, {}),
            ("A\nB\nC", 44, {}, {}),
            # 55 lines of 22.4 or 56 of 22: nothing here says which.
            ("A long text", 1232, {}, {}),
            # 23 + 20 + 23, which 22 divides as well.
            ("A\nB", 66, {"lineHeightPx": 22.5, "paragraphSpacing": 20}, {}),
            ("A\nB", 66, {"lineHeightPx": 22.5, "listSpacing": 20}, {}),
            ("Hi", 22, {"leadingTrim": "CAP_HEIGHT"}, {}),
        ):
            with self.subTest(text=text, height=height, style=style, layer=layer):
                printed = self.spec({**self.hugging(height, text, **style), **layer})
                own = style.get("lineHeightPx", 22.4)
                self.assertIn(f"Pretendard 500 14/{own}; ", printed)
                self.assertNotIn("(Figma", printed)
        whole = self.spec(self.hugging(48, "On two lines", lineHeightPx=24.0))
        self.assertIn("14/24; tracking", whole)
        self.assertNotIn("(Figma", whole)

    def test_a_style_that_is_not_one_is_a_warning(self) -> None:
        node = {
            **self.hugging(22), "style": "MIXED",
            "layoutSizingHorizontal": "HUG", "layoutSizingVertical": "HUG",
        }
        self.assertIn("⚠", self.line(node))

    def test_no_line_height_without_a_size_to_print_it_with(self) -> None:
        node = self.hugging(22)
        del node["style"]["fontSize"]
        self.assertIn(": Pretendard 500; tracking", self.line(node))

    def test_the_line_height_of_a_turned_text_comes_from_its_own_box(self) -> None:
        node = self.hugging(60)
        node.update(
            absoluteBoundingBox=box(20, 30, 22, 60), size={"x": 60.0, "y": 22.0},
            rotation=-math.pi / 2,
        )
        self.assertIn("14/22 (Figma 22.4)", self.line(node))

    def test_a_drawn_line_height_next_to_variable_names(self) -> None:
        node = self.hugging(22)
        node["boundVariables"] = {"lineHeight": [alias(1)], "fontFamily": [alias(2)]}
        names = {"VariableID:1:1": "leading/m", "VariableID:2:1": "sans"}
        self.assertIn(
            "Pretendard 500 14/22 (Figma 22.4, family sans, line height leading/m); tracking",
            self.line(node, names=names),
        )

    def test_a_drawn_line_height_in_a_text_with_ranges(self) -> None:
        def ranged(entry: dict[str, Any], overrides: list[int], **style: Any) -> list[str]:
            return self.lines(
                {
                    **self.hugging(44, "A\nB", **style),
                    "characterStyleOverrides": overrides, "styleOverrideTable": {"1": entry},
                }
            )

        # A range with the line height of the text says nothing about it.
        first, part = ranged({"fontWeight": 700, "lineHeightPx": 22.399999618530273}, [0, 0, 1])
        self.assertIn("14/22 (Figma 22.4)", first)
        self.assertEqual(part, '  "B" → weight 700')
        # One with only a size has the line height of the text, as drawn.
        _, part = ranged({"fontSize": 12}, [0, 0, 1], lineHeightUnit="PIXELS")
        self.assertEqual(part, '  "B" → size 12/22')
        # One with its own has a part in the height of the box: no proof for either.
        first, part = ranged({"fontSize": 12}, [0, 0, 1], lineHeightPercentFontSize=160)
        self.assertIn("14/22.4; tracking", first)
        self.assertEqual(part, '  "B" → size 12/19.2')
        # Over the whole text, the range's line height is the one the box shows.
        (line,) = ranged({"lineHeightPx": 21.6}, [1, 1, 1])
        self.assertIn("14/22 (Figma 21.6); tracking", line)
        first, *_ = self.lines(
            {
                **self.hugging(44, "A\nB"), "characterStyleOverrides": [1, 1, 2],
                "styleOverrideTable": {"1": {"lineHeightPx": 24}, "2": {"lineHeightPx": 20}},
            }
        )
        self.assertIn("14/22.4; tracking", first)

    def test_alignment_only_where_it_shows(self) -> None:
        node = label("1:2", "Hi")
        node["style"].update(
            textAlignHorizontal="CENTER", textAlignVertical="CENTER", textAutoResize="WIDTH_AND_HEIGHT"
        )
        self.assertNotIn("align", self.line(node))
        node["style"]["textAutoResize"] = "NONE"
        node["absoluteBoundingBox"] = box(20, 30, 200, 48)
        self.assertIn("text-align center; vertical-align middle", self.line(node))

    def test_a_range_is_quoted_exactly(self) -> None:
        node = label(
            "1:2", "Help? Contact support", characterStyleOverrides=[0] * 6 + [2] * 15,
            styleOverrideTable={"2": {"fontFamily": "Nunito", "fontWeight": 600, "fills": [BLUE]}},
        )
        self.assertEqual(self.lines(node)[1], '  "Contact support" → Nunito 600; #0000FF')

    def test_a_repeated_word_says_which_one(self) -> None:
        node = label(
            "1:2", "no no", characterStyleOverrides=[0, 0, 0, 1, 1],
            styleOverrideTable={"1": {"fontWeight": 700}},
        )
        self.assertEqual(
            self.lines(node)[1], '  "no" (characters 4–5 of the string) → weight 700'
        )

    def test_the_same_letters_in_a_row_say_which_ones(self) -> None:
        for overrides, where in (([0, 1, 1], "2–3"), ([1, 1, 0], "1–2")):
            node = label(
                "1:2", "aaa", characterStyleOverrides=overrides,
                styleOverrideTable={"1": {"fontWeight": 700}},
            )
            self.assertEqual(
                self.lines(node)[-1],
                f'  "aa" (characters {where} of the string) → weight 700',
            )
        # Counted as a reader counts, not in the UTF-16 units of Figma.
        node = label(
            "1:2", "😀a😀a", characterStyleOverrides=[0, 0, 0, 1, 1, 0],
            styleOverrideTable={"1": {"fontWeight": 700}},
        )
        self.assertEqual(
            self.lines(node)[-1], '  "😀" (character 3 of the string) → weight 700'
        )

    def test_a_line_height_follows_the_size_of_its_range(self) -> None:
        for unit, extra, expected in (
            ("FONT_SIZE_%", {}, "size 28/42"),
            ("PIXELS", {}, "size 28/21"),
            ("INTRINSIC_%", {}, "size 28/normal (42)"),
            ("INTRINSIC_%", {"fontFamily": "Rubik"}, "Rubik 500 size 28/normal"),
        ):
            with self.subTest(unit=unit, extra=extra):
                node = label(
                    "1:2", "AB", characterStyleOverrides=[0, 1],
                    styleOverrideTable={"1": {"fontSize": 28, **extra}},
                )
                node["style"].update(
                    fontSize=14, lineHeightPx=21, lineHeightUnit=unit,
                    lineHeightPercentFontSize=150,
                )
                self.assertEqual(self.lines(node)[-1], f'  "B" → {expected}')
                # Over the whole text the size is the text's own, and so is this.
                node["characterStyleOverrides"] = [1, 1]
                size = expected.rpartition("size ")[2]
                self.assertIn(f" {size}; tracking", self.line(node))

    def test_lists_and_truncation(self) -> None:
        node = label("1:2", "One\nTwo", lineTypes=["UNORDERED", "UNORDERED"], lineIndentations=[1, 1])
        node["style"].update(textTruncation="ENDING", maxLines=2)
        text = self.spec(node)
        self.assertIn("bullet list", text)
        self.assertIn("cut off with an ellipsis after 2 lines", text)
        self.assertIn("The markers of a bullet or numbered list are not part of the string.", text)


class GraphicTest(LineTestCase):
    def test_an_icon_is_one_line(self) -> None:
        icon = frame_node(
            "1:2", name="Bell", absoluteBoundingBox=box(20, 30, 24, 24),
            children=[
                vector("1:3"),
                vector("1:4", fills=[], strokes=[BLUE], strokeWeight=1.5),
                vector("1:5", visible=False),
            ],
        )
        text = self.spec(icon)
        self.assertIn(
            '- graphic "Bell" 24×24 at (20, 30): #FF0000; stroke #0000FF 1.5; export `1:2`', text
        )
        self.assertIn("- Graphics to export from Figma (1): `1:2` Bell.", text)
        self.assertNotIn("1:3", text)

    def test_a_container_that_paints_a_box_keeps_it(self) -> None:
        button = frame_node(
            "1:2", name="Close", absoluteBoundingBox=box(20, 30, 40, 40), fills=[RED],
            cornerRadius=20.0, children=[vector("1:3")],
        )
        first, second = self.lines(button)
        self.assertEqual(first, 'frame "Close" 40×40 at (20, 30): background #FF0000; radius 20')
        self.assertEqual(second, "  graphic 12×12 at (20, 30): #FF0000; export `1:3`")

    def test_two_icons_in_a_row_stay_two(self) -> None:
        row = frame_node(
            "1:2", name="Tools", absoluteBoundingBox=box(20, 30, 60, 24), layoutMode="HORIZONTAL",
            itemSpacing=12.0, children=[
                vector("1:3"), vector("1:4", absoluteBoundingBox=box(36, 30, 12, 12)),
            ],
        )
        text = self.spec(row)
        self.assertIn("- Graphics to export from Figma (2): `1:3`, `1:4`.", text)
        self.assertIn("same as above at (36, 30); ids: `1:4`", text)

    def test_a_line_and_a_full_ellipse_are_css(self) -> None:
        rule = {
            "id": "1:2", "name": "Line 1", "type": "LINE", "strokes": [BLUE], "strokeWeight": 1.0,
            "absoluteBoundingBox": box(0, 10, 200, 0),
        }
        dot = shape("1:3", "ELLIPSE", name="Ellipse 2", absoluteBoundingBox=box(0, 20, 8, 8))
        self.assertEqual(
            self.lines(rule, dot),
            ["line 200×0 at (0, 10): 1 solid #0000FF", "ellipse 8×8 at (0, 20): background #FF0000"],
        )

    def test_a_line_that_was_turned_upright_is_just_an_upright_line(self) -> None:
        rule = vector(
            "1:2", name="Line 7", fills=[], strokes=[BLUE], strokeWeight=1.0,
            rotation=-math.pi / 2, size={"x": 8.0, "y": 0.0},
            relativeTransform=[[0.0, 1.0, 24.0], [-1.0, 0.0, 14.0]],
            absoluteBoundingBox=box(24, 6, 0, 8),
        )
        self.assertEqual(self.lines(rule), ["line 0×8 at (24, 6): 1 solid #0000FF"])
        # Any other turn shows, and so does the way a gradient runs.
        slanted = {
            **rule, "rotation": -math.pi / 4, "absoluteBoundingBox": box(24, 6, 5.66, 5.66),
            "relativeTransform": [[0.7071068, 0.7071068, 24.0], [-0.7071068, 0.7071068, 14.0]],
        }
        self.assertIn("rotation -45deg of a 8×0 box", self.line(slanted))
        # Where the dashes start depends on which way it was turned.
        self.assertIn("rotation", self.line({**rule, "strokeDashes": [4.0, 2.0]}))

    def test_one_component_used_twice_is_exported_once(self) -> None:
        def star(number: int, color: dict[str, Any]) -> dict[str, Any]:
            return {
                **frame_node(
                    f"2:{number}", name="Rating", absoluteBoundingBox=box(20 * number, 30, 16, 16),
                    componentId="9:9",
                    children=[
                        vector(
                            f"I2:{number};9:10", fills=[color],
                            absoluteBoundingBox=box(20 * number, 30, 16, 16),
                        )
                    ],
                ),
                "type": "INSTANCE",
            }

        text = self.spec(star(1, RED), label("1:3", "x"), star(2, RED), label("1:4", "y"), star(3, BLUE))
        self.assertIn("- Graphics to export from Figma (2): `2:1` Rating ×2, `2:3` Rating.", text)

    def test_an_outline_is_never_printed(self) -> None:
        path = [{"path": "M0 0L12 12Z", "windingRule": "NONZERO"}]
        node = vector("1:2", fillGeometry=path, strokeGeometry=path)
        for options in ({}, {"all_properties": True}, {"format": "json"}):
            self.assertNotIn("M0 0L12", self.spec(node, options=options))

    def test_the_outline_of_a_photo_is_printed(self) -> None:
        """An image is no graphic to export, so nothing else would tell its form."""

        def photo(path: str | None, **overrides: Any) -> dict[str, Any]:
            geometry = {} if path is None else {
                "fillGeometry": [{"path": path, "windingRule": "NONZERO", **overrides}]
            }
            return vector("1:2", fills=[IMAGE], **geometry)

        wave = "M0 0L12 0L12 8C8 12 4 6 0 12Z"
        text = self.spec(photo(wave))
        self.assertIn(f'image fill cover (imageRef abc); outline path("{wave}"); `1:2`', text)
        self.assertIn("`outline` on a shape is its edge", text)
        self.assertIn(
            f'outline path(evenodd, "{wave}")', self.line(photo(wave, windingRule="EVENODD"))
        )
        # Its box, however it is drawn, says nothing new.
        for path in ("M0 0L12 0L12 12L0 12L0 0Z", "M0 0H12V12H0V0Z", "M12 12L0 12L0 0L12 0Z"):
            self.assertNotIn("outline", self.line(photo(path)))
        for path in (
            "M0 0L12 0L12 12Z", "M0 0L12 12L0 12L12 0Z", "M0 0L12 0L12 6L0 12Z",
            "M0 0H12V12H0H12Z", "M0 0H12V12H0ZM3 3H9V9H3Z", "M0 0H12V12ZH0V12Z", "M0 0C12 0 12 0 12 12L0 12Z",
        ):
            self.assertIn("outline path(", self.line(photo(path)))
        # CSS takes one path. Two that do not touch can be one; others cannot be sure.
        def pair(*paths: str) -> str:
            return self.line(vector("1:2", fills=[IMAGE], fillGeometry=[
                {"path": path, "windingRule": "NONZERO"} for path in paths
            ]))

        self.assertIn(
            'outline path("M0 0L6 0L0 6ZM12 12L6 12L12 6Z")',
            pair("M0 0L6 0L0 6Z", "M12 12L6 12L12 6Z"),
        )
        self.assertIn(
            "⚠ not expressed: its outline, 2 paths that may overlap",
            pair("M0 0L12 0L0 12Z", "M12 12L6 12L12 0Z"),
        )
        self.assertIn(
            "⚠ not expressed: the lines its stroke follows",
            self.line({**photo(wave), "strokes": [BLUE], "strokeWeight": 1.0}),
        )
        # What cannot be said is said to be missing.
        self.assertIn("⚠ not expressed: its outline, which the evidence", self.line(photo(None)))
        long = self.line(photo("M0 0" + "L1 1" * 200 + "Z"))
        self.assertIn("⚠ not expressed: its outline, a path of", long)
        self.assertNotIn("L1 1", long)

    def test_the_slice_of_a_round_photo_is_printed(self) -> None:
        def photo(start: float, end: float, hole: float) -> str:
            arc = {"startingAngle": start, "endingAngle": end, "innerRadius": hole}
            return self.line(shape(kind="ELLIPSE", fills=[IMAGE], arcData=arc))

        self.assertNotIn("slice", photo(0.0, 2 * math.pi, 0.0))
        self.assertIn(
            "only the slice from 0deg to 90deg, clockwise from 3 o'clock; `1:2`",
            photo(0.0, math.pi / 2, 0.0),
        )
        self.assertIn(
            "to 90deg, clockwise from 3 o'clock, with a hole of 60% of the radius",
            photo(0.0, math.pi / 2, 0.6),
        )
        self.assertIn("a ring, with a hole of 60% of the radius", photo(0.0, 2 * math.pi, 0.6))

    def test_the_area_of_an_exported_photo(self) -> None:
        """A parent cuts the PNG of a photo, which would be stretched back into the box."""

        photo = shape(fills=[IMAGE], absoluteBoundingBox=box(0, -30, 100, 130))
        cut = {**photo, "absoluteRenderBounds": box(0, 0, 100, 100)}
        self.assertIn("drawn 100×100 at (0, 0)", self.line(cut))
        whole = {**photo, "absoluteRenderBounds": box(0, -30, 100, 130)}
        self.assertNotIn("drawn", self.line(whole))
        # Only a photo fills its box to the edges.
        icon = vector("1:2", absoluteRenderBounds=box(22, 32, 8, 8))
        self.assertNotIn("drawn", self.line(icon, clipsContent=True))
        # But a drawing can be cut as well.
        icon.update(
            absoluteBoundingBox=box(0, -30, 100, 130), absoluteRenderBounds=box(0, 0, 100, 100)
        )
        self.assertIn("drawn 100×100 at (0, 0)", self.line(icon, clipsContent=True))
        icon.update(
            absoluteBoundingBox=box(0, 0, 20, 20), absoluteRenderBounds=box(10, 10, 10, 10)
        )
        self.assertIn("drawn", self.line(icon, clipsContent=True, cornerRadius=50.0))
        self.assertNotIn("drawn", self.line(icon, clipsContent=True, cornerRadius=1.0))

    def test_two_paints_on_a_line_say_which_is_on_top(self) -> None:
        rule = {
            "id": "1:2", "name": "Line 1", "type": "LINE", "strokes": [BLUE, RED],
            "strokeWeight": 1.0, "absoluteBoundingBox": box(0, 10, 200, 0),
        }
        self.assertEqual(
            self.line(rule), "line 200×0 at (0, 10): 1 solid top #FF0000, below #0000FF"
        )

    def test_a_text_says_when_it_does_not_hug(self) -> None:
        def sizes(**source: Any) -> list[str]:
            found = self.line(label("1:3", "Hi", **source), layoutMode="VERTICAL").split("; ")
            return [item for item in found if item.startswith(("width", "height"))]

        for across, down, expected in (
            ("HUG", "HUG", []),
            ("FILL", "HUG", ["width fill"]),
            ("FIXED", "HUG", ["width fixed"]),
            ("FIXED", "FIXED", ["width fixed", "height fixed"]),
            ("HUG", "FILL", ["height fill"]),
        ):
            with self.subTest(across=across, down=down):
                self.assertEqual(
                    sizes(layoutSizingHorizontal=across, layoutSizingVertical=down), expected
                )

    def test_a_graphic_says_what_decides_its_size(self) -> None:
        def icon(**source: Any) -> str:
            return self.line(vector("1:2", **source), layoutMode="VERTICAL")

        self.assertIn("; width fill; height hug;", icon(
            layoutSizingHorizontal="FILL", layoutSizingVertical="HUG",
        ))
        self.assertNotIn("width", icon(layoutSizingHorizontal="FIXED"))

    def test_a_wrapper_around_a_graphic_keeps_its_sizing(self) -> None:
        def wrapped(outer: str, inner: str) -> list[str]:
            size = {"layoutSizingVertical": "FIXED", "absoluteBoundingBox": box(20, 30, 80, 80)}
            wrap = frame_node(
                "1:2", name="Wrap", layoutSizingHorizontal=outer, fills=[], **size,
                children=[
                    vector("1:3", layoutSizingHorizontal=inner, **size),
                    # Draws nothing, but keeps the frame from being the graphic itself.
                    frame_node("1:4", fills=[], children=[], absoluteBoundingBox=box(20, 30, 9, 9)),
                ],
            )
            lines = self.lines(wrap, layoutMode="VERTICAL")
            self.assertIn("export `1:3`", lines[-1])
            return lines

        for outer, inner in (("FIXED", "FIXED"), ("FIXED", "HUG"), ("FIXED", "FILL"), ("HUG", "FIXED")):
            with self.subTest(outer=outer, inner=inner):
                [line] = wrapped(outer, inner)
                self.assertNotIn("width", line)
        [line] = wrapped("FILL", "FILL")
        self.assertIn("; width fill;", line)
        # The frame stretches, and the picture in it does not.
        self.assertEqual(len(wrapped("FILL", "FIXED")), 2)

    def test_a_frame_that_stretches_around_a_graphic_is_not_the_graphic(self) -> None:
        def framed(outer: str, inner: str, side: int = 80) -> list[str]:
            same = {"absoluteBoundingBox": box(20, 30, side, side), "layoutSizingVertical": "FIXED"}
            return self.lines(
                frame_node(
                    "1:2", name="Art", layoutMode="VERTICAL", fills=[], **same,
                    layoutSizingHorizontal=outer,
                    children=[vector("1:3", layoutSizingHorizontal=inner, **same)],
                ),
                layoutMode="VERTICAL",
            )

        [line] = framed("FILL", "FILL")
        self.assertIn("width fill; export `1:2`", line)
        frame, graphic = framed("FILL", "FIXED")
        self.assertIn("width fill", frame)
        self.assertIn("export `1:3`", graphic)
        self.assertNotIn("fill", graphic)
        self.assertEqual(len(framed("FILL", "FIXED", side=24)), 2)

    def test_a_fixed_frame_between_two_that_fill_is_kept(self) -> None:
        def sized(width: str, **more: Any) -> dict[str, Any]:
            return {
                "absoluteBoundingBox": box(20, 30, 80, 80), "layoutSizingVertical": "FIXED",
                "layoutSizingHorizontal": width, **more,
            }

        inner = frame_node(
            "1:3", name="Middle", **sized("FIXED", layoutMode="VERTICAL", fills=[]),
            children=[text_node("1:4", "Hi", **sized("FILL"))],
        )
        outer = frame_node(
            "1:2", name="Outer", **sized("FILL", layoutMode="VERTICAL", fills=[]), children=[inner]
        )
        frame, text = self.lines(outer, layoutMode="VERTICAL")
        self.assertIn("width fill", frame)
        self.assertIn("width fixed", text)

    def test_a_recorded_frame_around_a_text_without_evidence_is_kept(self) -> None:
        text = label("1:3", "Hi")
        frame = frame_node(
            "1:2", name="Wrap", fills=[], children=[text],
            absoluteBoundingBox=text["absoluteBoundingBox"],
        )
        bundle = self.bundle(frame)
        self.strip_evidence(bundle, "1:3")
        export_design(bundle, self.root / "old.md")
        lines = (self.root / "old.md").read_text(encoding="utf-8").splitlines()
        self.assertTrue(any('frame "Wrap"' in line for line in lines))
        self.assertTrue(any("sizing not recorded" in line for line in lines))

    def strip_evidence(self, bundle: Path, only: str | None = None) -> None:
        """Take Figma's own properties out of a bundle, as before 1.0."""

        for path in bundle.rglob("*.json"):
            data = read_json(path)
            if not isinstance(data, dict):
                continue
            for screen in [data, *(data.get("screens") or [])]:
                for element in screen.get("elements") or [] if isinstance(screen, dict) else []:
                    if only in (None, element.get("nodeId")):
                        element.pop("figma", None)
            write_json(path, data)

    def test_the_sizing_of_a_text_without_evidence_is_open(self) -> None:
        bundle = self.bundle(label("1:3", "Hi"))
        self.strip_evidence(bundle)
        export_design(bundle, self.root / "old.md")
        text = (self.root / "old.md").read_text(encoding="utf-8")
        [line] = [item for item in text.splitlines() if 'text "Hi"' in item]
        self.assertIn("sizing not recorded", line)
        self.assertNotIn("fixed", line)

    def test_locked_proportions(self) -> None:
        def ratio(x: float, y: float) -> str:
            return self.line(shape(targetAspectRatio={"x": x, "y": y}))

        self.assertIn(": aspect ratio locked; ", ratio(100, 50))
        self.assertIn(": aspect ratio locked; ", ratio(2, 1))
        self.assertIn(": aspect ratio locked to 16:9; ", ratio(16, 9))
        self.assertIn("aspect ratio locked", self.line(vector("1:2", preserveRatio=True)))

    def test_a_border_with_something_inside_says_it_takes_no_room(self) -> None:
        def bordered(*children: dict[str, Any], **source: Any) -> str:
            return self.line(
                frame_node(
                    "1:2", name="Card", absoluteBoundingBox=box(0, 0, 100, 100),
                    strokes=[BLUE], strokeWeight=1.0, strokeAlign="INSIDE",
                    children=list(children), **source,
                )
            )

        inner = shape("1:3")
        self.assertIn("border 1 solid #0000FF inside, takes no room", bordered(inner))
        self.assertIn("inside, takes no room", bordered(inner, layoutMode="VERTICAL"))
        self.assertNotIn("takes no room", bordered())
        counted = bordered(inner, layoutMode="VERTICAL", strokesIncludedInLayout=True)
        self.assertNotIn("takes no room", counted)
        self.assertIn("border takes layout space", counted)

    def test_a_color_of_one_area_counts(self) -> None:
        def mark(node_id: str, color: dict[str, Any], **overrides: Any) -> dict[str, Any]:
            return vector(
                node_id, fillOverrideTable={"1": {"fills": [color]}},
                fillGeometry=[{"path": "M0 0L12 6Z", "windingRule": "NONZERO", "overrideID": 1}],
                **overrides,
            )

        # Its only paint sits in the table.
        self.assertEqual(
            self.line(mark("1:2", BLUE, fills=[])),
            "graphic 12×12 at (20, 30): #0000FF; export `1:2`",
        )
        # The same two colors, on each other's areas.
        table = {"1": {"fills": [RED]}, "2": {"fills": [BLUE]}}
        spec = self.spec(*(
            vector(
                f"I2:{number};9:10", fillOverrideTable=table,
                fillGeometry=[{"path": "M0 0L12 6Z", "overrideID": area} for area in areas],
            )
            for number, areas in enumerate(([1, 2], [2, 1]))
        ))
        self.assertIn("Graphics to export from Figma (2): `I2:0;9:10`, `I2:1;9:10`.", spec)
        # Same layer of the same component, but two pictures.
        spec = self.spec(mark("I2:0;9:10", RED), mark("I2:1;9:10", BLUE))
        self.assertIn("export `I2:0;9:10`", spec)
        self.assertIn("export `I2:1;9:10`", spec)

    def test_a_screen_and_a_box_beside_a_drawing_stay_out_of_it(self) -> None:
        strokes = [
            vector(f"2:{number}", absoluteBoundingBox=box(number * 12, 0, 12, 12))
            for number in range(12)
        ]
        self.assertNotIn("export `1:1`", self.spec(*strokes))
        cutter = shape("2:99", "ELLIPSE", isMask=True, absoluteBoundingBox=box(0, 0, 90, 90))
        self.assertNotIn("export `1:1`", self.spec(cutter, strokes[0]))
        section = {
            "id": "5:1", "name": "Flow", "type": "SECTION", "fills": [],
            "absoluteBoundingBox": box(0, 0, 400, 400), "children": [{
                "id": "5:2", "name": "Home", "type": "FRAME", "fills": [],
                "absoluteBoundingBox": box(0, 0, 300, 300), "children": strokes,
            }],
        }
        self.assertNotIn("export `5:2`", self.spec(section))
        # A page has no box, so nothing on it has a place or a size.
        self.assertNotIn(
            "export `5:2`", self.spec(section, type="CANVAS", absoluteBoundingBox=None)
        )
        # A group asked for by itself is the drawing, with its mask.
        self.assertIn("export `1:1`", self.spec(cutter, strokes[0], type="GROUP"))

        def art(*extra: dict[str, Any]) -> dict[str, Any]:
            return {
                "id": "3:1", "name": "Art", "type": "FRAME", "fills": [],
                "absoluteBoundingBox": box(0, 0, 300, 300), "children": [*strokes, *extra],
            }

        under = shape("4:1", absoluteBoundingBox=box(0, 0, 144, 12))
        self.assertIn("export `3:1`", self.spec(art(under)))
        beside = shape("4:1", absoluteBoundingBox=box(0, 200, 100, 40), cornerRadius=8)
        spec = self.spec(art(beside))
        self.assertNotIn("export `3:1`", spec)
        self.assertIn("100×40 at (0, 200): background #FF0000; radius 8", spec)
        self.assertIn("export `3:1`", self.spec(art(cutter)))
        self.assertNotIn("export `3:1`", self.spec(art(cutter, beside)))

    def test_text_used_as_a_mask_stays_text(self) -> None:
        spec = self.spec(
            {
                "id": "3:1", "name": "Art", "type": "FRAME", "fills": [],
                "absoluteBoundingBox": box(0, 0, 60, 20),
                "children": [label("2:0", "Sale", isMask=True), vector("2:1")],
            }
        )
        self.assertIn('text "Sale"', spec)
        self.assertIn("⚠ not expressed: mask", spec)


class ShorterTest(LineTestCase):
    def test_a_wrapper_that_says_nothing_is_merged(self) -> None:
        node = frame_node(
            "1:2", name="Wrap", absoluteBoundingBox=box(20, 30, 100, 50), children=[shape("1:3")]
        )
        self.assertEqual(
            self.lines(node), ['rectangle "Target" 100×50 at (20, 30): background #FF0000']
        )
        # With something of its own it stays.
        self.assertEqual(len(self.lines({**node, "opacity": 0.5})), 2)

    def test_hidden_layers_are_named_at_their_parent(self) -> None:
        node = frame_node(
            "1:2", name="Head", fills=[RED],
            children=[
                label("1:3", "Now"), label("1:4", "Old", visible=False),
                vector("1:5", name="Icon", visible=False), vector("1:6", name="Icon", visible=False),
            ],
        )
        self.assertIn('  hidden, not drawn: "Old", "Icon" ×2 (3)', self.lines(node))

    def test_repeats(self) -> None:
        def card(number: int, title: str, color: dict[str, Any] = RED) -> dict[str, Any]:
            y = 60.0 * number
            return frame_node(
                f"3:{number}", name="Card", absoluteBoundingBox=box(0, y, 300, 50), fills=[color],
                children=[
                    text_node(f"3:{number}1", title, absoluteBoundingBox=box(10, y + 10, 80, 20))
                ],
            )

        lines = self.lines(
            card(0, "One"), card(1, "One"), card(2, "One"), card(3, "Two"), card(4, "Two", BLUE)
        )
        self.assertEqual(lines[2], "same as above at (0, 60), (0, 120)")
        self.assertEqual(lines[3], 'same as above at (0, 180); texts: "Two"')
        # Another color is another layer.
        self.assertIn("background #0000FF", lines[4])

    def test_every_hidden_layer_and_default_is_there_on_request(self) -> None:
        node = frame_node(
            "1:2", name="Head", itemSpacing=0.0,
            children=[label("1:3", "Old", visible=False), shape("1:4")],
        )
        text = self.spec(node, options={"all_properties": True})
        self.assertIn('- text "Old" 60×20 at (20, 30): hidden, not drawn', text)
        self.assertIn("itemSpacing: 0.0", text)
        self.assertIn('fills: [{"type": "SOLID"', text)

    def test_the_spec_is_written_from_the_bundle_alone(self) -> None:
        bundle = self.bundle(shape())
        screen = json.loads((bundle / "screens" / "1-1.json").read_text(encoding="utf-8"))
        self.assertEqual(screen["elements"][1]["figma"]["fills"], [RED])


if __name__ == "__main__":
    unittest.main()
