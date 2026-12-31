"""Handing the design to someone who is going to build it.

The bundle is shaped for gates: a manifest, one JSON file per screen, elements
addressed by Figma node id and flattened into a list. Nobody can read that and
build from it, which left the harness with no answer for the most ordinary
thing anyone wants from a Figma file -- a spec to give an implementer.

`export-design` writes that spec, and these tests hold it to being a spec
rather than a dump: the tree is nested the way the design is, each string is the
label of the layer that shows it, a layer hidden in Figma is named as not drawn
instead of quietly disappearing, and everything the document leaves out for
readability is named in the document itself.

The bundle here has only compiled styles, like one from an older version or an
MCP capture; `test_spec_lines` covers the Figma properties newer ones carry.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from exact_design_spec.design_export import export_design
from exact_design_spec.util import write_json


FEATURE_ID = "design-export"
SCREEN_ID = "1:1"
ROOT_ID = "1:2"
CHROME_ID = "1:3"
CHROME_TEXT_ID = "1:4"
LABEL_ID = "1:5"
HIDDEN_ID = "1:6"


def element(
    node_id: str,
    name: str,
    *,
    parent: str | None = None,
    kind: str = "FRAME",
    hidden: bool = False,
    rect: dict[str, Any] | None = None,
    style: dict[str, Any] | None = None,
    tokens: dict[str, str] | None = None,
) -> dict[str, Any]:
    compiled: dict[str, Any] = {
        "nodeId": node_id,
        "type": kind.lower(),
        "figmaType": kind,
        "name": name,
        "parentNodeId": parent,
        "hidden": hidden,
        "effectiveHidden": hidden,
        "rect": rect or {"x": 0, "y": 0, "width": 10, "height": 10},
        "style": dict(style or {}),
    }
    if tokens:
        compiled["resolvedTokens"] = dict(tokens)
    return compiled


class DesignExportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.bundle = self.root / "bundle"
        self._write_bundle()

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _write_bundle(self) -> None:
        screen = {
            "schemaVersion": "1.0",
            "nodeId": SCREEN_ID,
            "name": "Profile",
            "evidenceSource": "figma-rest",
            "viewport": {"width": 375, "height": 812},
            "texts": [
                {
                    "nodeId": LABEL_ID,
                    "value": "이름",
                    "property": "textContent",
                    "exact": True,
                },
                {
                    "nodeId": CHROME_TEXT_ID,
                    "value": "9:41",
                    "property": "textContent",
                    "exact": True,
                },
            ],
            "elements": [
                element(ROOT_ID, "Container", rect={
                    "x": 0, "y": 0, "width": 375, "height": 812,
                }, style={"backgroundColor": "#FFFFFF"}),
                element(CHROME_ID, "Status Bar", parent=ROOT_ID),
                element(
                    CHROME_TEXT_ID, "Value", parent=CHROME_ID, kind="TEXT",
                    rect={"x": 4, "y": 2, "width": 6, "height": 8},
                    style={"color": "#111111", "fontSize": 14},
                ),
                element(
                    LABEL_ID,
                    "Label",
                    parent=ROOT_ID,
                    kind="TEXT",
                    rect={"x": 16, "y": 60, "width": 100, "height": 20},
                    style={
                        "color": "#111111",
                        "fontSize": 14,
                        "paddingTop": 0,
                        "boxShadow": [],
                    },
                    tokens={"color": "color/text-primary"},
                ),
                element(HIDDEN_ID, "Legacy banner", parent=ROOT_ID, hidden=True),
            ],
            "assets": [],
            "variables": {},
            "status": {"contextFetched": True, "specCompiled": True},
        }
        write_json(self.bundle / "screens" / "1-1.json", screen)
        write_json(
            self.bundle / "manifest.json",
            {
                "schemaVersion": "1.0",
                "featureId": FEATURE_ID,
                "screens": [
                    {
                        "nodeId": SCREEN_ID,
                        "name": "Profile",
                        "compiledPath": "screens/1-1.json",
                    }
                ],
                "contracts": {"flowContract": None, "componentMap": None},
            },
        )

    def _markdown(self, **kwargs: Any) -> str:
        path = self.root / "spec.md"
        export_design(self.bundle, path, **kwargs)
        return path.read_text(encoding="utf-8")

    def _json(self, **kwargs: Any) -> dict[str, Any]:
        path = self.root / "spec.json"
        export_design(self.bundle, path, format="json", **kwargs)
        return json.loads(path.read_text(encoding="utf-8"))

    def _line(self, document: str, part: str) -> str:
        return next(line for line in document.splitlines() if part in line)

    def test_the_text_is_the_label_of_its_line(self) -> None:
        line = self._line(self._markdown(), "이름")
        self.assertEqual(
            line.strip(),
            '- text "이름" 100×20 at (16, 60): 14; #111111 (color/text-primary); sizing not recorded',
        )

    def test_the_tree_is_nested_the_way_the_design_is(self) -> None:
        document = self._markdown()
        indent = [
            len(line) - len(line.lstrip())
            for line in (
                self._line(document, part)
                for part in ('- frame "Container"', '- frame "Status Bar"', '- text "9:41"')
            )
        ]
        self.assertEqual(indent, [0, 2, 4])

    def test_a_hidden_layer_is_stated_rather_than_dropped(self) -> None:
        """Dropping it would turn a requirement into an absence."""

        self.assertIn('  - hidden, not drawn: "Legacy banner"', self._markdown())

    def test_a_single_screen_is_the_title(self) -> None:
        lines = self._markdown().splitlines()
        self.assertEqual(lines[0], "# Profile — 375 × 812")
        self.assertIn(f"node `{SCREEN_ID}`", lines[2])

    def test_noise_is_omitted_and_the_omission_is_stated(self) -> None:
        document = self._markdown()
        self.assertNotIn("padding 0", document)
        self.assertNotIn("shadow", document)
        self.assertIn("Not printed, because it is the default", document)

    def test_all_properties_keeps_everything(self) -> None:
        document = self._markdown(all_properties=True)
        self.assertIn("    - paddingTop: 0\n", document)
        self.assertIn("    - boxShadow: []\n", document)
        self.assertIn('- frame "Legacy banner" 10×10 at (0, 0): hidden, not drawn', document)

    def test_node_ids_are_on_every_line_on_request(self) -> None:
        ids = (ROOT_ID, CHROME_ID, CHROME_TEXT_ID, LABEL_ID)
        plain, full = self._markdown(), self._markdown(node_ids=True)
        for node_id in ids:
            self.assertNotIn(f"`{node_id}`", plain)
            self.assertIn(f"`{node_id}`", full)

    def test_excluding_a_subtree_removes_it_and_says_so(self) -> None:
        document = self._markdown(exclude_names=["Status Bar"], node_ids=True)
        self.assertNotIn(f"`{CHROME_ID}`", document)
        self.assertNotIn(f"`{CHROME_TEXT_ID}`", document)
        self.assertNotIn('"9:41"', document)
        self.assertIn("Excluded from this spec: `Status Bar`", document)
        # The rest of the screen is untouched.
        self.assertIn(f"`{LABEL_ID}`", document)

    def test_the_json_export_omits_nothing(self) -> None:
        """The readable document trades completeness for legibility; this does not."""

        document = self._json()
        label = next(
            item
            for item in document["screens"][0]["elements"]
            if item["nodeId"] == LABEL_ID
        )
        self.assertEqual(label["style"]["paddingTop"], 0)
        self.assertEqual(label["style"]["boxShadow"], [])
        self.assertEqual(
            label["copy"], [{"property": "textContent", "value": "이름"}]
        )
        self.assertEqual(label["designTokens"], {"color": "color/text-primary"})
        hidden = next(
            item
            for item in document["screens"][0]["elements"]
            if item["nodeId"] == HIDDEN_ID
        )
        self.assertTrue(hidden["mustNotRender"])

    def test_selecting_screens(self) -> None:
        result = export_design(
            self.bundle, self.root / "one.md", screen_ids=[SCREEN_ID]
        )
        self.assertEqual(result["screens"], 1)

    def test_an_unknown_screen_id_is_an_error_not_an_empty_file(self) -> None:
        """A silent empty spec is how someone implements nothing and ships it."""

        with self.assertRaises(ValueError) as raised:
            export_design(
                self.bundle, self.root / "none.md", screen_ids=["9:9"]
            )
        self.assertIn("9:9", str(raised.exception))

    def test_an_unsupported_format_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            export_design(self.bundle, self.root / "spec.txt", format="txt")


if __name__ == "__main__":
    unittest.main()
