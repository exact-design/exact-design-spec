"""The extract path (collect, compile, export-design, export-copy) is stdlib only.

Pillow was imported by the compiler just to read a screenshot's size. These
tests keep it out: the PNG header reader replaces it, and a whole
compile + export run must work in a process where `PIL` cannot be imported.
"""

from __future__ import annotations

import base64
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

from exact_design_spec.util import read_png_size

from figma_fixture import PNG_BASE64, box, frame_node, solid, text_node, write_rest_input

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def png_header(width: int, height: int) -> bytes:
    """Signature + IHDR only: enough for a header reader, never decoded."""

    return (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", width, height)
        + b"\x08\x06\x00\x00\x00"
        + b"\x00\x00\x00\x00"
    )


class ReadPngSizeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _write(self, content: bytes) -> Path:
        path = self.root / "image.png"
        path.write_bytes(content)
        return path

    def test_reads_a_real_png(self) -> None:
        path = self._write(base64.b64decode(PNG_BASE64))
        self.assertEqual(read_png_size(path), (1, 1))

    def test_reads_width_and_height_in_the_right_order(self) -> None:
        self.assertEqual(read_png_size(self._write(png_header(375, 812))), (375, 812))

    def test_rejects_a_file_that_is_not_a_png(self) -> None:
        for content in (b"", b"GIF89a" + b"\x00" * 30, b"\x89PNG\r\n\x1a\n" + b"x" * 20):
            with self.assertRaises(ValueError, msg=content[:8]):
                read_png_size(self._write(content))

    def test_pixel_guard_warns_above_the_limit_and_refuses_far_above(self) -> None:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            self.assertEqual(read_png_size(self._write(png_header(6000, 5000))), (6000, 5000))
        self.assertTrue(any("30000000 pixels" in str(item.message) for item in caught))
        with self.assertRaises(ValueError) as raised:
            read_png_size(self._write(png_header(10000, 6000)))
        self.assertIn("pixel limit", str(raised.exception))


class ExtractPathWithoutPillowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        blocker = self.root / "blocker"
        blocker.mkdir()
        (blocker / "sitecustomize.py").write_text(
            "import sys\n"
            "class _Block:\n"
            "    def find_spec(self, name, path=None, target=None):\n"
            "        if name == 'PIL' or name.startswith('PIL.'):\n"
            "            raise ModuleNotFoundError(\"No module named 'PIL'\", name='PIL')\n"
            "        return None\n"
            "sys.meta_path.insert(0, _Block())\n",
            encoding="utf-8",
        )
        self.env = {
            **os.environ,
            "PYTHONPATH": os.pathsep.join([str(blocker), str(REPOSITORY_ROOT / "src")]),
        }
        self.env.pop("EXACT_DESIGN_SPEC_MODE", None)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "exact_design_spec", *args],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_pillow_really_is_blocked_in_the_child(self) -> None:
        probe = subprocess.run(
            [sys.executable, "-c", "import PIL"],
            env=self.env, capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(probe.returncode, 0)

    def test_compile_and_export_run_without_pillow(self) -> None:
        document = frame_node(
            "1:1",
            name="Screen",
            fills=[solid(0.0, 0.0, 0.0)],
            children=[text_node("1:2", "Exact copy", absoluteBoundingBox=box(10, 20, 60, 24))],
        )
        rest_input = write_rest_input(self.root, {"1:1": document})
        bundle = self.root / "bundle"

        compiled = self._run(
            "compile", "--rest-input", str(rest_input),
            "--output", str(bundle), "--feature-id", "no-pillow",
        )
        self.assertEqual(compiled.returncode, 0, compiled.stderr)
        self.assertEqual(json.loads(compiled.stdout)["accountingViolations"], 0)

        spec = self.root / "spec.md"
        exported = self._run(
            "export-design", "--bundle", str(bundle), "--output", str(spec)
        )
        self.assertEqual(exported.returncode, 0, exported.stderr)
        self.assertIn('- text "Exact copy" 60×24', spec.read_text(encoding="utf-8"))

        copy = self.root / "copy.json"
        exported_copy = self._run(
            "export-copy", "--bundle", str(bundle), "--output", str(copy)
        )
        self.assertEqual(exported_copy.returncode, 0, exported_copy.stderr)


if __name__ == "__main__":
    unittest.main()
