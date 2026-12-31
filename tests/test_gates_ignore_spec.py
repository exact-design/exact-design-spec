"""What was loosened for the spec is not loosened for the gates.

`export-design` writes a spec with an unknown property in it, and prints values
the gated contract has no place for. Neither may reach verify mode: a bundle
still records the violation, the accounting gate still fails on it, and the
Figma properties the spec is written from are read by no gate.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from exact_design_spec.compiler import CompileOptions, DesignCompiler
from exact_design_spec.design_export import export_design
from exact_design_spec.util import read_json, write_json
from exact_design_spec.validators import GateValidator, ValidateOptions, create_snapshot_template

from figma_fixture import showcase_screen, write_rest_input


class GatesIgnoreSpecTest(unittest.TestCase):
    maxDiff = None

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.bundle = self.root / "bundle"

    def _compile(self, **overrides: Any) -> dict[str, Any]:
        document = {**showcase_screen(), **overrides}
        DesignCompiler(
            CompileOptions(
                feature_id="gates", input_dir=None, output_dir=self.bundle,
                rest_input=write_rest_input(self.root, {"1:1": document}),
            )
        ).compile()
        return read_json(self.bundle / "property-accounting.json")

    def _validate(self, change: Any = None) -> dict[str, Any]:
        """Gate the design against itself, after `change` to the snapshot."""

        actual = self.root / "actual.json"
        snapshot = create_snapshot_template(self.bundle, actual, use_reference_screenshots=True)
        if change:
            change(snapshot["screens"]["1:1"]["elements"])
            write_json(actual, snapshot)
        config = self.root / "config.json"
        write_json(
            config,
            {
                "allowSelfTestSnapshot": True,
                "requireReferenceScreenshots": False,
                "requireFlowContract": False,
                "requireComponentContract": False,
            },
        )
        return GateValidator(
            ValidateOptions(self.bundle, actual, self.root / "report", config_path=config)
        ).validate()

    def test_the_accounting_of_a_known_design_is_unchanged(self) -> None:
        """Counted with the code from before the spec got one line per layer."""

        accounting = self._compile()
        self.assertEqual(
            accounting["counts"],
            {
                "screens": 1, "nodes": 27, "compiledKeys": 72, "preservedOpaqueKeys": 12,
                "unsupported": 2, "violations": 0, "unresolvedTokenBindings": 0,
                "nonRenderingNodes": 0, "unverifiedImageFills": 1,
            },
        )
        self.assertEqual(
            [(item["nodeId"], item["reason"]) for item in accounting["unsupported"]],
            [
                ("1:6", "effect type is not compiled: LAYER_BLUR"),
                ("1:7", "paint type is not compiled: IMAGE"),
            ],
        )

    def test_no_gate_reads_the_properties_kept_for_the_spec(self) -> None:
        def break_it(elements: dict[str, Any]) -> None:
            elements["1:6"]["style"]["backgroundColor"] = "#000000"
            elements["1:3"]["rect"]["width"] += 40
            del elements["5:02"]

        self._compile()
        for change in (None, break_it):
            with self.subTest(change):
                before = self._validate(change)
                path = self.bundle / "screens" / "1-1.json"
                screen = read_json(path)
                for element in screen["elements"]:
                    del element["figma"]
                write_json(path, screen)
                after = self._validate(change)
                for key in ("passed", "gates", "defects"):
                    self.assertEqual(before[key], after[key])
                self._compile()
        self.assertFalse(after["passed"])

    def test_an_unknown_property_still_fails_the_accounting_gate(self) -> None:
        accounting = self._compile(quantumFillMode="SUPERPOSED")
        self.assertEqual(accounting["counts"]["violations"], 1)
        export_design(self.bundle, self.root / "spec.md")
        report = self._validate()
        self.assertFalse(report["passed"])
        self.assertIn("quantumFillMode", json.dumps(report["defects"]))
        screen = read_json(self.bundle / "screens" / "1-1.json")
        self.assertFalse(screen["status"]["specCompiled"])


if __name__ == "__main__":
    unittest.main()
