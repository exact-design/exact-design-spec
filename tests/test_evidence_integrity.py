"""Evidence on disk survives kills, refusals, links and wrong answers.

The collector writes into a directory of someone's project, over many runs, and
each limited request is scarce. These tests pin that it never touches a file it
did not write, never loses or mixes up what it has, and never takes one node,
file or version for another.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import signal
import subprocess
import sys
import unittest
import urllib.request
import urllib.response
from email.message import Message
from pathlib import Path
from unittest import mock

from exact_design_spec.collector import (
    CollectorError,
    HTTPResponse,
    default_transport,
    normalize_node_id,
)
from exact_design_spec.compiler import CanonicalMapper, CompileOptions, DesignCompiler
from exact_design_spec.util import read_json
from figma_fixture import frame_node, text_node, write_rest_input
from test_collect_limits import LIMITED, PNG, TOKEN, CollectCase, FakeFigma, status


IDS = ("1:1", "1:2")
REPOSITORY = Path(__file__).resolve().parents[1]
ESCAPED_TOKEN = TOKEN.replace("_", "\\u005f")


def answer(payload) -> HTTPResponse:
    return HTTPResponse(200, {}, json.dumps(payload).encode("utf-8"))


def nodes(entries: dict, version: str = "7") -> FakeFigma:
    """Figma answering a nodes request with exactly these entries."""

    return FakeFigma(
        lambda kind, ids: answer({"version": version, "nodes": entries})
        if kind == "nodes" else None,
        version=version,
    )


class Killed(BaseException):
    """Stands in for SIGKILL: no handler in the collector may see it."""


class EvidenceCase(CollectCase):
    def assert_manifest_matches_files(self, manifest=None) -> None:
        manifest = manifest or read_json(self.manifest_path)
        for node_id, entry in manifest["perNode"].items():
            for item in filter(None, (entry, entry.get("image"))):
                path = self.output / item["path"]
                with self.subTest(path=item["path"], node=node_id):
                    self.assertEqual(
                        hashlib.sha256(path.read_bytes()).hexdigest(), item["sha256"]
                    )


class LinkTest(EvidenceCase):
    def setUp(self) -> None:
        super().setUp()
        self.collect(FakeFigma(), ("1:1", "2:2"), include_images=True, file_key="A")
        self.mine = self.output / "notes.txt"
        self.mine.write_text("my notes", encoding="utf-8")

    def replace_with_link(self, name: str) -> Path:
        path = self.output / "rest" / name
        path.unlink()
        path.symlink_to(self.mine)
        return path

    def test_cleanup_never_follows_a_link(self) -> None:
        link = self.replace_with_link("nodes/2-2.json")
        image_link = self.replace_with_link("images/2-2.png")
        self.assertTrue(self.collect(FakeFigma(), file_key="B")["complete"])
        self.assertEqual(self.mine.read_text(encoding="utf-8"), "my notes")
        self.assertTrue(link.is_symlink() and image_link.is_symlink())

    def test_cleanup_leaves_a_link_whose_target_has_the_recorded_bytes(self) -> None:
        path = self.output / "rest/nodes/2-2.json"
        self.mine.write_bytes(path.read_bytes())
        self.replace_with_link("nodes/2-2.json")
        self.collect(FakeFigma(), file_key="B")
        self.assertTrue(self.mine.exists())

    def test_a_linked_evidence_directory_is_refused(self) -> None:
        moved = self.output / "my-nodes"
        (self.output / "rest/nodes").rename(moved)
        (self.output / "rest/nodes").symlink_to(moved)
        before, figma = self.evidence(), FakeFigma()
        with self.assertRaisesRegex(CollectorError, "rest/nodes in the output directory is a link"):
            self.collect(figma, file_key="B")
        self.assertEqual((self.evidence(), figma.calls), (before, []))

    def test_a_file_this_tool_did_not_write_is_moved_aside(self) -> None:
        self.output = self.root / "fresh"
        self.manifest_path = self.output / "rest/collection-manifest.json"
        mine = self.output / "rest/nodes/1-1.json"
        mine.parent.mkdir(parents=True)
        mine.write_text("mine", encoding="utf-8")
        (mine.parent / "1-1.json.1.kept").write_text("older", encoding="utf-8")
        self.assertTrue(self.collect(FakeFigma())["complete"])
        kept = sorted(mine.parent.glob("*.kept"))
        self.assertEqual(
            [path.read_text(encoding="utf-8") for path in kept], ["older", "mine"]
        )
        self.assertIn(f"it is now {kept[1].name}", self.err)
        # What the tool wrote itself is replaced without leaving copies behind.
        self.collect(FakeFigma(version="8"))
        self.assertEqual(len(list(mine.parent.iterdir())), 3)

    def test_cleanup_leaves_a_file_that_was_edited(self) -> None:
        edited = self.output / "rest/nodes/2-2.json"
        edited.write_text("my edit", encoding="utf-8")
        self.collect(FakeFigma(), file_key="B")
        self.assertEqual(edited.read_text(encoding="utf-8"), "my edit")
        # The rest of the old evidence, still as recorded, is gone.
        self.assertFalse((self.output / "rest/images/2-2.png").exists())

    def test_cleanup_stays_inside_the_evidence_directories(self) -> None:
        manifest = read_json(self.manifest_path)
        for name in ("notes.txt", "rest/nodes/../../notes.txt", str(self.mine)):
            with self.subTest(name):
                manifest["fileKey"] = "A"
                manifest["perNode"]["2:2"] = {
                    "path": name, "sha256": hashlib.sha256(b"my notes").hexdigest(),
                }
                self.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                self.collect(FakeFigma(), file_key="B")
                self.assertTrue(self.mine.exists())

    def test_new_evidence_replaces_a_link_instead_of_writing_through_it(self) -> None:
        links = [self.replace_with_link(name) for name in ("nodes/1-1.json", "images/1-1.png")]
        manifest = self.collect(FakeFigma(), include_images=True, file_key="B")
        self.assertTrue(manifest["complete"] and manifest["imagesComplete"])
        self.assertEqual(self.mine.read_text(encoding="utf-8"), "my notes")
        self.assertFalse(any(link.is_symlink() for link in links))
        self.assert_manifest_matches_files(manifest)


class OtherFramesTest(EvidenceCase):
    """Asking for other frames must not cost the ones already collected."""

    def limited(self, ids, **options) -> list[str]:
        figma = FakeFigma(**options)
        manifest = self.collect(figma, ids, include_images=True)
        self.assertTrue(manifest["complete"] and manifest["imagesComplete"])
        self.assertEqual(manifest["expectedNodeIds"], sorted(ids))
        self.assertEqual(sorted(manifest["perNode"]), sorted(ids))
        self.assert_manifest_matches_files(manifest)
        return figma.limited

    def test_frames_not_asked_for_are_kept_at_the_same_version(self) -> None:
        self.assertEqual(self.limited(["1:1", "2:2"]), ["nodes", "images"])
        self.assertEqual(self.limited(["3:3"]), ["nodes", "images"])
        self.assertEqual(self.limited(["1:1"]), [])
        self.assertEqual(self.limited(["1:1", "2:2", "3:3"]), [])
        self.assertNotIn("keptNodes", read_json(self.manifest_path))

    def test_only_the_frames_asked_for_are_compiled(self) -> None:
        self.limited(["1:1", "2:2"])
        self.limited(["2:2"])
        screens = CanonicalMapper(self.output).map_screens()
        self.assertEqual(len(screens), 1)

    def test_a_refused_version_drops_nothing(self) -> None:
        """Also when the last run at the old version got none of what it asked for."""

        self.limited(["1:1"])
        limited = lambda kind, ids: LIMITED if kind == "nodes" else None  # noqa: E731
        self.collect(FakeFigma(limited), ["2:2"])
        before = self.evidence()
        self.assertIn("rest/images/1-1.png", before)
        with self.assertRaises(CollectorError):
            self.collect(FakeFigma(limited, version="8"), ["2:2"])
        self.assertEqual(self.evidence(), before)

    def test_a_new_version_drops_them(self) -> None:
        self.limited(["1:1", "2:2"])
        self.limited(["2:2"])
        self.assertEqual(self.limited(["2:2"], version="8"), ["nodes", "images"])
        self.assertFalse((self.output / "rest/nodes/1-1.json").exists())
        self.assertEqual(self.limited(["1:1"], version="8"), ["nodes", "images"])


class NodeIdTest(unittest.TestCase):
    def test_ids_are_read_as_an_address_spells_them(self) -> None:
        for given, expected in (
            ("12-40", "12:40"), ("12:40", "12:40"), ("I1-2;3-4", "I1:2;3:4"),
            ("I1:2;3:4", "I1:2;3:4"),
        ):
            self.assertEqual(normalize_node_id(given), expected)


class OneRunTest(EvidenceCase):
    def test_a_second_run_in_the_same_directory_is_refused(self) -> None:
        refused = []

        def meanwhile(kind, ids):
            if kind == "download":
                with self.assertRaisesRegex(CollectorError, "Another run is writing to"):
                    self.collect(FakeFigma(version="8"))
                refused.append(kind)

        manifest = self.collect(FakeFigma(meanwhile), include_images=True)
        self.assertEqual((refused, manifest["fileVersion"]), (["download"], "7"))
        self.assert_manifest_matches_files(manifest)

    def test_an_answer_too_large_to_compile_is_not_kept_as_good(self) -> None:
        with mock.patch("exact_design_spec.collector.MAX_RAW_RESPONSE_BYTES", 64):
            manifest = self.collect(FakeFigma())
        self.assertFalse(manifest["complete"])
        self.assertIn("larger than", manifest["failures"][0]["reason"])
        # Nor one an older release of this tool did keep.
        self.assertTrue(self.collect(FakeFigma())["complete"])
        with mock.patch("exact_design_spec.collector.MAX_RAW_RESPONSE_BYTES", 64):
            self.assertFalse(self.collect(FakeFigma())["complete"])

    def test_a_directory_that_cannot_be_locked_is_said(self) -> None:
        with mock.patch("exact_design_spec.collector.fcntl.flock", side_effect=OSError(77, "No locks")):
            self.assertTrue(self.collect(FakeFigma())["complete"])
        self.assertIn("cannot be locked (No locks)", self.err)

    def test_evidence_without_a_hash_is_not_compiled(self) -> None:
        manifest = self.collect(FakeFigma())
        del manifest["perNode"]["1:1"]["sha256"]
        self.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "has no sha256"):
            CanonicalMapper(self.output).map_screens()


class InterruptedTest(EvidenceCase):
    def kill_at_second_download(self, version: str) -> None:
        """A real SIGKILL, in a process of its own."""

        script = (
            "import os, signal, sys\n"
            "from pathlib import Path\n"
            "from test_collect_limits import *\n"
            "def hook(kind, ids):\n"
            "    if kind == 'download' and len(figma.ids(kind)) == 2:\n"
            "        os.kill(os.getpid(), signal.SIGKILL)\n"
            "figma = FakeFigma(hook, version=sys.argv[3])\n"
            "FigmaCollector(CollectOptions(file_key='FILE', output_dir=Path(sys.argv[1]),\n"
            "    node_ids=['1:1', '1:2'], transport=figma, image_transport=figma,\n"
            "    token_file=Path(sys.argv[2]), include_images=True)).collect()\n"
        )
        paths = [str(REPOSITORY / "src"), str(REPOSITORY / "tests")]
        result = subprocess.run(
            [sys.executable, "-c", script, str(self.output), str(self.token_file), version],
            env={**os.environ, "PYTHONPATH": os.pathsep.join(paths)},
        )
        self.assertEqual(result.returncode, -signal.SIGKILL)

    def resume(self, version: str) -> FakeFigma:
        figma = FakeFigma(version=version)
        manifest = self.collect(figma, IDS, include_images=True)
        self.assertTrue(manifest["complete"] and manifest["imagesComplete"])
        self.assertEqual(manifest["fileVersion"], version)
        self.assert_manifest_matches_files(manifest)
        return figma

    @unittest.skipUnless(hasattr(signal, "SIGKILL"), "needs SIGKILL")
    def test_a_killed_run_continues_where_it_was(self) -> None:
        for version in ("7", "8"):  # Into an empty directory, then over version 7.
            with self.subTest(version):
                self.kill_at_second_download(version)
                manifest = read_json(self.manifest_path)
                self.assertEqual(manifest["fileVersion"], version)
                self.assertEqual(manifest["collectedNodeIds"], list(IDS))
                self.assertIs(manifest["complete"], False)
                self.assertIs(manifest["imagesComplete"], False)
                self.assertIn("image", manifest["perNode"]["1:1"])
                self.assertNotIn("image", manifest["perNode"]["1:2"])
                self.assert_manifest_matches_files(manifest)

                figma = self.resume(version)
                self.assertEqual(figma.limited, ["images"])
                self.assertEqual(figma.ids("images"), [["1:2"]])

    def collect_killed_before_change(self, number: int) -> bool:
        """Run version 8, dying right before its n-th change on disk."""

        changes = []

        def counted(real, changes_disk=lambda *args, **kwargs: True):
            def call(*args, **kwargs):
                if changes_disk(*args, **kwargs):
                    changes.append(real)
                    if len(changes) == number:
                        raise Killed
                return real(*args, **kwargs)

            return call

        def writes(path, mode="r", *args, **kwargs):
            return "r" not in mode

        with mock.patch.object(Path, "open", counted(Path.open, writes)), mock.patch.object(
            Path, "unlink", counted(Path.unlink)
        ), mock.patch.object(os, "replace", counted(os.replace)):
            try:
                self.collect(FakeFigma(version="8"), IDS, include_images=True)
            except Killed:
                return True
        return False

    def test_a_kill_at_any_moment_leaves_usable_evidence(self) -> None:
        for earlier in (False, True):
            for number in range(1, 100):
                killed = False
                with self.subTest(earlier_version=earlier, change=number):
                    self.output = self.root / f"run-{earlier}-{number}"
                    self.manifest_path = self.output / "rest/collection-manifest.json"
                    if earlier:
                        self.collect(
                            FakeFigma(version="7"), (*IDS, "1:3"), include_images=True
                        )
                    killed = self.collect_killed_before_change(number)
                    replaced = not earlier and self.manifest_path.exists()
                    if earlier:
                        manifest = read_json(self.manifest_path)
                        replaced = manifest["fileVersion"] == "8"
                        if not replaced:
                            self.assertIs(manifest["complete"], True)
                            self.assertIs(manifest["imagesComplete"], True)
                            self.assert_manifest_matches_files(manifest)
                    figma = self.resume("8")
                    if replaced:
                        # What arrived is never asked for a second time.
                        self.assertEqual(figma.ids("nodes"), [])
                if not killed:
                    break
            self.assertTrue(10 < number < 99, number)

    def test_a_manifest_that_was_cut_off_is_not_fatal(self) -> None:
        self.collect(FakeFigma())
        for content in (b'{"fileName": "\xea\xb0', b'{"fileKey": "FI', b"[]"):
            with self.subTest(content):
                self.manifest_path.write_bytes(content)
                self.assertTrue(self.collect(FakeFigma())["complete"])


class NewVersionTest(EvidenceCase):
    def setUp(self) -> None:
        super().setUp()
        self.collect(FakeFigma(version="7"), IDS, include_images=True)
        self.before = self.evidence()

    def test_a_refused_version_leaves_the_old_evidence_whole(self) -> None:
        wrong_version = answer({"version": "9", "nodes": {"1:1": None}})
        for label, response in (
            ("403", status(403)), ("500", status(500)), ("no node", wrong_version),
            ("not JSON", HTTPResponse(200, {}, b"<html>")),
            ("token", HTTPResponse(200, {}, TOKEN.encode())),
            ("error text", answer({"err": f"no \x1b[2J {TOKEN}"})),
        ):
            with self.subTest(label):
                figma = FakeFigma(
                    lambda kind, ids: response if kind == "nodes" else None, version="8"
                )
                with self.assertRaises(CollectorError) as raised:
                    self.collect(figma, IDS, include_images=True)
                self.assertIn("1:1: ", str(raised.exception))
                self.assertIn("(file FILE, version 7) is unchanged", str(raised.exception))
                self.assertNotIn(TOKEN, str(raised.exception))
                self.assertNotIn("\x1b", str(raised.exception))
                self.assertEqual(self.evidence(), self.before)
                self.assertEqual(figma.ids("images"), [])

    def test_the_command_line_says_so_and_exits_1(self) -> None:
        figma = FakeFigma(
            lambda kind, ids: status(403) if kind == "nodes" else None, version="8"
        )
        self.assertEqual(self.cli(figma, "--node-ids", "1:1"), 1)
        self.assertIn("Nothing was collected (1:1: HTTP 403). The evidence", self.err)

    def test_the_first_accepted_node_replaces_the_old_version(self) -> None:
        figma = FakeFigma(version="8")
        figma.missing = {"1:2"}
        manifest = self.collect(figma, IDS)
        self.assertEqual(manifest["fileVersion"], "8")
        self.assertEqual(manifest["collectedNodeIds"], ["1:1"])
        self.assert_manifest_matches_files(manifest)
        # The answer "null" for 1:2 is kept as received; nothing of version 7 is.
        self.assertFalse(set(self.before.values()) & {
            body for name, body in self.evidence().items() if name != ".gitignore"
        })

    def test_a_failed_first_run_does_not_shield_anything(self) -> None:
        # There is no evidence to protect, so the newer failure is recorded.
        self.output = self.root / "fresh"
        self.manifest_path = self.output / "rest/collection-manifest.json"
        for version in ("7", "8"):
            refused = FakeFigma(
                lambda kind, ids: status(403) if kind == "nodes" else None, version=version
            )
            self.assertFalse(self.collect(refused)["complete"])
            self.assertEqual(read_json(self.manifest_path)["fileVersion"], version)


class ImageRecordTest(EvidenceCase):
    def test_images_complete_means_every_requested_node(self) -> None:
        partly = FakeFigma()
        partly.missing = {"1:2"}
        nothing = FakeFigma(lambda kind, ids: status(404) if kind == "nodes" else None)
        for figma, ids in ((nothing, ["9:1"]), (partly, IDS)):
            with self.subTest(ids):
                manifest = self.collect(figma, ids, include_images=True)
                self.assertIs(manifest["imagesComplete"], False)
                self.assertEqual(manifest["imageFailures"], [])
        self.assertTrue(
            self.collect(FakeFigma(), IDS, include_images=True)["imagesComplete"]
        )

    def test_a_run_without_images_does_not_forget_them(self) -> None:
        first = self.collect(FakeFigma(), IDS, include_images=True)
        middle = self.collect(FakeFigma(), IDS)
        self.assertEqual(middle["perNode"], first["perNode"])
        self.assertNotIn("imagesComplete", middle)
        figma = FakeFigma()
        self.assertEqual(self.collect(figma, IDS, include_images=True), first)
        self.assertEqual([kind for kind, _ in figma.calls], ["meta"])

    def test_only_a_verified_image_is_remembered(self) -> None:
        self.collect(FakeFigma(), IDS, include_images=True)
        (self.output / "rest/images/1-2.png").write_bytes(PNG + b"x")
        manifest = self.collect(FakeFigma(), IDS)
        self.assertIn("image", manifest["perNode"]["1:1"])
        self.assertNotIn("image", manifest["perNode"]["1:2"])

    def test_an_odd_image_address_fails_only_that_image(self) -> None:
        good = "https://img.example.com/b"
        for index, odd in enumerate(
            ({"not": "an address"}, 7, "https://[", "http://img.example.com/a")
        ):
            with self.subTest(odd):
                self.output = self.root / f"run-{index}"
                figma = FakeFigma(
                    lambda kind, ids: answer({"images": {"1:1": odd, "1:2": good}})
                    if kind == "images" else None
                )
                manifest = self.collect(figma, IDS, include_images=True)
                self.assertEqual([item["id"] for item in manifest["imageFailures"]], ["1:1"])
                self.assertEqual(len(figma.ids("download")), 1)


class WrongNodeTest(EvidenceCase):
    BAD = (
        {"document": frame_node("9:9")},
        {"document": {"type": "FRAME"}},
        {"document": "1:1"},
        {"document": None},
        {},
        [],
        "1:1",
    )

    def test_only_the_requested_node_is_accepted(self) -> None:
        for bad in self.BAD:
            for ids in (["1:1"], ["1:1", "1:2"]):
                with self.subTest(bad=bad, ids=ids):
                    entries = {"1:1": bad, "1:2": {"document": frame_node("1:2")}}
                    manifest = self.collect(nodes(entries), ids)
                    self.assertFalse(manifest["complete"])
                    self.assertEqual(manifest["collectedNodeIds"], ids[1:])
                    self.assertEqual([item["id"] for item in manifest["failures"]], ["1:1"])
                    self.assertIn("node 1:1 ", manifest["failures"][0]["reason"])

    def test_a_cached_wrong_node_is_fetched_again(self) -> None:
        for bad in self.BAD:
            with self.subTest(bad):
                self.collect(FakeFigma())
                # As an earlier release stored and accepted it.
                body = json.dumps({"version": "7", "nodes": {"1:1": bad}}).encode()
                manifest = read_json(self.manifest_path)
                entry = manifest["perNode"]["1:1"]
                (self.output / entry["path"]).write_bytes(body)
                entry["sha256"] = hashlib.sha256(body).hexdigest()
                self.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                figma = FakeFigma()
                self.assertTrue(self.collect(figma)["complete"])
                self.assertEqual(figma.ids("nodes"), [["1:1"]])

    def test_compile_refuses_evidence_of_another_node(self) -> None:
        rest_input = write_rest_input(self.root, {"1:1": frame_node("9:9")})
        with self.assertRaisesRegex(ValueError, "holds node '9:9', not 1:1"):
            DesignCompiler(
                CompileOptions("x", None, self.root / "bundle", rest_input=rest_input)
            ).compile()


class SameBytesTest(EvidenceCase):
    """Compile uses the bytes it hashed, whatever happens to the file meanwhile."""

    def compile_while(self, path: Path, swap) -> dict:
        """Compile, running `swap` after the first time `path` was opened."""

        opened = []
        real = Path.open

        def watched(target, *args, **kwargs):
            if target == path:
                opened.append(target)
                if len(opened) == 2:
                    with mock.patch.object(Path, "open", real):
                        swap()
            return real(target, *args, **kwargs)

        bundle = self.root / "bundle"
        with mock.patch.object(Path, "open", watched):
            DesignCompiler(
                CompileOptions("x", None, bundle, rest_input=self.output)
            ).compile()
        return read_json(bundle / "screens" / "1-1.json")

    def test_a_node_collected_again_is_not_mixed_in(self) -> None:
        def collect(name: str) -> dict:
            document = frame_node("1:1", name=name, children=[text_node("1:2", name)])
            return self.collect(nodes({"1:1": {"document": document}}), file_key=name)

        recorded = collect("A")["perNode"]["1:1"]["sha256"]
        screen = self.compile_while(
            self.output / "rest/nodes/1-1.json", lambda: collect("B")
        )
        self.assertEqual(screen["canonicalEvidence"]["fileKey"], "A")
        self.assertEqual(screen["canonicalEvidence"]["sha256"], recorded)
        self.assertEqual((screen["name"], screen["copy"][0]["value"]), ("A", "A"))

    def test_a_render_that_changes_is_not_used_as_the_reference(self) -> None:
        self.collect(FakeFigma(), include_images=True)
        image = self.output / "rest/images/1-1.png"
        with self.assertRaisesRegex(ValueError, "changed while compiling"):
            self.compile_while(image, lambda: image.write_bytes(PNG + b"other"))


class TokenReflectionTest(EvidenceCase):
    def addresses(self) -> list[str]:
        percent = "".join(f"%{ord(character):02x}" for character in TOKEN)
        return [
            f"https://img.example.com/?t={value}"
            for value in (TOKEN, TOKEN.replace("_", "%5F"), percent, percent.replace("%", "%25"))
        ]

    def assert_refused(self, manifest: dict) -> None:
        self.assertIs(manifest["imagesComplete"], False)
        reason = manifest["imageFailures"][0]["reason"]
        self.assertIn("contains the Figma token", reason)
        self.assertNotIn(TOKEN.encode(), b"".join(self.evidence().values()))

    def test_an_image_address_with_the_token_is_not_requested(self) -> None:
        for address in self.addresses():
            with self.subTest(address):
                figma = FakeFigma(
                    lambda kind, ids: answer({"images": {"1:1": address}})
                    if kind == "images" else None
                )
                self.assert_refused(self.collect(figma, include_images=True))
                self.assertEqual(figma.ids("download"), [])

    def redirecting(self, target: str):
        """The real transport, on a fake connection that redirects once."""

        asked: list[str] = []

        def https_open(handler, request):
            asked.append(request.full_url)
            headers = Message()
            first = len(asked) == 1
            if first:
                headers["Location"] = target
            response = urllib.response.addinfourl(
                io.BytesIO(b"" if first else PNG), headers, request.full_url,
                302 if first else 200,
            )
            response.msg = "answer"
            return response

        return asked, mock.patch.object(urllib.request.HTTPSHandler, "https_open", https_open)

    def test_a_redirect_to_an_address_with_the_token_is_not_followed(self) -> None:
        for address in self.addresses():
            with self.subTest(address):
                asked, connection = self.redirecting(address)
                with connection:
                    manifest = self.collect(
                        FakeFigma(), include_images=True, image_transport=None
                    )
                self.assert_refused(manifest)
                self.assertEqual(asked, ["https://img.example.com/1:1"])

    def test_an_ordinary_redirect_is_followed(self) -> None:
        asked, connection = self.redirecting("https://cdn.example.com/1")
        with connection:
            manifest = self.collect(FakeFigma(), include_images=True, image_transport=None)
        self.assertTrue(manifest["imagesComplete"])
        self.assertEqual(asked[1:], ["https://cdn.example.com/1"])

    def test_an_api_redirect_with_the_token_is_not_followed(self) -> None:
        asked, connection = self.redirecting(f"https://api.figma.com/?t={TOKEN}")
        with connection, self.assertRaises(CollectorError) as raised:
            self.collect(FakeFigma(), transport=None)
        self.assertNotIn(TOKEN, str(raised.exception))
        self.assertEqual(len(asked), 1)

    def bodies(self) -> list[bytes]:
        document = json.dumps(frame_node("1:1", name="NAME"))
        other = json.dumps({"document": frame_node("1:2")})
        everywhere = "".join(f"\\u{ord(character):04X}" for character in TOKEN)
        return [
            ('{"version": "7", "nodes": {"1:1": {"document": %s}, "1:2": %s}}' % pair).encode()
            for pair in (
                (document.replace("NAME", ESCAPED_TOKEN), other),
                (document.replace("NAME", f"a {everywhere} b"), other),
                (document.replace('"NAME"', f'"NAME", "{ESCAPED_TOKEN}": 1'), other),
                # A parser keeps only the last of two equal keys.
                (document.replace('"NAME"', f'"{ESCAPED_TOKEN}", "name": "ok"'), other),
            )
        ]

    def test_a_token_spelled_with_json_escapes_is_found(self) -> None:
        for body in self.bodies():
            with self.subTest(body):
                figma = FakeFigma(
                    lambda kind, ids: HTTPResponse(200, {}, body) if kind == "nodes" else None
                )
                for ids in (["1:1"], ["1:1", "1:2"]):
                    manifest = self.collect(figma, ids)
                    self.assertEqual(manifest["collectedNodeIds"], ids[1:])
                    self.assertIn(
                        "contains the Figma token", manifest["failures"][0]["reason"]
                    )
                    self.assertNotIn("rest/nodes/1-1.json", self.evidence())

    def test_a_token_escaped_another_way_or_twice_is_found(self) -> None:
        body = json.dumps({"nodes": {"1:1": {"document": frame_node("1:1", name="NAME")}}})
        for spelled in (
            ESCAPED_TOKEN.replace("\\u", "\\\\u"), TOKEN.replace("_", "%5F"),
            TOKEN.replace("_", "%255f"), TOKEN.replace("_", "&#95;"),
            TOKEN.replace("_", "&#x5f;"), TOKEN.replace("_", "&lowbar;"),
        ):
            with self.subTest(spelled):
                figma = FakeFigma(
                    lambda kind, ids: HTTPResponse(200, {}, body.replace("NAME", spelled).encode())
                    if kind == "nodes" else None
                )
                self.assertIn(
                    "contains the Figma token", self.collect(figma)["failures"][0]["reason"]
                )
                self.assertNotIn("rest/nodes/1-1.json", self.evidence())

    def test_a_redirect_to_another_version_is_not_followed(self) -> None:
        asked, connection = self.redirecting(
            "https://api.figma.com/v1/files/FILE/nodes?ids=1:1&version=8"
        )
        with connection, self.assertRaisesRegex(CollectorError, "another file version"):
            default_transport(
                "https://api.figma.com/v1/files/FILE/nodes?ids=1:1&version=7", {}, 1
            )
        self.assertEqual(len(asked), 1)

    def test_cached_evidence_with_an_escaped_token_is_replaced(self) -> None:
        self.collect(FakeFigma())
        body = self.bodies()[0]
        manifest = read_json(self.manifest_path)
        entry = manifest["perNode"]["1:1"]
        path = self.output / entry["path"]
        for refetch, kept in ((FakeFigma(), True), (FakeFigma(
            lambda kind, ids: status(403) if kind == "nodes" else None
        ), False)):
            with self.subTest(kept=kept):
                path.write_bytes(body)
                entry["sha256"] = hashlib.sha256(body).hexdigest()
                self.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                self.assertIs(self.collect(refetch)["complete"], kept)
                self.assertEqual(refetch.ids("nodes"), [["1:1"]])
                self.assertIs(path.exists(), kept)

    def test_a_network_error_does_not_quote_the_token(self) -> None:
        for kind in ("meta", "nodes", "images", "download"):
            with self.subTest(kind):
                figma = FakeFigma(
                    lambda called, ids: OSError(f"refused {TOKEN}") if called == kind else None
                )
                code = self.cli(figma, "--node-ids", "1:1", "--include-images")
                self.assertNotEqual(code, 0)  # cli() checks stdout and stderr.
                self.assertNotIn(TOKEN.encode(), b"".join(self.evidence().values()))


if __name__ == "__main__":
    unittest.main()
