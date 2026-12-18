"""spec.md must not be silent about what the compiler could not express.

The compiler records known-but-uncompilable values (a radial gradient, a blend
mode) in `propertyAccounting.unsupported` without raising a violation, so a
spec built only from `style` reads as if the gradient never existed. These
tests hold the export to saying so: per node, in a Fidelity summary at the
top, and by refusing to export a bundle whose accounting has violations
unless the caller asks for an incomplete spec on purpose.
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any

from exact_spec.cli import main
from exact_spec.compiler import CompileOptions, DesignCompiler
from exact_spec.design_export import AccountingViolationsError, export_design

from test_canonical import box, frame_node, solid, text_node, write_rest_input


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

    def _compile(self, *, violation: bool = False) -> Path:
        rest_input = write_rest_input(
            self.root, {"1:1": _document(violation=violation)}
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

    def test_unsupported_values_are_marked_on_their_node(self) -> None:
        spec = self._spec(self._compile())
        lines = spec.splitlines()
        screen = next(i for i, line in enumerate(lines) if line.startswith("- **") and "`1:1`" in line)
        marked = [line for line in lines[screen : screen + 6] if "⚠ Not compiled" in line]
        self.assertTrue(any("fills" in line and "GRADIENT_RADIAL" in line for line in marked), marked)
        self.assertTrue(any("blendMode" in line and "MULTIPLY" in line for line in marked), marked)
        self.assertTrue(all(line.rstrip().endswith("see evidence") for line in marked))
        icon = next(i for i, line in enumerate(lines) if "- **" in line and "`1:3`" in line)
        self.assertIn("⚠ Not compiled", lines[icon + 1])

    def test_a_clean_node_gets_no_warning(self) -> None:
        spec = self._spec(self._compile())
        text = next(i for i, line in enumerate(spec.splitlines()) if "- **" in line and "`1:2`" in line)
        self.assertNotIn("⚠", spec.splitlines()[text + 1])

    def test_fidelity_summary_leads_the_document_with_counts(self) -> None:
        spec = self._spec(self._compile())
        rest = spec.partition("## Fidelity")[2]
        self.assertTrue(rest, "no Fidelity section")
        # The summary comes before any screen section.
        self.assertLess(spec.index("## Fidelity"), spec.index("## Screen"))
        section = rest.split("\n## ", 1)[0]
        self.assertRegex(section, r"- Compiled: \d+ property kinds across 3 nodes")
        self.assertRegex(section, r"- Not compiled: 3\b")
        self.assertRegex(section, r"- Preserved opaque: \d+ property kinds")
        self.assertRegex(section, r"- Accounting violations: 0\b")
        self.assertIn("`1:1` fills", section)

    def test_json_export_carries_the_same_fidelity(self) -> None:
        bundle = self._compile()
        output = self.root / "spec.json"
        export_design(bundle, output, format="json")
        fidelity = json.loads(output.read_text(encoding="utf-8"))["fidelity"]
        self.assertEqual(len(fidelity["notCompiled"]), 3)
        self.assertEqual(fidelity["accountingViolations"], [])

    def test_excluding_a_subtree_does_not_report_its_gaps(self) -> None:
        bundle = self._compile()
        spec = self._spec(bundle, exclude_names=["Icon"])
        self.assertRegex(spec, r"- Not compiled: 2\b")

    def test_violations_refuse_the_export_and_write_nothing(self) -> None:
        bundle = self._compile(violation=True)
        output = self.root / "spec.md"
        with self.assertRaises(AccountingViolationsError) as raised:
            export_design(bundle, output)
        self.assertIn("quantumFillMode", str(raised.exception))
        self.assertIn("--allow-incomplete", str(raised.exception))
        self.assertFalse(output.exists())

    def test_allow_incomplete_lists_the_violations_in_the_spec(self) -> None:
        spec = self._spec(self._compile(violation=True), allow_incomplete=True)
        self.assertRegex(spec, r"- Accounting violations: 1 — \*\*this spec is incomplete")
        self.assertIn("`1:1` quantumFillMode: unknown canonical property", spec)
        self.assertIn("⚠ Accounting violation: quantumFillMode", spec)

    def test_cli_exits_2_with_a_clear_message_unless_allowed(self) -> None:
        bundle = self._compile(violation=True)
        output = self.root / "spec.md"
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = main(["export-design", "--bundle", str(bundle), "--output", str(output)])
        self.assertEqual(code, 2)
        self.assertIn("accounting violation", err.getvalue())
        self.assertFalse(output.exists())

        out = io.StringIO()
        with redirect_stdout(out):
            code = main(
                [
                    "export-design", "--bundle", str(bundle),
                    "--output", str(output), "--allow-incomplete",
                ]
            )
        self.assertEqual(code, 0)
        self.assertTrue(output.exists())
        self.assertEqual(json.loads(out.getvalue())["fidelity"]["accountingViolations"], 1)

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
        self.assertIn("no per-property accounting", spec)


if __name__ == "__main__":
    unittest.main()
