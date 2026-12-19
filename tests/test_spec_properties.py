"""Every property filed as visual shows up in spec.md, every other stays out.

One case per entry of the `VISUAL_*` tables: a value that changes the result
must be stated on its node or listed as not compiled, and the default value
must leave the document exactly as it was. The tables and the cases are held
to the same key sets, so a property cannot be reclassified or added without
saying here what the reader gets to see.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from typing import Any

from exact_spec.compiler import (
    COMPILED_KEYS,
    NESTED_KEYS,
    CompileOptions,
    DesignCompiler,
)
from exact_spec.design_export import export_design
from exact_spec.spec_properties import (
    NON_VISUAL_KEYS,
    NON_VISUAL_STYLE_KEYS,
    VISUAL_EFFECT_KEYS,
    VISUAL_KEYS,
    VISUAL_PAINT_KEYS,
    VISUAL_STYLE_KEYS,
)

from figma_fixture import box, frame_node, solid, text_node, write_rest_input


RED = solid(1.0, 0.0, 0.0)
IMAGE = {"type": "IMAGE", "imageRef": "ref"}
ALIAS = {"type": "VARIABLE_ALIAS", "id": "VariableID:9:9"}
PATHS = [{"path": "M0 0", "windingRule": "NONZERO"}]
# A property with no neutral value: present means it applies.
ALWAYS = object()


def shape(kind: str = "RECTANGLE", **overrides: Any) -> dict[str, Any]:
    return {
        "id": "1:2",
        "name": "Target",
        "type": kind,
        "absoluteBoundingBox": box(0, 0, 40, 20),
        "fills": [RED],
        **overrides,
    }


def stroked(**overrides: Any) -> dict[str, Any]:
    return shape(strokes=[solid(0.0, 0.0, 0.0)], strokeWeight=1.0, **overrides)


def frame(**overrides: Any) -> dict[str, Any]:
    return frame_node(
        "1:2",
        name="Target",
        fills=[RED],
        children=[text_node("1:3", "Child")],
        **overrides,
    )


def old_frame() -> dict[str, Any]:
    """A payload from before `fills` replaced the background fields."""

    node = frame()
    del node["fills"]
    return node


def row(**overrides: Any) -> dict[str, Any]:
    return frame(layoutMode="HORIZONTAL", **overrides)


def text(**overrides: Any) -> dict[str, Any]:
    return text_node("1:2", "Hello", name="Target", **overrides)


# key -> (node without it, value that shows, what the spec says, default value)
NODE_CASES: dict[str, tuple[dict[str, Any], Any, str, Any]] = {
    "annotations": (shape(), [{"label": "Sticky"}], 'annotations: [{"label": "Sticky"}]', []),
    "arcData": (
        shape("ELLIPSE"),
        {"startingAngle": 0.0, "endingAngle": 3.1415926, "innerRadius": 0.5},
        'arc: {"endDeg": 180, "innerRadiusRatio": 0.5, "startDeg": 0}',
        {"startingAngle": 0.0, "endingAngle": 6.2831855, "innerRadius": 0.0},
    ),
    "background": (old_frame(), [RED], "background: #FF0000", []),
    "backgroundColor": (
        old_frame(),
        {"r": 1.0, "g": 0.0, "b": 0.0, "a": 1.0},
        "background: #FF0000",
        {"r": 0.0, "g": 0.0, "b": 0.0, "a": 0.0},
    ),
    "blendMode": (shape(), "MULTIPLY", "⚠ Not compiled: blendMode", "PASS_THROUGH"),
    "booleanOperation": (
        shape("BOOLEAN_OPERATION"), "SUBTRACT", "booleanOperation: SUBTRACT", ALWAYS,
    ),
    "characterStyleOverrides": (
        text(styleOverrideTable={"1": {"fontWeight": 700}}),
        [1, 1],
        '0-2 "He" — fontWeight: 700',
        [0, 0],
    ),
    "clipsContent": (frame(), True, "overflow: hidden", False),
    "complexStrokeProperties": (
        stroked(), {"strokeType": "DYNAMIC"},
        "⚠ Not compiled: complexStrokeProperties", {"strokeType": "BASIC"},
    ),
    "constraints": (
        shape(), {"vertical": "BOTTOM", "horizontal": "LEFT"},
        'constraints: {"vertical": "BOTTOM"}', {"vertical": "TOP", "horizontal": "LEFT"},
    ),
    "cornerSmoothing": (shape(), 0.6, "cornerSmoothing: 0.6", 0.0),
    "count": (shape("STAR"), 5, "count: 5", ALWAYS),
    "counterAxisAlignContent": (
        row(layoutWrap="WRAP"), "SPACE_BETWEEN", "alignContent: space-between", "AUTO",
    ),
    "counterAxisAlignItems": (row(), "CENTER", "alignItems: center", "MIN"),
    "counterAxisSizingMode": (row(), "FIXED", "counterAxisSizingMode: FIXED", "AUTO"),
    "counterAxisSpacing": (row(layoutWrap="WRAP"), 8.0, "rowGap: 8", 0.0),
    "fillGeometry": (shape("VECTOR"), PATHS, "⚠ Not compiled: fillGeometry", []),
    "fillOverrideTable": (
        shape("VECTOR"), {"1": {"fills": [RED]}},
        "⚠ Not compiled: fillOverrideTable", {"1": None},
    ),
    "hyperlink": (text(), {"type": "URL", "url": "https://example.com"}, "hyperlink:", {}),
    "isFixed": (shape(), True, "isFixed: true", False),
    "isMask": (shape(), True, "⚠ Not compiled: isMask", False),
    "isMaskOutline": (shape(isMask=True), True, "a mask (VECTOR)", False),
    "itemReverseZIndex": (row(), True, "itemReverseZIndex: true", False),
    "layoutAlign": (shape(), "STRETCH", "layoutAlign: STRETCH", "INHERIT"),
    "layoutGrow": (shape(), 1.0, "flexGrow: 1", 0.0),
    "layoutPositioning": (shape(), "ABSOLUTE", "layoutPositioning: ABSOLUTE", "AUTO"),
    "layoutSizingHorizontal": (shape(), "FILL", "layoutSizingHorizontal: FILL", "FIXED"),
    "layoutSizingVertical": (shape(), "HUG", "layoutSizingVertical: HUG", "FIXED"),
    "layoutWrap": (row(), "WRAP", "flexWrap: wrap", "NO_WRAP"),
    "lineIndentations": (text(), [1], "lineIndentations: [1]", [0]),
    "lineTypes": (text(), ["UNORDERED"], 'lineTypes: ["UNORDERED"]', ["NONE"]),
    "listSpacing": (text(), 4.0, "listSpacing: 4", 0.0),
    "maskType": (shape(isMask=True), "LUMINANCE", "a mask (LUMINANCE)", "ALPHA"),
    "maxHeight": (shape(), 90.0, "maxHeight: 90", None),
    "maxLines": (text(), 2, "maxLines: 2", None),
    "maxWidth": (shape(), 90.0, "maxWidth: 90", None),
    "minHeight": (shape(), 10.0, "minHeight: 10", 0.0),
    "minWidth": (shape(), 10.0, "minWidth: 10", 0.0),
    "overflowDirection": (
        frame(), "VERTICAL_SCROLLING", "overflowDirection: VERTICAL_SCROLLING", "NONE",
    ),
    "paragraphIndent": (text(), 4.0, "paragraphIndent: 4", 0.0),
    "paragraphSpacing": (text(), 4.0, "paragraphSpacing: 4", 0.0),
    "preserveRatio": (shape(), True, "preserveRatio: true", False),
    "primaryAxisAlignItems": (
        row(), "SPACE_BETWEEN", "justifyContent: space-between", "MIN",
    ),
    "primaryAxisSizingMode": (row(), "FIXED", "primaryAxisSizingMode: FIXED", "AUTO"),
    "relativeTransform": (
        shape(), [[0.0, -1.0, 50.0], [1.0, 0.0, 0.0]],
        "transform: rotate(90deg)", [[1.0, 0.0, 5.0], [0.0, 1.0, 6.0]],
    ),
    "rotation": (shape(), 1.5, "rotation: 1.5", 0.0),
    "scrollBehavior": (shape(), "FIXED", "scrollBehavior: FIXED", "SCROLLS"),
    "sectionContentsHidden": (
        shape("SECTION"), True, "⚠ Not compiled: sectionContentsHidden", False,
    ),
    "size": (
        shape(), {"x": 100.0, "y": 50.0},
        "sizeBeforeTransform: 100×50", {"x": 40.0, "y": 20.0},
    ),
    "starInnerScale": (shape("STAR"), 0.4, "starInnerScale: 0.4", ALWAYS),
    "strokeAlign": (stroked(), "OUTSIDE", "strokeAlign: OUTSIDE", "INSIDE"),
    "strokeCap": (stroked(), "ROUND", "strokeCap: ROUND", "NONE"),
    "strokeDashes": (stroked(), [4.0, 2.0], "strokeDashes: [4, 2]", []),
    "strokeGeometry": (shape("VECTOR"), PATHS, "⚠ Not compiled: strokeGeometry", []),
    "strokeJoin": (stroked(), "ROUND", "strokeJoin: ROUND", "MITER"),
    "strokeMiterAngle": (stroked(), 45.0, "strokeMiterAngle: 45", 28.96),
    "strokesIncludedInLayout": (stroked(), True, "strokesIncludedInLayout: true", False),
    "styleOverrideTable": (
        text(characterStyleOverrides=[1]),
        {"1": {"fontWeight": 700}},
        '0-1 "H" — fontWeight: 700',
        {},
    ),
    "targetAspectRatio": (shape(), {"x": 16.0, "y": 9.0}, "aspectRatio: 16 / 9", {}),
    "textTruncation": (text(), "ENDING", "textTruncation: ENDING", "DISABLED"),
    "vectorNetwork": (
        shape("VECTOR"), {"vertices": [{"x": 0}]}, "⚠ Not compiled: vectorNetwork", {},
    ),
    "vectorPaths": (shape("VECTOR"), PATHS, "⚠ Not compiled: vectorPaths", []),
}

# The same, for keys inside a text node's `style`.
STYLE_CASES: dict[str, tuple[Any, str, Any]] = {
    "fontStyle": ("Condensed Medium", "fontStyleName: Condensed Medium", "Medium"),
    "fontVariant": ("SMALL_CAPS", "fontVariant: SMALL_CAPS", "NORMAL"),
    "fontVariations": ({"wdth": 75}, 'fontVariations: {"wdth": 75}', {}),
    "hangingList": (True, "hangingList: true", False),
    "hangingPunctuation": (True, "hangingPunctuation: true", False),
    "hyperlink": ({"type": "NODE", "nodeID": "1:9"}, "hyperlink:", {}),
    "italic": (True, "fontStyle: italic", False),
    "leadingTrim": ("CAP_HEIGHT", "leadingTrim: CAP_HEIGHT", "NONE"),
    "listSpacing": (4.0, "listSpacing: 4", 0.0),
    "maxLines": (2, "maxLines: 2", None),
    "opentypeFlags": ({"TNUM": 1}, 'opentypeFlags: {"TNUM": 1}', {}),
    "paragraphIndent": (4.0, "paragraphIndent: 4", 0.0),
    "paragraphSpacing": (4.0, "paragraphSpacing: 4", 0.0),
    "textAlignVertical": ("CENTER", "textAlignVertical: center", "TOP"),
    "textAutoResize": ("HEIGHT", "textAutoResize: HEIGHT", "NONE"),
    "textTruncation": ("ENDING", "textTruncation: ENDING", "DISABLED"),
}

PAINT_CASES: dict[str, tuple[dict[str, Any], Any, str, Any]] = {
    "blendMode": (RED, "MULTIPLY", "fills[0].blendMode: MULTIPLY", "NORMAL"),
    "boundVariables": (
        RED, {"color": ALIAS}, "fills[0]: ⚠ unresolved variable: VariableID:9:9", {},
    ),
    "filters": (IMAGE, {"exposure": 0.3}, 'fills[0].filters: {"exposure": 0.3}', {"exposure": 0.0}),
    "gifRef": (IMAGE, "gif", "fills[0].gifRef: gif", ""),
    "imageRef": ({"type": "IMAGE"}, "ref", "IMAGE fill (imageRef ref) was not fetched", ALWAYS),
    "imageTransform": (
        IMAGE, [[0.5, 0.0, 0.1], [0.0, 0.5, 0.2]], "fills[0].imageTransform: [[0.5, 0, 0.1]",
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
    ),
    "rotation": (IMAGE, 90.0, "fills[0].rotation: 90", 0.0),
    "scaleMode": (IMAGE, "FIT", "fills[0].scaleMode: FIT", "FILL"),
    "scalingFactor": (IMAGE, 0.5, "fills[0].scalingFactor: 0.5", 1.0),
    "videoRef": (IMAGE, "video", "fills[0].videoRef: video", ""),
}

EFFECT_CASES: dict[str, tuple[Any, str, Any]] = {
    "blendMode": ("MULTIPLY", "effects[0].blendMode: MULTIPLY", "NORMAL"),
    "boundVariables": (
        {"radius": ALIAS}, "effects[0].radius: ⚠ unresolved variable: VariableID:9:9", {},
    ),
    "showShadowBehindNode": (True, "effects[0].showShadowBehindNode: true", False),
}


class SpecPropertiesTest(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def _spec(self, node: dict[str, Any], **kwargs: Any) -> str:
        """spec.md for one node, without the lines that count property kinds."""

        document = frame_node("1:1", name="Screen", fills=[RED], children=[node])
        rest_input = write_rest_input(self.root, {"1:1": document})
        bundle = self.root / "bundle"
        DesignCompiler(
            CompileOptions(
                feature_id="props", input_dir=None, output_dir=bundle,
                rest_input=rest_input,
            )
        ).compile()
        output = self.root / "spec.md"
        export_design(bundle, output, **kwargs)
        return "\n".join(
            line
            for line in output.read_text(encoding="utf-8").splitlines()
            if not line.startswith(("- Compiled:", "- Preserved opaque:"))
        )

    def _check(
        self, before: dict[str, Any], shown: dict[str, Any], expected: str,
        default: dict[str, Any] | None,
    ) -> None:
        baseline = self._spec(before)
        self.assertNotIn(expected, baseline)
        self.assertIn(expected, self._spec(shown))
        if default is not None:
            self.assertEqual(self._spec(default), baseline)

    # ---- the tables and the cases cover the same keys ---------------------

    def test_every_visual_key_has_a_case(self) -> None:
        self.assertEqual(set(NODE_CASES), VISUAL_KEYS)
        self.assertEqual(set(STYLE_CASES), VISUAL_STYLE_KEYS)
        self.assertEqual(set(PAINT_CASES), VISUAL_PAINT_KEYS)
        self.assertEqual(set(EFFECT_CASES), VISUAL_EFFECT_KEYS)

    def test_no_key_is_in_two_classes(self) -> None:
        self.assertEqual(NON_VISUAL_KEYS & VISUAL_KEYS, frozenset())
        self.assertEqual(COMPILED_KEYS & (NON_VISUAL_KEYS | VISUAL_KEYS), frozenset())
        self.assertEqual(NON_VISUAL_STYLE_KEYS & VISUAL_STYLE_KEYS, frozenset())
        self.assertEqual(
            NESTED_KEYS["style"][1], NON_VISUAL_STYLE_KEYS | VISUAL_STYLE_KEYS
        )
        self.assertEqual(NESTED_KEYS["fills"][1], VISUAL_PAINT_KEYS)
        self.assertEqual(NESTED_KEYS["effects"][1], VISUAL_EFFECT_KEYS)

    # ---- each case --------------------------------------------------------

    def test_visual_node_properties(self) -> None:
        for key, (node, value, expected, default) in sorted(NODE_CASES.items()):
            with self.subTest(key):
                self._check(
                    node, {**node, key: value}, expected,
                    None if default is ALWAYS else {**node, key: default},
                )

    def test_visual_style_properties(self) -> None:
        def styled(**extra: Any) -> dict[str, Any]:
            node = text()
            node["style"] = {**node["style"], **extra}
            return node

        for key, (value, expected, default) in sorted(STYLE_CASES.items()):
            with self.subTest(key):
                self._check(
                    styled(), styled(**{key: value}), expected, styled(**{key: default})
                )

    def test_visual_paint_properties(self) -> None:
        for key, (paint, value, expected, default) in sorted(PAINT_CASES.items()):
            with self.subTest(key):
                self._check(
                    shape(fills=[paint]),
                    shape(fills=[{**paint, key: value}]),
                    expected,
                    None if default is ALWAYS else shape(fills=[{**paint, key: default}]),
                )

    def test_visual_effect_properties(self) -> None:
        shadow = {
            "type": "DROP_SHADOW", "visible": True, "radius": 4.0,
            "offset": {"x": 0.0, "y": 2.0}, "spread": 0.0,
            "color": {"r": 0.0, "g": 0.0, "b": 0.0, "a": 0.5},
        }
        for key, (value, expected, default) in sorted(EFFECT_CASES.items()):
            with self.subTest(key):
                self._check(
                    shape(effects=[shadow]),
                    shape(effects=[{**shadow, key: value}]),
                    expected,
                    shape(effects=[{**shadow, key: default}]),
                )

    def test_metadata_stays_silent(self) -> None:
        baseline = self._spec(shape())
        for key in sorted(NON_VISUAL_KEYS):
            with self.subTest(key):
                value = 1.0 if key == "uniformScaleFactor" else "metadata-marker"
                self.assertEqual(self._spec(shape(**{key: value})), baseline)

    # ---- values that need more than one key -------------------------------

    def test_stroke_settings_without_a_visible_stroke_stay_silent(self) -> None:
        baseline = self._spec(shape())
        self.assertEqual(
            self._spec(shape(strokes=[], strokeAlign="OUTSIDE", strokeDashes=[4.0])),
            baseline,
        )

    def test_clipping_an_empty_frame_stays_silent(self) -> None:
        node = frame_node("1:2", name="Target", clipsContent=True)
        self.assertNotIn("overflow", self._spec(node))

    def test_a_mirrored_node_keeps_the_whole_matrix(self) -> None:
        spec = self._spec(shape(relativeTransform=[[-1.0, 0.0, 40.0], [0.0, 1.0, 0.0]]))
        self.assertIn("transform: matrix(-1, 0, 0, 1, 0, 0)", spec)

    def test_stacked_fills_are_listed_in_paint_order(self) -> None:
        spec = self._spec(shape(fills=[RED, solid(0.0, 0.0, 1.0, opacity=0.5)]))
        self.assertIn('fillsBottomToTop: ["SOLID #FF0000", "SOLID #0000FF80"]', spec)

    def test_a_vector_states_its_fill_next_to_the_missing_outline(self) -> None:
        spec = self._spec(shape("VECTOR", fillGeometry=PATHS))
        self.assertIn('fillsBottomToTop: ["SOLID #FF0000"]', spec)
        self.assertIn("VECTOR outline is only in the evidence: fillGeometry (1 path)", spec)

    def test_grid_auto_layout_is_listed_as_not_compiled(self) -> None:
        spec = self._spec(frame(layoutMode="GRID", paddingTop=8.0))
        self.assertIn("⚠ Not compiled: layoutMode — GRID auto layout", spec)
        self.assertIn("paddingTop: 8", spec)

    # ---- mixed text styles ------------------------------------------------

    def test_text_ranges_state_exact_values_and_only_what_they_override(self) -> None:
        spec = self._spec(
            text(
                characterStyleOverrides=[0, 1, 1, 2],
                styleOverrideTable={
                    "1": {
                        "fontWeight": 700, "fontSize": 20.0, "lineHeightPx": 30.0,
                        "italic": True, "textDecoration": "UNDERLINE", "fills": [RED],
                    },
                    "2": {"fills": [{"type": "IMAGE", "imageRef": "texture"}]},
                },
            )
        )
        self.assertIn(
            '1-3 "el" — color: #FF0000; fontSize: 20; fontStyle: italic; '
            "fontWeight: 700; lineHeight: 1.5; textDecorationLine: underline",
            spec,
        )
        self.assertIn('3-4 "l" — see the warnings on this node', spec)
        self.assertIn(
            "⚠ Not compiled: styleOverrideTable.fills — characters 3-4: IMAGE "
            "fill (imageRef texture) was not fetched",
            spec,
        )

    def test_a_range_gradient_and_an_unknown_override_are_not_compiled(self) -> None:
        spec = self._spec(
            text(
                characterStyleOverrides=[1],
                styleOverrideTable={
                    "1": {"fills": [{"type": "GRADIENT_LINEAR"}], "glowRadius": 3}
                },
            )
        )
        self.assertIn("characters 0-1: paint type is not compiled: GRADIENT_LINEAR", spec)
        self.assertIn("styleOverrideTable.glowRadius", spec)

    def test_ranges_past_an_emoji_say_which_unit_they_count(self) -> None:
        node = text(
            characterStyleOverrides=[0, 0, 1],
            styleOverrideTable={"1": {"fontWeight": 700}},
        )
        node["characters"] = "\U0001f600a"
        spec = self._spec(node)
        self.assertIn('2-3 "a" — fontWeight: 700', spec)
        self.assertIn("positions count UTF-16 units", spec)


if __name__ == "__main__":
    unittest.main()
