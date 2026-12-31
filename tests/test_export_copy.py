from __future__ import annotations

import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from exact_design_spec.cli import main
from exact_design_spec.compiler import CompileOptions, DesignCompiler
from exact_design_spec.copy_export import export_copy
from exact_design_spec.design_export import export_design
from exact_design_spec.util import read_json, write_json

from figma_fixture import frame_node, text_node, write_rest_input


def _screen(
    node_id: str,
    name: str,
    texts: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "schemaVersion": "1.0",
        "nodeId": node_id,
        "name": name,
        "evidenceSource": "figma-rest",
        "viewport": {"width": 10, "height": 10},
        "referenceScreenshot": None,
        "referenceCode": None,
        "texts": texts,
        "elements": [],
        "assets": [],
        "variables": {},
    }


def _text(node_id: str, value: str, property: str = "textContent") -> dict[str, Any]:
    return {
        "nodeId": node_id,
        "value": value,
        "property": property,
        "exact": True,
        "source": "figma",
    }


class ExportCopyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.bundle = self.root / "bundle"

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _write_manifest(self, screens: list[dict[str, str]]) -> None:
        write_json(
            self.bundle / "manifest.json",
            {
                "schemaVersion": "1.0",
                "featureId": "copy-export",
                "screens": screens,
                "contracts": {"flowContract": None, "componentMap": None},
            },
        )

    def _write_two_locale_screens(self) -> None:
        write_json(
            self.bundle / "screens" / "ko-1.json",
            _screen(
                "1:1",
                "Notification / KO",
                [
                    _text("1:2", "프로필을 수정했어요."),
                    _text("1:3", "확인", "aria-label"),
                ],
            ),
        )
        write_json(
            self.bundle / "screens" / "en-1.json",
            _screen(
                "2:1",
                "Notification / EN",
                [_text("2:2", "Profile updated.")],
            ),
        )
        self._write_manifest(
            [
                {
                    "nodeId": "1:1",
                    "name": "Notification / KO",
                    "compiledPath": "screens/ko-1.json",
                },
                {
                    "nodeId": "2:1",
                    "name": "Notification / EN",
                    "compiledPath": "screens/en-1.json",
                },
            ]
        )

    def test_json_export_has_all_entries_with_exact_unicode_and_sorted_order(
        self,
    ) -> None:
        self._write_two_locale_screens()
        output = self.root / "copy.json"
        result = export_copy(self.bundle, output, format="json")

        self.assertEqual(result["screens"], 2)
        self.assertEqual(result["entries"], 3)
        self.assertEqual(result["output"], str(output.resolve()))

        entries = read_json(output)
        self.assertEqual(len(entries), 3)
        # Sorted by (screenName, screenNodeId, nodeId, property): "Notification
        # / EN" sorts before "Notification / KO".
        self.assertEqual(
            entries,
            [
                {
                    "screenNodeId": "2:1",
                    "screenName": "Notification / EN",
                    "nodeId": "2:2",
                    "property": "textContent",
                    "value": "Profile updated.",
                    "visible": True,
                },
                {
                    "screenNodeId": "1:1",
                    "screenName": "Notification / KO",
                    "nodeId": "1:2",
                    "property": "textContent",
                    "value": "프로필을 수정했어요.",
                    "visible": True,
                },
                {
                    "screenNodeId": "1:1",
                    "screenName": "Notification / KO",
                    "nodeId": "1:3",
                    "property": "aria-label",
                    "value": "확인",
                    "visible": True,
                },
            ],
        )
        # Round-trip fidelity: the raw bytes must contain the literal Korean
        # text, not an escaped \uXXXX sequence.
        raw = output.read_text(encoding="utf-8")
        self.assertIn("프로필을 수정했어요.", raw)

    def test_csv_export_round_trips_commas_and_quotes(self) -> None:
        write_json(
            self.bundle / "screens" / "1-1.json",
            _screen(
                "1:1",
                "Screen",
                [_text("1:2", 'Terms, "conditions" apply')],
            ),
        )
        self._write_manifest(
            [{"nodeId": "1:1", "name": "Screen", "compiledPath": "screens/1-1.json"}]
        )
        output = self.root / "copy.csv"
        result = export_copy(self.bundle, output, format="csv")
        self.assertEqual(result["entries"], 1)

        with output.open("r", encoding="utf-8", newline="") as file:
            rows = list(csv.reader(file))
        self.assertEqual(
            rows[0],
            ["screenNodeId", "screenName", "nodeId", "property", "value", "visible"],
        )
        self.assertEqual(
            rows[1],
            [
                "1:1", "Screen", "1:2", "textContent",
                'Terms, "conditions" apply', "true",
            ],
        )

    def test_missing_bundle_directory_is_a_cli_error(self) -> None:
        missing = self.root / "does-not-exist"
        output = self.root / "copy.json"
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            exit_code = main(
                [
                    "export-copy",
                    "--bundle",
                    str(missing),
                    "--output",
                    str(output),
                ]
            )
        self.assertEqual(exit_code, 1)
        self.assertIn("error:", errors.getvalue())
        self.assertFalse(output.exists())

    def test_screen_with_empty_texts_contributes_nothing(self) -> None:
        write_json(
            self.bundle / "screens" / "1-1.json", _screen("1:1", "Empty", [])
        )
        self._write_manifest(
            [{"nodeId": "1:1", "name": "Empty", "compiledPath": "screens/1-1.json"}]
        )
        output = self.root / "copy.json"
        result = export_copy(self.bundle, output, format="json")
        self.assertEqual(result["screens"], 1)
        self.assertEqual(result["entries"], 0)
        self.assertEqual(read_json(output), [])

    def test_property_variants_are_all_exported(self) -> None:
        write_json(
            self.bundle / "screens" / "1-1.json",
            _screen(
                "1:1",
                "Form",
                [
                    _text("1:2", "Submit", "textContent"),
                    _text("1:3", "Email address", "placeholder"),
                    _text("1:4", "Close dialog", "aria-label"),
                ],
            ),
        )
        self._write_manifest(
            [{"nodeId": "1:1", "name": "Form", "compiledPath": "screens/1-1.json"}]
        )
        output = self.root / "copy.json"
        result = export_copy(self.bundle, output, format="json")
        self.assertEqual(result["entries"], 3)
        properties = {entry["property"] for entry in read_json(output)}
        self.assertEqual(properties, {"textContent", "placeholder", "aria-label"})

    def test_cli_prints_summary_and_writes_output(self) -> None:
        self._write_two_locale_screens()
        output = self.root / "copy.json"
        errors = io.StringIO()
        with contextlib.redirect_stdout(
            io.StringIO()
        ) as out, contextlib.redirect_stderr(errors):
            exit_code = main(
                [
                    "export-copy",
                    "--bundle",
                    str(self.bundle),
                    "--output",
                    str(output),
                ]
            )
        self.assertEqual(exit_code, 0)
        # This fixture has no verbatim copy, like an MCP-only bundle.
        self.assertIn("only trimmed copy", errors.getvalue())
        summary = json.loads(out.getvalue())
        self.assertEqual(summary["screens"], 2)
        self.assertEqual(summary["entries"], 3)
        self.assertEqual(summary["output"], str(output.resolve()))
        self.assertTrue(output.exists())


class VerbatimCopyTest(unittest.TestCase):
    """From Figma's `characters` to the exports without a changed character."""

    VALUES = {
        "1:2": "  Order\nsummary \u2028total\u00a0",
        "1:3": "   ",
        "1:4": "",
        "1:5": "\tTab",
    }

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.bundle = self.root / "bundle"
        unreadable = text_node("1:8", "x", name="Broken")
        del unreadable["characters"]
        hidden_parent = frame_node(
            "1:9", name="Old banner", visible=False,
            children=[text_node("1:10", "Retired")],
        )
        document = frame_node(
            "1:1",
            name="Cart",
            children=[
                *(text_node(node_id, value) for node_id, value in self.VALUES.items()),
                text_node("1:7", "Secret ", visible=False),
                unreadable,
                hidden_parent,
            ],
        )
        rest_input = write_rest_input(self.root, {"1:1": document})
        DesignCompiler(
            CompileOptions(
                feature_id="shop", input_dir=None, output_dir=self.bundle,
                rest_input=rest_input,
            )
        ).compile()

    def test_json_values_equal_the_characters_and_hidden_text_is_flagged(self) -> None:
        output = self.root / "copy.json"
        result = export_copy(self.bundle, output)
        entries = {item["nodeId"]: item for item in read_json(output)}
        self.assertEqual(
            {node_id: entries[node_id]["value"] for node_id in self.VALUES}, self.VALUES
        )
        self.assertTrue(all(entries[node_id]["visible"] for node_id in self.VALUES))
        self.assertEqual(entries["1:7"]["value"], "Secret ")
        self.assertIs(entries["1:7"]["visible"], False)
        # Hidden because its parent is.
        self.assertIs(entries["1:10"]["visible"], False)
        self.assertEqual(
            result["unreadableTextNodes"], [{"screenNodeId": "1:1", "nodeId": "1:8"}]
        )
        self.assertTrue(any("1:8" in note for note in result["notes"]))

    def test_csv_round_trips_the_same_values(self) -> None:
        output = self.root / "copy.csv"
        export_copy(self.bundle, output, format="csv")
        with output.open(encoding="utf-8", newline="") as file:
            rows = {row["nodeId"]: row for row in csv.DictReader(file)}
        self.assertEqual(
            {node_id: rows[node_id]["value"] for node_id in self.VALUES}, self.VALUES
        )
        self.assertEqual(rows["1:2"]["visible"], "true")
        self.assertEqual(rows["1:7"]["visible"], "false")

    def test_verify_mode_keeps_its_own_trimmed_visible_only_copy(self) -> None:
        screen = read_json(self.bundle / "screens" / "1-1.json")
        texts = {item["nodeId"]: item["value"] for item in screen["texts"]}
        self.assertEqual(texts["1:2"], "Order\nsummary \u2028total")
        self.assertNotIn("1:7", texts)
        self.assertNotIn("1:10", texts)

    def test_spec_shows_whitespace_and_line_breaks(self) -> None:
        output = self.root / "spec.md"
        export_design(self.bundle, output)
        spec = output.read_text(encoding="utf-8")
        self.assertIn('- text "  Order\\nsummary \\u2028total\\u00a0" 100×20', spec)
        self.assertIn('- text "   " 100×20', spec)
        self.assertIn('- text "\\tTab" 100×20', spec)
        # Nothing to build for a text without characters, so it has no line.
        self.assertNotIn('- text ""', spec)
        self.assertIn('hidden, not drawn: "Secret", "Old banner" (2)', spec)

    def test_spec_says_which_text_could_not_be_read(self) -> None:
        output = self.root / "spec.md"
        result = export_design(self.bundle, output)
        spec = output.read_text(encoding="utf-8")
        self.assertEqual(result["fidelity"]["unreadableTextNodes"], 1)
        self.assertIn("- ⚠ Text that could not be read (1): `1:8`.", spec)
        self.assertRegex(spec, r"- text 100×20 .*⚠ text not readable.*`1:8`")
        self.assertTrue(any("could not be read" in note for note in result["notes"]))

    def test_hidden_style_is_in_json_and_behind_all_properties(self) -> None:
        output = self.root / "spec.md"
        export_design(self.bundle, output)
        self.assertNotIn('"Secret "', output.read_text(encoding="utf-8"))
        export_design(self.bundle, output, all_properties=True)
        block = output.read_text(encoding="utf-8").partition('- text "Secret "')[2]
        self.assertIn(": hidden, not drawn", block.partition("\n")[0])
        self.assertIn('"fontSize": 14', block.partition("\n  - ")[0])

        export_design(self.bundle, output, format="json")
        elements = {
            item["nodeId"]: item
            for item in read_json(output)["screens"][0]["elements"]
        }
        self.assertTrue(elements["1:7"]["mustNotRender"])
        self.assertEqual(elements["1:7"]["hiddenStyle"]["fontSize"], 14)
        self.assertEqual(elements["1:7"]["copy"][0]["value"], "Secret ")


if __name__ == "__main__":
    unittest.main()
