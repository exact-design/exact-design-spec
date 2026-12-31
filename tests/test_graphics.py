"""Downloading the graphics a spec names.

The same promises as `collect`: few limited requests, the pinned version, the
token only to api.figma.com, and no file of the user's lost.
"""

from __future__ import annotations

import contextlib
import io
import json
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from exact_design_spec.cli import main
from exact_design_spec.collector import CollectOptions, CollectorError, HTTPResponse
from exact_design_spec.graphics import GRAPHICS_MANIFEST, GraphicsCollector
from test_collect_limits import LIMITED, PNG, TOKEN, CollectCase, FakeFigma, status


SVG = b'<svg width="16" height="16" xmlns="http://www.w3.org/2000/svg"></svg>'


def drawing(answer=None, body: bytes = SVG) -> FakeFigma:
    return FakeFigma(
        lambda kind, ids: (answer and answer(kind, ids))
        or (HTTPResponse(200, {}, body) if kind == "download" else None)
    )


class GraphicsTest(CollectCase):
    def setUp(self) -> None:
        super().setUp()
        self.target = self.root / "graphics"
        self.bundle = self.root / "bundle"
        self.compile("7")

    def compile(self, version: str) -> None:
        """Collect and compile the one test screen at a version of the file."""

        self.collect(FakeFigma(version=version))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(0, main([
                "compile", "--rest-input", str(self.output), "--output", str(self.bundle),
                "--feature-id", "test",
            ]))

    def graphics(self, figma: FakeFigma, *ids: str, **options):
        errors = io.StringIO()
        try:
            with contextlib.redirect_stderr(errors):
                return GraphicsCollector(
                    self.bundle,
                    CollectOptions(
                        file_key="", output_dir=self.target, node_ids=list(ids),
                        transport=figma, image_transport=figma,
                        token_file=self.token_file, sleep=self.sleep,
                    ),
                    **options,
                ).collect()
        finally:
            self.err = errors.getvalue()
            self.assertNotIn(TOKEN, self.err)

    def test_one_request_at_the_pinned_version(self) -> None:
        figma = drawing()
        result = self.graphics(figma, "5:01", "I12:40;3:4")
        self.assertEqual(
            result["files"], {"5:01": "5-01.svg", "I12:40;3:4": "I12-40-3-4.svg"}
        )
        self.assertEqual((result["failures"], figma.limited), ([], ["images"]))
        asked = urlsplit(figma.urls[0])
        self.assertEqual(asked.path, "/v1/images/FILE")
        self.assertEqual(
            parse_qs(asked.query),
            {"ids": ["5:01,I12:40;3:4"], "format": ["svg"], "version": ["7"]},
        )
        self.assertEqual((self.target / "5-01.svg").read_bytes(), SVG)

    def test_nothing_is_fetched_twice(self) -> None:
        self.graphics(drawing(), "5:01")
        figma = drawing()
        self.assertEqual(len(self.graphics(figma, "5:01", "5:02")["files"]), 2)
        self.assertEqual(figma.ids("images"), [["5:02"]])
        # Another format is another file; another version is another picture.
        figma = drawing(body=PNG)
        self.graphics(figma, "5:01", format="png")
        self.assertIn("scale=2", figma.urls[0])
        self.assertEqual(len(list(self.target.glob("5-01.*"))), 2)
        self.compile("8")
        figma = drawing()
        self.graphics(figma, "5:01")
        self.assertEqual(figma.ids("images"), [["5:01"]])

    def test_the_token_goes_only_to_the_api(self) -> None:
        seen = []
        figma = drawing()

        def transport(url, headers, timeout):
            seen.append((urlsplit(url).hostname, "X-Figma-Token" in headers))
            return figma(url, headers, timeout)

        self.graphics(transport, "5:01")
        self.assertEqual(seen, [("api.figma.com", True), ("img.example.com", False)])

    def test_what_is_not_a_drawing_is_a_failure(self) -> None:
        hidden = "".join(f"&#{ord(character)};" for character in TOKEN)
        for body in (
            b"<html><svg></svg></html>", b"", PNG, b"<svg>", b"<svg><g></svg>",
            b'<!DOCTYPE svg [<!ENTITY a "b">]><svg>&a;</svg>',
            f"<svg>{TOKEN}</svg>".encode(), f"<svg>{hidden}</svg>".encode(),
            f"<svg>{TOKEN}</svg>".encode("utf-16"), f"<svg>{TOKEN}</svg>".encode("utf-16-le"),
        ):
            with self.subTest(body=body[:12]):
                result = self.graphics(drawing(body=body), "5:01")
                self.assertEqual((result["files"], len(result["failures"])), ({}, 1))
                self.assertFalse((self.target / "5-01.svg").exists())
        self.graphics(drawing(body=b'\xef\xbb\xbf<?xml version="1.0"?>\n<!-- a --><svg/>'), "5:02")

    def test_a_null_address_and_a_limit_are_reported(self) -> None:
        null = drawing(
            lambda kind, ids: HTTPResponse(
                200, {}, json.dumps({"err": None, "images": dict.fromkeys(ids)}).encode()
            ) if kind == "images" else None
        )
        self.assertIn("no rendered image", self.graphics(null, "5:01")["failures"][0]["reason"])
        limited = drawing(lambda kind, ids: LIMITED if kind == "images" else None)
        self.assertEqual(len(self.graphics(limited, "5:01", "5:02")["failures"]), 2)
        self.assertEqual((len(limited.calls), self.slept), (1, []))

    def test_a_file_of_the_project_is_moved_aside(self) -> None:
        self.target.mkdir()
        (self.target / "5-01.svg").write_text("mine", encoding="utf-8")
        self.graphics(drawing(), "5:01")
        kept = list(self.target.glob("5-01.svg.*.kept"))
        self.assertEqual([path.read_text(encoding="utf-8") for path in kept], ["mine"])

    def test_no_file_of_the_project_is_written_over(self) -> None:
        self.target.mkdir()
        mine = {
            "5-01.svg": "drawn by hand", "5-01.svg.1.kept": "older", ".5-01.svg.new": "waiting",
            GRAPHICS_MANIFEST: '{"owner": "me", "files": {}}', f"{GRAPHICS_MANIFEST}.new": "waiting too",
        }
        for name, text in mine.items():
            (self.target / name).write_text(text, encoding="utf-8")
        self.graphics(drawing(), "5:01")
        left = {path.read_text(encoding="utf-8") for path in self.target.iterdir()}
        self.assertEqual(set(mine.values()) - left, set())
        # A copy of a downloaded file under another name is the user's too.
        (self.target / "5-02.svg").write_bytes(SVG)
        self.graphics(drawing(body=b"<svg/>"), "5:02")
        self.assertIn(SVG, [path.read_bytes() for path in self.target.glob("5-02.svg.*")])

    def test_a_bundle_names_the_version(self) -> None:
        """Evidence collected again since does not move the drawings of a spec."""

        self.collect(FakeFigma(version="8"))
        figma = drawing()
        self.assertEqual(self.graphics(figma, "5:01")["fileVersion"], "7")
        self.assertIn("version=7", figma.urls[0])
        # Compiled again from something else, the old file is still in there.
        path = self.bundle / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        del manifest["propertyAccounting"]
        path.write_text(json.dumps(manifest), encoding="utf-8")
        for self.bundle in (self.bundle, self.output):
            with self.assertRaisesRegex(CollectorError, "not a bundle"):
                self.graphics(drawing(), "5:01")

    def test_one_run_at_a_time(self) -> None:
        def answer(kind, ids):
            if kind == "images":
                with self.assertRaisesRegex(CollectorError, "Another run"):
                    self.graphics(drawing(), "5:02")

        self.graphics(drawing(answer), "5:01")
        self.assertFalse((self.target / "5-02.svg").exists())

    def test_an_error_text_does_not_repeat_the_token(self) -> None:
        spelled = TOKEN.replace("_", "%255F")
        body = json.dumps({"err": f"https://figma.com/?t={spelled}"}).encode()
        result = self.graphics(
            drawing(lambda kind, ids: HTTPResponse(200, {}, body) if kind == "images" else None),
            "5:01",
        )
        self.assertNotIn(spelled, json.dumps(result))
        self.assertEqual(len(result["failures"]), 1)

    def test_a_scale_figma_does_not_take_is_refused(self) -> None:
        for scale in ("0", "nan", "4.1", "big"):
            with self.subTest(scale=scale), self.assertRaises(SystemExit), \
                    contextlib.redirect_stderr(io.StringIO()):
                main([
                    "collect-graphics", "--bundle", "b", "--node-ids", "1:1", "--output", "o",
                    "--scale", scale,
                ])

    def test_the_command(self) -> None:
        for figma, code in (
            (drawing(), 0), (drawing(lambda kind, ids: status(404) if kind == "images" else None), 2),
        ):
            def options(**given):
                return CollectOptions(
                    **given, transport=figma, image_transport=figma, sleep=self.sleep
                )

            output = io.StringIO()
            with mock.patch("exact_design_spec.cli.CollectOptions", options), \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
                returned = main([
                    "collect-graphics", "--bundle", str(self.bundle), "--node-ids", f"5:0{code}",
                    "--output", str(self.target), "--token-file", str(self.token_file),
                ])
            self.assertEqual(returned, code, output.getvalue())
