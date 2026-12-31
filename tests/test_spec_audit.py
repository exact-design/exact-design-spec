"""The spec holds every visible value of its source, and can be unfolded again."""

from __future__ import annotations

import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any

from exact_design_spec.bundle import copy_entries, unreadable_text_ids
from exact_design_spec.compiler import CompileOptions, DesignCompiler
from exact_design_spec.design_export import export_design
from exact_design_spec.spec_lines import Options, ScreenWriter, render
from exact_design_spec.util import read_json

from figma_fixture import box, frame_node, showcase_screen, text_node, write_rest_input
from spec_audit import audit, expand


CORPUS = os.environ.get("EXACT_DESIGN_SPEC_CORPUS")
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


class SpecTestCase(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def compile(self, document: dict[str, Any]) -> Path:
        bundle = self.root / "bundle"
        DesignCompiler(
            CompileOptions(
                feature_id="audit",
                input_dir=None,
                output_dir=bundle,
                rest_input=write_rest_input(self.root, {document["id"]: document}),
            )
        ).compile()
        return bundle

    def exports(self, bundle: Path) -> tuple[dict[str, Any], str]:
        export_design(bundle, self.root / "spec.json", format="json")
        export_design(bundle, self.root / "spec.md")
        return (
            read_json(self.root / "spec.json"),
            (self.root / "spec.md").read_text(encoding="utf-8"),
        )

    def assert_unfolds(self, bundle: Path) -> None:
        """The printed short form, unfolded, is the long form of the same lines."""

        for path in sorted((bundle / "screens").glob("*.json")):
            screen = read_json(path)
            for node_ids in (False, True):
                lines = ScreenWriter(
                    screen, copy_entries(screen), unreadable_text_ids(screen),
                    {}, {}, Options(node_ids=node_ids),
                ).lines
                short = expand(render(lines, shorten=True))
                long = render(lines, shorten=False)
                self.assertEqual(
                    [NUMBER.sub("#", line) for line in short],
                    [NUMBER.sub("#", line) for line in long],
                )
                for one, other in zip(short, long):
                    for a, b in zip(NUMBER.findall(one), NUMBER.findall(other)):
                        # A moved position is the sum of two rounded ones.
                        self.assertAlmostEqual(float(a), float(b), delta=0.021, msg=other)


class ShowcaseTest(SpecTestCase):
    def test_nothing_visible_is_missing(self) -> None:
        document = showcase_screen()
        spec_json, text = self.exports(self.compile(document))
        self.assertEqual(audit(document, spec_json, text), [])

    def test_the_short_form_unfolds_to_the_long_form(self) -> None:
        bundle = self.compile(showcase_screen())
        _, text = self.exports(bundle)
        self.assertIn("same as above", text)
        self.assertIn("; texts: ", text)
        self.assert_unfolds(bundle)

    def test_the_audit_notices_each_kind_of_loss(self) -> None:
        document = showcase_screen()
        spec_json, text = self.exports(self.compile(document))
        for lost in (
            '"Create account"', "#FF8383", "Rubik", "600 36/44", "radius 8", "border 1 solid",
            "shadow 0 4 12 rgba(0, 0, 0, 0.25)", "gap 24", "padding 12 16", "353×48",
            "#7797F0", "filter blur(4px) (Figma blur 8)",
        ):
            with self.subTest(lost):
                self.assertIn(lost, text)
                broken = json.loads(json.dumps(spec_json))
                for element in broken["screens"][0]["elements"]:
                    if "specLine" in element:
                        element["specLine"] = element["specLine"].replace(lost, "")
                    element["specNotes"] = [
                        note.replace(lost, "") for note in element.get("specNotes", [])
                    ]
                self.assertNotEqual(audit(document, broken, text), [])

    def test_the_audit_notices_a_loss_in_the_document_alone(self) -> None:
        document = showcase_screen()
        spec_json, text = self.exports(self.compile(document))
        for lost in ('"Create account"', "#FF8383", "353×48"):
            with self.subTest(lost):
                self.assertNotEqual(audit(document, spec_json, text.replace(lost, "")), [])

    def test_the_audit_notices_a_wrong_line_height(self) -> None:
        document = frame_node(
            "1:1", name="Screen",
            children=[
                text_node(
                    "1:2", 'Up to 12/31, or "1/2"\nlater', absoluteBoundingBox=box(0, 0, 90, 44),
                )
            ],
        )
        document["children"][0]["style"]["textAutoResize"] = "WIDTH_AND_HEIGHT"
        spec_json, text = self.exports(self.compile(document))
        self.assertIn("14/22 (Figma 22.4)", text)
        self.assertEqual(audit(document, spec_json, text), [])
        element = spec_json["screens"][0]["elements"][1]
        right = element["specLine"]
        for wrong in ("14/22.4", "14/11 (Figma 22.4)", "14/44 (Figma 22.4)", "14/23 (Figma 22.4)"):
            with self.subTest(wrong):
                element["specLine"] = right.replace("14/22 (Figma 22.4)", wrong)
                changed = text.replace("14/22 (Figma 22.4)", wrong)
                self.assertNotEqual(audit(document, spec_json, changed), [])
                element["specLine"] = right
                self.assertNotEqual(audit(document, spec_json, changed), [])

    def test_the_export_does_not_change_its_source(self) -> None:
        document = showcase_screen()
        before = copy.deepcopy(document)
        self.exports(self.compile(document))
        self.assertEqual(document, before)


@unittest.skipUnless(CORPUS, "set EXACT_DESIGN_SPEC_CORPUS to a folder of *.nodes.json")
class CorpusTest(SpecTestCase):
    def test_recorded_frames(self) -> None:
        files = sorted(Path(str(CORPUS)).glob("*.nodes.json"))
        self.assertTrue(files, "the corpus folder has no *.nodes.json")
        for path in files:
            with self.subTest(path.name):
                for node in read_json(path)["nodes"].values():
                    bundle = self.compile(node["document"])
                    spec_json, text = self.exports(bundle)
                    self.assertEqual(audit(node["document"], spec_json, text), [])
                    self.assert_unfolds(bundle)


if __name__ == "__main__":
    unittest.main()
