"""Where the tool writes, and what it refuses to write over or through."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from exact_design_spec.cli import main
from exact_design_spec.collector import CollectOptions, FigmaCollector, HTTPResponse
from exact_design_spec.compiler import BUNDLE_OUTPUTS, CompileOptions, DesignCompiler
from exact_design_spec.copy_export import export_copy
from exact_design_spec.design_export import export_design
from exact_design_spec.util import ensure_gitignore_all

from figma_fixture import frame_node, text_node, write_rest_input


def snapshot(directory: Path) -> dict[str, str]:
    return {
        str(path.relative_to(directory)): path.read_text(encoding="utf-8")
        for path in sorted(directory.rglob("*"))
        if path.is_file() and not path.is_symlink()
    }


class OutputPathTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.outside = self.root / "outside"
        self.outside.mkdir()
        (self.outside / "keep.txt").write_text("mine", encoding="utf-8")
        self.bundle = self.root / "bundle"

    def _compile(self, **overrides: object) -> None:
        rest_input = write_rest_input(
            self.root, {"1:1": frame_node("1:1", children=[text_node("1:2", "Hi")])}
        )
        DesignCompiler(
            CompileOptions(
                **{
                    "feature_id": "shop", "input_dir": None,
                    "output_dir": self.bundle, "rest_input": rest_input, **overrides,
                }
            )
        ).compile()


class CompilerOutputTest(OutputPathTestCase):
    def test_every_bundle_output_that_leaves_the_bundle_is_refused_first(self) -> None:
        for name in BUNDLE_OUTPUTS:
            with self.subTest(name):
                bundle = self.root / f"bundle-{name}"
                bundle.mkdir()
                is_file = name.endswith(".json")
                target = self.outside / "keep.txt" if is_file else self.outside
                (bundle / name).symlink_to(target)
                with self.assertRaisesRegex(ValueError, "escapes"):
                    self._compile(output_dir=bundle)
                self.assertEqual(snapshot(self.outside), {"keep.txt": "mine"})
                self.assertEqual([item.name for item in bundle.iterdir()], [name])

    def test_a_symlink_inside_an_output_directory_is_refused(self) -> None:
        (self.bundle / "screens").mkdir(parents=True)
        (self.bundle / "screens" / "1-1.json").symlink_to(self.outside / "keep.txt")
        with self.assertRaisesRegex(ValueError, "escapes"):
            self._compile()
        self.assertEqual(snapshot(self.outside), {"keep.txt": "mine"})

    def test_a_refused_compile_leaves_the_previous_bundle_alone(self) -> None:
        self._compile()
        before = snapshot(self.bundle)
        (self.bundle / "references").rmdir()
        (self.bundle / "references").symlink_to(self.outside)
        with self.assertRaisesRegex(ValueError, "escapes"):
            self._compile()
        self.assertEqual(snapshot(self.bundle), before)

    def test_a_symlink_that_stays_inside_is_fine(self) -> None:
        (self.bundle / "real").mkdir(parents=True)
        (self.bundle / "screens").symlink_to(self.bundle / "real")
        self._compile()
        self.assertTrue((self.bundle / "real" / "1-1.json").is_file())

    def test_the_output_directory_itself_may_be_a_symlink(self) -> None:
        self.bundle.symlink_to(self.outside)
        self._compile()
        self.assertTrue((self.outside / "manifest.json").is_file())


class CollectorOutputTest(OutputPathTestCase):
    def test_symlinked_evidence_directories_are_refused_before_any_request(self) -> None:
        token = self.root / "token"
        token.write_text("figd_test_token", encoding="utf-8")
        for name in ("rest", "rest/nodes", "rest/images"):
            with self.subTest(name):
                output = self.root / f"evidence-{name.replace('/', '-')}"
                (output / name).parent.mkdir(parents=True)
                (output / name).symlink_to(self.outside)
                calls: list[str] = []

                def transport(url, headers, timeout):
                    calls.append(url)
                    return HTTPResponse(200, {}, b"{}")

                with self.assertRaisesRegex(ValueError, "escapes"):
                    FigmaCollector(
                        CollectOptions(
                            file_key="FILE", output_dir=output, node_ids=["1:1"],
                            transport=transport, token_file=token,
                        )
                    ).collect()
                self.assertEqual(calls, [])
                self.assertEqual(snapshot(self.outside), {"keep.txt": "mine"})


class ExportOutputTest(OutputPathTestCase):
    def test_an_output_file_that_is_a_symlink_elsewhere_is_refused(self) -> None:
        self._compile()
        target = self.root / "exports" / "spec.md"
        target.parent.mkdir()
        target.symlink_to(self.outside / "keep.txt")
        for export in (export_design, export_copy):
            with self.subTest(export.__name__):
                with self.assertRaisesRegex(ValueError, "escapes"):
                    export(self.bundle, target)
        self.assertEqual(snapshot(self.outside), {"keep.txt": "mine"})


class GitignoreTest(OutputPathTestCase):
    def _ensure(self) -> tuple[bool, str]:
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            written = ensure_gitignore_all(self.bundle, ("screens", "manifest.json"))
        return written, errors.getvalue()

    def test_a_new_directory_gets_one_without_a_warning(self) -> None:
        written, warning = self._ensure()
        self.assertEqual((written, warning), (True, ""))
        self.assertIn("\n*\n", (self.bundle / ".gitignore").read_text(encoding="utf-8"))

    def test_an_existing_one_is_kept_and_judged(self) -> None:
        self.bundle.mkdir()
        path = self.bundle / ".gitignore"
        for content, covered in (
            ("*\n", True),
            ("# mine\n/*\n!.gitignore\n", True),
            ("screens/\n/manifest.json\n", True),
            ("screens/\n", False),
            ("*\n!screens/\n", False),
            ("", False),
        ):
            with self.subTest(content):
                path.write_text(content, encoding="utf-8")
                written, warning = self._ensure()
                self.assertFalse(written)
                self.assertEqual(path.read_text(encoding="utf-8"), content)
                self.assertEqual(warning == "", covered, warning)

    def test_a_repository_root_is_never_told_to_ignore_everything(self) -> None:
        # `.git` is a directory in a clone and a file in a worktree.
        for kind in ("directory", "file"):
            with self.subTest(kind):
                self.bundle = self.root / f"repo-{kind}"
                self.bundle.mkdir()
                if kind == "directory":
                    (self.bundle / ".git").mkdir()
                else:
                    (self.bundle / ".git").write_text("gitdir: x", encoding="utf-8")
                written, warning = self._ensure()
                self.assertFalse(written)
                self.assertFalse((self.bundle / ".gitignore").exists())
                self.assertIn("git repository root", warning)

    def test_a_dangling_symlink_is_not_written_through(self) -> None:
        self.bundle.mkdir()
        (self.bundle / ".gitignore").symlink_to(self.outside / "created")
        written, warning = self._ensure()
        self.assertFalse(written)
        self.assertFalse((self.outside / "created").exists())
        self.assertIn("warning:", warning)

    def test_collect_and_compile_warn_at_a_repository_root(self) -> None:
        self.bundle.mkdir()
        (self.bundle / ".git").mkdir()
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            self._compile()
        self.assertIn("git repository root", errors.getvalue())
        self.assertFalse((self.bundle / ".gitignore").exists())


class RestOnlyCompileTest(OutputPathTestCase):
    """`--rest-input` alone compiles REST evidence and nothing lying beside it."""

    def test_mcp_files_in_the_same_directory_are_not_read(self) -> None:
        rest_input = write_rest_input(
            self.root, {"1:1": frame_node("1:1", children=[text_node("1:2", "Hi")])}
        )
        stray = rest_input / "stray.get-design-context.raw.json"
        stray.write_text("not even JSON", encoding="utf-8")
        argv = [
            "compile", "--rest-input", str(rest_input),
            "--output", str(self.bundle), "--feature-id", "shop",
        ]
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(argv), 0)
            # Naming the directory as MCP input is what opts in.
            self.assertEqual(main([*argv, "--input", str(rest_input)]), 1)
        self.assertEqual(json.loads(out.getvalue())["detailedContexts"], 1)

    def test_a_node_response_from_another_version_fails_the_compile(self) -> None:
        rest_input = write_rest_input(self.root, {"1:1": frame_node("1:1")})
        path = rest_input / "rest" / "collection-manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["fileVersion"] = "99"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = main(
                [
                    "compile", "--rest-input", str(rest_input),
                    "--output", str(self.bundle), "--feature-id", "shop",
                ]
            )
        self.assertEqual(code, 1)
        self.assertIn("version 9001", errors.getvalue())
        self.assertIn("pins 99", errors.getvalue())
        self.assertFalse((self.bundle / "manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
