"""An export never looks more complete than the evidence behind it.

Covers the ways a spec used to lose something without a word: a screen that
failed to collect, a `--screens` filter hiding a broken neighbour, `--exclude`
counting nodes it had removed, and a variable whose name is unknown.
"""

from __future__ import annotations

import contextlib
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

from figma_fixture import box, frame_node, solid, text_node, write_rest_input


RED = solid(1.0, 0.0, 0.0)


def screen(node_id: str, name: str, **overrides: Any) -> dict[str, Any]:
    prefix = node_id.split(":")[0]
    return frame_node(
        node_id, name=name, fills=[RED],
        children=[text_node(f"{prefix}:2", f"Hello {name}")], **overrides,
    )


class ExportTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.bundle = self.root / "bundle"

    def _compile(
        self,
        documents: dict[str, dict[str, Any]],
        failures: dict[str, str] | None = None,
        **manifest: Any,
    ) -> Path:
        """Compile `documents`, with `failures` requested but not collected."""

        rest_input = write_rest_input(self.root, documents)
        path = rest_input / "rest" / "collection-manifest.json"
        collection = read_json(path)
        if failures:
            collection["expectedNodeIds"] = sorted([*documents, *failures])
            collection["complete"] = False
            collection["failures"] = [
                {"id": node_id, "reason": reason}
                for node_id, reason in failures.items()
            ]
        collection.update(manifest)
        write_json(path, collection)
        DesignCompiler(
            CompileOptions(
                feature_id="shop", input_dir=None, output_dir=self.bundle,
                rest_input=rest_input,
            )
        ).compile()
        return self.bundle

    def _cli(self, *argv: str) -> tuple[int, dict[str, Any], str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, json.loads(out.getvalue() or "{}"), err.getvalue()

    def _export(self, command: str, *extra: str) -> tuple[int, dict[str, Any], str, str]:
        output = self.root / f"{command}.out"
        output.unlink(missing_ok=True)
        code, summary, err = self._cli(
            command, "--bundle", str(self.bundle), "--output", str(output), *extra
        )
        text = output.read_text(encoding="utf-8") if output.exists() else ""
        return code, summary, err, text


class MissingScreenTest(ExportTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._compile({"1:1": screen("1:1", "Home")}, {"2:1": "HTTP 500"})

    def test_compile_records_what_is_missing_and_why(self) -> None:
        self.assertEqual(
            read_json(self.bundle / "manifest.json")["collection"],
            {
                "complete": False,
                "missingScreens": [
                    {"nodeId": "2:1", "name": None, "reason": "HTTP 500"}
                ],
            },
        )

    def test_both_exports_refuse_with_exit_2_and_write_nothing(self) -> None:
        for command in ("export-design", "export-copy"):
            with self.subTest(command):
                code, _, err, text = self._export(command)
                self.assertEqual((code, text), (2, ""))
                self.assertIn("2:1: HTTP 500", err)
                self.assertIn("--allow-incomplete", err)

    def test_a_missing_screen_asked_for_by_id_is_refused_too(self) -> None:
        code, _, err, text = self._export("export-design", "--screens", "2:1")
        self.assertEqual((code, text), (2, ""))
        self.assertIn("2:1: HTTP 500", err)

    def test_allow_incomplete_lists_the_gap_near_the_top_of_the_spec(self) -> None:
        code, summary, err, text = self._export("export-design", "--allow-incomplete")
        self.assertEqual(code, 0)
        self.assertEqual(summary["missingScreens"][0]["nodeId"], "2:1")
        self.assertIn("missing screen 2:1: HTTP 500", err)
        head = text.partition("## Layers")[0]
        self.assertIn("This spec covers 1 of 2 screens.", head)
        self.assertIn("⚠ **This spec is incomplete.**", head)
        self.assertIn("  - missing screen 2:1: HTTP 500", head)

    def test_allow_incomplete_is_reported_by_the_copy_export(self) -> None:
        code, summary, err, text = self._export("export-copy", "--allow-incomplete")
        self.assertEqual(code, 0)
        self.assertEqual(summary["missingScreens"][0]["reason"], "HTTP 500")
        self.assertIn("missing screen 2:1: HTTP 500", err)
        self.assertEqual([item["value"] for item in json.loads(text)], ["Hello Home"])

    def test_json_export_carries_the_coverage(self) -> None:
        _, _, _, text = self._export(
            "export-design", "--allow-incomplete", "--format", "json"
        )
        coverage = json.loads(text)["coverage"]
        self.assertEqual((coverage["screens"], coverage["screensInBundle"]), (1, 2))
        self.assertEqual(coverage["missingScreens"][0]["nodeId"], "2:1")


class NoScreensTest(ExportTestCase):
    def test_a_bundle_without_screens_is_refused_by_both_exports(self) -> None:
        write_json(
            self.bundle / "manifest.json", {"featureId": "empty", "screens": []}
        )
        for command in ("export-design", "export-copy"):
            with self.subTest(command):
                code, _, err, text = self._export(command)
                self.assertEqual((code, text), (2, ""))
                self.assertIn("no screens", err)

    def test_an_undeclared_gap_is_refused_as_well(self) -> None:
        self._compile({"1:1": screen("1:1", "Home")}, complete=False)
        code, _, err, _ = self._export("export-design")
        self.assertEqual(code, 2)
        self.assertIn("does not declare its evidence complete", err)


class ScreenFilterTest(ExportTestCase):
    def setUp(self) -> None:
        super().setUp()
        self._compile(
            {
                "1:1": screen("1:1", "Home"),
                "2:1": screen("2:1", "Cart", quantumFillMode="SUPERPOSED"),
                "4:1": screen("4:1", "Profile"),
            },
            {"3:1": "HTTP 404"},
        )

    def test_complete_screens_export_and_say_what_they_leave_out(self) -> None:
        code, summary, err, text = self._export("export-design", "--screens", "1:1")
        self.assertEqual(code, 0)
        self.assertEqual((summary["screens"], summary["screensInBundle"]), (1, 4))
        head = text.partition("## Layers")[0]
        for where in (err, head):
            self.assertIn("This spec covers 1 of 4 screens.", where)
            self.assertIn("3:1", where)
            self.assertIn("not collected: HTTP 404", where)
            self.assertIn("2:1 (Cart)", where)
            self.assertIn("1 properties unknown to this version", where)
            # Left out, but nothing is wrong with it.
            self.assertNotIn("4:1", where)

    def test_an_unknown_property_is_no_reason_to_refuse(self) -> None:
        code, summary, err, text = self._export("export-design", "--screens", "1:1,2:1")
        self.assertEqual(code, 0)
        self.assertEqual(summary["fidelity"]["unknownProperties"], 1)
        self.assertIn("quantumFillMode", err)
        self.assertIn('⚠ Unknown to this version: quantumFillMode = "SUPERPOSED"', text)

    def test_several_screens_share_one_document(self) -> None:
        _, _, _, text = self._export("export-design", "--screens", "1:1,4:1")
        self.assertTrue(text.startswith("# shop — 2 screens\n"))
        self.assertIn("## Home — 200 × 100\n\nNode `1:1`\n\n### Before you start\n", text)
        self.assertIn("## Profile — 200 × 100\n\nNode `4:1`\n", text)
        self.assertEqual(text.count("### Layers\n"), 2)

    def test_a_whole_bundle_export_says_nothing_about_coverage(self) -> None:
        self._compile({"1:1": screen("1:1", "Home")})
        code, _, err, text = self._export("export-design")
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("covers", text)


class UnknownPropertyVisibilityTest(ExportTestCase):
    def _home_with_badge(self, **overrides: Any) -> dict[str, Any]:
        badge = frame_node("1:3", name="Badge", quantumFillMode="SUPERPOSED", **overrides)
        home = screen("1:1", "Home")
        home["children"].append(badge)
        return home

    def test_a_layer_left_out_still_reports_its_unknown_property(self) -> None:
        for document, extra in (
            (self._home_with_badge(), ("--exclude", "Badge")),
            (self._home_with_badge(visible=False), ()),
        ):
            with self.subTest(extra):
                self._compile({"1:1": document})
                code, _, err, text = self._export("export-design", *extra)
                self.assertEqual(code, 0)
                self.assertIn("quantumFillMode", err)
                head, _, body = text.partition("## Layers")
                self.assertIn("- ⚠ Properties unknown to this version (1): quantumFillMode.", head)
                self.assertIn("On layers that are not listed above", body)
                self.assertIn(
                    '- ⚠ Unknown to this version: quantumFillMode = "SUPERPOSED"; `1:3`', body
                )

    def test_a_screen_from_an_mcp_capture_says_so_next_to_a_complete_one(self) -> None:
        self._compile({"1:1": self._home_with_badge()})
        write_json(
            self.bundle / "screens" / "mcp.json",
            {"nodeId": "9:1", "name": "Mcp", "elements": [], "texts": []},
        )
        manifest = read_json(self.bundle / "manifest.json")
        manifest["screens"].append(
            {"nodeId": "9:1", "name": "Mcp", "compiledPath": "screens/mcp.json"}
        )
        write_json(self.bundle / "manifest.json", manifest)
        code, _, err, text = self._export("export-design")
        self.assertEqual(code, 0)
        self.assertIn("quantumFillMode", err)
        home, _, mcp = text.partition("## Mcp")
        self.assertNotIn("no REST evidence", home)
        self.assertIn("⚠ This screen has no REST evidence", mcp)


class ExcludeTest(ExportTestCase):
    def setUp(self) -> None:
        super().setUp()
        home = screen("1:1", "Home")
        home["children"].append(
            frame_node(
                "1:3",
                name="Status Bar",
                # The only fill of its kind, so the kind count must drop too.
                fills=[{"type": "GRADIENT_RADIAL", "gradientStops": []}],
                cornerRadius=4.0,
                children=[text_node("1:4", "12:00", opacity=0.5)],
            )
        )
        self._compile({"1:1": home})

    def test_body_counts_and_json_use_one_node_set(self) -> None:
        output = self.root / "spec.json"
        full = export_design(self.bundle, output, format="json")
        self.assertEqual((full["elements"], full["texts"]), (4, 2))
        result = export_design(
            self.bundle, output, format="json", exclude_names=["Status Bar"]
        )
        document = read_json(output)
        elements = document["screens"][0]["elements"]
        self.assertEqual([item["nodeId"] for item in elements], ["1:1", "1:2"])
        self.assertEqual(document["fidelity"]["nodes"], 2)
        self.assertEqual((result["elements"], result["texts"]), (2, 1))
        self.assertEqual(result["fidelity"]["notCompiled"], 0)
        self.assertEqual(full["fidelity"]["notCompiled"], 1)
        self.assertLess(
            result["fidelity"]["compiledProperties"],
            full["fidelity"]["compiledProperties"],
        )
        self.assertEqual(document["excludedLayerNames"], ["Status Bar"])

        _, _, _, text = self._export("export-design", "--exclude", "Status Bar")
        self.assertNotIn("12:00", text)
        self.assertNotIn("not expressed", text)
        self.assertIn("Excluded from this spec: `Status Bar`", text)

    def test_a_name_that_matches_nothing_is_pointed_out(self) -> None:
        code, _, err, text = self._export("export-design", "--exclude", "Statusbar")
        self.assertEqual(code, 0)
        self.assertIn("'Statusbar' matched no layer", err)
        self.assertIn("no layer has this name: `Statusbar`", text)
        self.assertNotIn("Excluded from this spec", text)


class UnresolvedVariableTest(ExportTestCase):
    ALIAS = {"type": "VARIABLE_ALIAS", "id": "VariableID:9:9"}

    def test_the_id_is_in_one_table_and_not_on_the_line(self) -> None:
        home = screen(
            "1:1", "Home", layoutMode="VERTICAL", itemSpacing=8.0,
            boundVariables={"fills": [self.ALIAS], "itemSpacing": self.ALIAS},
        )
        self._compile({"1:1": home})
        code, summary, err, text = self._export("export-design")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(summary["fidelity"]["unresolvedVariables"], 2)
        self.assertEqual(text.count("VariableID:9:9"), 1)
        self.assertIn(
            "| `VariableID:9:9` | #FF0000, 8 | fill color, gap | 1 |", text
        )
        self.assertIn("- Variables (1): their names were not available", text)

    def test_no_table_without_variables(self) -> None:
        self._compile({"1:1": screen("1:1", "Home")})
        _, _, _, text = self._export("export-design")
        self.assertNotIn("Variable", text)

    def test_a_hidden_layer_keeps_its_variable_in_json(self) -> None:
        home = screen("1:1", "Home")
        home["children"][0].update(
            visible=False, boundVariables={"fills": [self.ALIAS]}
        )
        self._compile({"1:1": home})
        _, summary, _, text = self._export("export-design", "--format", "json")
        self.assertEqual(summary["fidelity"]["unresolvedVariables"], 1)
        hidden = json.loads(text)["screens"][0]["elements"][1]
        self.assertEqual(hidden["variables"][0]["variableId"], "VariableID:9:9")


class UncompiledFillTest(ExportTestCase):
    def test_a_fill_that_cannot_be_said_never_reads_as_transparent(self) -> None:
        home = screen("1:1", "Home")
        home["fills"] = [{"type": "GRADIENT_DIAMOND", "gradientStops": []}]
        self._compile({"1:1": home})
        _, _, _, text = self._export("export-design")
        self.assertIn("⚠ not expressed: diamond gradient", text)
        _, _, _, text = self._export("export-design", "--format", "json")
        self.assertNotIn("#00000000", text)
        self.assertIn("GRADIENT_DIAMOND", text)

    def test_a_fill_that_is_switched_off_is_not_printed(self) -> None:
        home = screen("1:1", "Home")
        home["fills"] = [{**RED, "visible": False}]
        self._compile({"1:1": home})
        _, _, _, text = self._export("export-design")
        self.assertIn('- frame "Home" 200×100 at (0, 0)\n', text)
        _, _, _, text = self._export("export-design", "--format", "json")
        self.assertIn('"backgroundColor": "#00000000"', text)


class LegacyBundleTest(ExportTestCase):
    def test_a_bundle_from_before_the_collection_record_still_exports(self) -> None:
        self._compile({"1:1": screen("1:1", "Home")})
        manifest = read_json(self.bundle / "manifest.json")
        del manifest["collection"]
        write_json(self.bundle / "manifest.json", manifest)
        self.assertEqual(self._export("export-design")[0], 0)
        self.assertEqual(export_copy(self.bundle, self.root / "c.json")["entries"], 1)


if __name__ == "__main__":
    unittest.main()
