"""What a spec does with values it cannot express, and properties it does not know.

Both are shown on their layer behind a `⚠`, counted at the top of the document,
and neither stops the export: the person who asked for a spec gets one, with
its gaps in sight. The gates are stricter, and stay so: the same bundle keeps
its accounting violations, and the accounting gate still fails on them.
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any

from exact_design_spec.cli import main
from exact_design_spec.compiler import CompileOptions, DesignCompiler
from exact_design_spec.design_export import export_design
from exact_design_spec.util import read_json

from figma_fixture import box, frame_node, solid, text_node, write_rest_input


def _document(*, violation: bool = False) -> dict[str, Any]:
    root = frame_node(
        "1:1",
        name="Screen",
        blendMode="MULTIPLY",
        fills=[
            {
                "type": "GRADIENT_RADIAL",
                "gradientStops": [
                    {"color": {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0}, "position": 0}
                ],
            }
        ],
        children=[
            text_node("1:2", "Hello", absoluteBoundingBox=box(10, 20, 60, 24)),
            {
                "id": "1:3",
                "name": "Icon",
                "type": "VECTOR",
                "absoluteBoundingBox": box(0, 0, 16, 16),
                "fills": [solid(0.0, 0.0, 0.0)],
            },
        ],
    )
    if violation:
        root["quantumFillMode"] = "SUPERPOSED"
    return root


class SpecFidelityTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _compile(
        self, document: dict[str, Any] | None = None, *, violation: bool = False
    ) -> Path:
        rest_input = write_rest_input(
            self.root, {"1:1": document or _document(violation=violation)}
        )
        bundle = self.root / "bundle"
        DesignCompiler(
            CompileOptions(
                feature_id="fidelity",
                input_dir=rest_input,
                output_dir=bundle,
                rest_input=rest_input,
            )
        ).compile()
        return bundle

    def _spec(self, bundle: Path, **kwargs: Any) -> str:
        output = self.root / "spec.md"
        export_design(bundle, output, **kwargs)
        return output.read_text(encoding="utf-8")

    def _line(self, spec: str, part: str) -> str:
        return next(line for line in spec.splitlines() if part in line)

    def test_a_value_without_css_is_marked_on_its_line(self) -> None:
        line = self._line(self._spec(self._compile()), '- frame "Screen"')
        # One stop and no handles: there is no gradient to write.
        self.assertIn(
            "⚠ not expressed: radial gradient, stops #FFFFFF 0%, handles not given", line
        )
        self.assertIn("mix-blend-mode multiply", line)
        # Whoever wants the raw value has to find the node.
        self.assertTrue(line.endswith("; `1:1`"))

    def test_a_clean_node_gets_no_warning(self) -> None:
        spec = self._spec(self._compile())
        self.assertNotIn("⚠", self._line(spec, '- text "Hello"'))
        self.assertNotIn("⚠", self._line(spec, '- graphic 16×16'))

    def test_the_count_leads_the_document(self) -> None:
        head = self._spec(self._compile()).partition("## Layers")[0]
        self.assertIn("- ⚠ Layers with a value this version cannot express (1)", head)
        self.assertIn("`rest/nodes/1-1.json`", head)
        self.assertNotIn("unknown to this version", head)

    def test_json_export_carries_the_same_fidelity(self) -> None:
        bundle = self._compile()
        output = self.root / "spec.json"
        export_design(bundle, output, format="json")
        fidelity = json.loads(output.read_text(encoding="utf-8"))["fidelity"]
        self.assertEqual(len(fidelity["notCompiled"]), 3)
        self.assertEqual(fidelity["accountingViolations"], [])

    def test_an_unknown_property_is_shown_raw_and_counted(self) -> None:
        bundle = self._compile(violation=True)
        output = self.root / "spec.md"
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["export-design", "--bundle", str(bundle), "--output", str(output)])
        self.assertEqual(code, 0)
        self.assertIn("1 properties unknown to this version (quantumFillMode)", err.getvalue())
        self.assertEqual(json.loads(out.getvalue())["fidelity"]["unknownProperties"], 1)
        spec = output.read_text(encoding="utf-8")
        head, _, body = spec.partition("## Layers")
        self.assertIn("- ⚠ Properties unknown to this version (1): quantumFillMode.", head)
        self.assertIn(
            '  - ⚠ Unknown to this version: quantumFillMode = "SUPERPOSED"; `1:1`', body
        )

    def test_a_long_unknown_value_is_cut_and_says_so(self) -> None:
        document = _document()
        document["fills"][0]["prismMap"] = {"facets": list(range(200))}
        spec = self._spec(self._compile(document))
        line = self._line(spec, "Unknown to this version: fills[].prismMap")
        self.assertIn('{"facets": [0, 1, 2', line)
        self.assertRegex(line, r"… \(cut at 200 of \d+ characters\); `1:1`$")

    def test_the_json_export_counts_unknown_properties(self) -> None:
        bundle = self._compile(violation=True)
        output = self.root / "spec.json"
        export_design(bundle, output, format="json")
        fidelity = read_json(output)["fidelity"]
        self.assertEqual(
            fidelity["unknownProperties"],
            [{"screenNodeId": "1:1", "property": "quantumFillMode", "layers": 1}],
        )
        self.assertEqual(len(fidelity["accountingViolations"]), 1)

    def test_the_bundle_keeps_the_violation_for_the_gates(self) -> None:
        bundle = self._compile(violation=True)
        accounting = read_json(bundle / "property-accounting.json")
        self.assertEqual(
            accounting["violations"],
            [
                {
                    "screenNodeId": "1:1", "nodeId": "1:1", "key": "quantumFillMode",
                    "reason": "unknown canonical property",
                }
            ],
        )

    def test_bundle_without_accounting_says_it_cannot_account(self) -> None:
        bundle = self.root / "bundle"
        (bundle / "screens").mkdir(parents=True)
        (bundle / "screens" / "s.json").write_text(
            json.dumps({"nodeId": "1:1", "name": "Mcp", "elements": [], "texts": []})
        )
        (bundle / "manifest.json").write_text(
            json.dumps(
                {
                    "featureId": "mcp",
                    "screens": [
                        {"nodeId": "1:1", "name": "Mcp", "compiledPath": "screens/s.json"}
                    ],
                }
            )
        )
        spec = self._spec(bundle)
        self.assertIn("⚠ This screen has no REST evidence", spec)
        self.assertIn("_This screen has no layers in this spec._", spec)


if __name__ == "__main__":
    unittest.main()
