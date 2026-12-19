"""Collecting from a file whose plan allows only a few requests a month.

A free-plan file answered one `collect` with `Retry-After: 398058`, and the
collector slept for it, silently. These tests pin what it does instead: never
wait longer than a cap, stop asking once the limit is reached, keep what
arrived, and need as few limited requests as possible in the first place.
"""

from __future__ import annotations

import base64
import contextlib
import functools
import hashlib
import http.client
import io
import json
import re
import socket
import tempfile
import time
import unittest
import urllib.error
from email.utils import formatdate
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from exact_spec.cli import main
from exact_spec.collector import (
    MAX_TOTAL_WAIT_SECONDS,
    MAX_URL_LENGTH,
    RATE_LIMIT_DOCS_URL,
    CollectOptions,
    CollectorError,
    FigmaCollector,
    HTTPResponse,
    _human_duration,
)
from exact_spec.util import read_json, sha256_file
from figma_fixture import PNG_BASE64, frame_node, text_node


TOKEN = "figd_test_token"
CAP = 60.0
PNG = base64.b64decode(PNG_BASE64)
# As Figma sent them for a Starter file.
STARTER_LIMIT = {
    "Retry-After": "398058",
    "X-Figma-Plan-Tier": "starter",
    "X-Figma-Rate-Limit-Type": "high",
}
LIMITED = HTTPResponse(429, STARTER_LIMIT, b'{"status":429,"err":"Rate limit exceeded"}')
PEOPLE = {
    "creator": {"id": "1", "handle": "Alex Kim", "email": "alex@example.com"},
    "last_touched_by": {"id": "2", "handle": "Sam Lee", "email": "sam@example.com"},
}


def status(code: int, **headers: str) -> HTTPResponse:
    return HTTPResponse(
        code, {key.replace("_", "-"): value for key, value in headers.items()}, b"{}"
    )


class FakeFigma:
    """The endpoints `collect` uses. `answer(kind, ids)` may override a call."""

    def __init__(self, answer=None, version: str = "7"):
        self.answer = answer or (lambda kind, ids: None)
        self.version = version
        self.calls: list[tuple[str, list[str]]] = []
        self.urls: list[str] = []
        self.bodies: list[bytes] = []
        self.missing: set[str] = set()

    def __call__(self, url, headers, timeout) -> HTTPResponse:
        parsed = urlsplit(url)
        ids = parse_qs(parsed.query).get("ids", [""])[0]
        ids = ids.split(",") if ids else []
        if parsed.hostname != "api.figma.com":
            kind = "download"
        elif parsed.path.startswith("/v1/images/"):
            kind = "images"
        else:
            kind = {"nodes": "nodes", "meta": "meta"}.get(
                parsed.path.rsplit("/", 1)[1], "file"
            )
        self.calls.append((kind, ids))
        self.urls.append(url)
        given = self.answer(kind, ids)
        if isinstance(given, Exception):
            raise given
        if given is not None:
            return given
        return HTTPResponse(200, {}, self._default(kind, ids))

    def _default(self, kind: str, ids: list[str]) -> bytes:
        if kind == "download":
            return PNG
        if kind == "meta":
            payload = {
                "file": {
                    "name": "Shop", "version": self.version, "editorType": "figma",
                    "last_touched_at": "2026-01-02T03:04:05Z",
                    "link_access": "view", **PEOPLE,
                }
            }
        elif kind == "file":
            payload = {"name": "Shop", "version": self.version, "document": {}}
        elif kind == "images":
            payload = {
                "err": None,
                "images": {item: f"https://img.example.com/{item}" for item in ids},
            }
        else:
            body = self.nodes_body(ids)
            self.bodies.append(body)
            return body
        return json.dumps(payload).encode("utf-8")

    def nodes_body(self, ids: list[str]) -> bytes:
        """Spelled the way Python would not: spaces, 1.0e1, escapes."""

        def node(item: str) -> str:
            if item in self.missing:
                return "null"
            document = frame_node(item, children=[text_node(f"{item}9", "가격 \u00a0")])
            text = json.dumps(document, ensure_ascii=False)
            return '{ "document" : %s, "note":"\\u00e9", "x": 1.0e1 }' % text

        nodes = " , ".join(f'"{item}" : {node(item)}' for item in ids)
        return (
            '{ "name":"Shop", "version":"%s", "scale": 2.50, "nodes" : { %s } }\n'
            % (self.version, nodes)
        ).encode("utf-8")

    def ids(self, kind: str) -> list[list[str]]:
        return [ids for called, ids in self.calls if called == kind]

    @property
    def limited(self) -> list[str]:
        """Calls that count against a plan's small budget (Tier 1)."""

        return [kind for kind, _ in self.calls if kind in {"file", "nodes", "images"}]


class CollectCase(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.output = self.root / "evidence"
        self.manifest_path = self.output / "rest" / "collection-manifest.json"
        self.token_file = self.root / "token"
        self.token_file.write_text(TOKEN, encoding="utf-8")
        self.slept: list[float] = []
        self.cap = CAP

    def sleep(self, seconds: float) -> None:
        self.assertLessEqual(seconds, self.cap, "slept longer than the cap")
        self.assertGreaterEqual(seconds, 0)
        self.slept.append(seconds)

    def collect(self, figma: FakeFigma, node_ids=("1:1",), **options):
        """Run the collector; returns the manifest and leaves stderr in `self.err`."""

        errors = io.StringIO()
        try:
            with contextlib.redirect_stderr(errors):
                return FigmaCollector(
                    CollectOptions(
                        **{
                            "file_key": "FILE", "output_dir": self.output,
                            "node_ids": list(node_ids), "transport": figma,
                            "image_transport": figma, "token_file": self.token_file,
                            "sleep": self.sleep, **options,
                        }
                    )
                ).collect()
        finally:
            self.err = errors.getvalue()
            self.assertNotIn(TOKEN, self.err)

    def cli(self, figma: FakeFigma, *arguments: str) -> int:
        output, errors = io.StringIO(), io.StringIO()
        options = functools.partial(
            CollectOptions, transport=figma, image_transport=figma, sleep=self.sleep
        )
        with mock.patch("exact_spec.cli.CollectOptions", options), contextlib.redirect_stdout(
            output
        ), contextlib.redirect_stderr(errors):
            code = main(
                [
                    "collect", "--file-key", "FILE", "--output", str(self.output),
                    "--token-file", str(self.token_file), *arguments,
                ]
            )
        self.out, self.err = output.getvalue(), errors.getvalue()
        self.assertNotIn(TOKEN, self.out + self.err)
        return code

    def evidence(self) -> dict[str, bytes]:
        return {
            str(path.relative_to(self.output)): path.read_bytes()
            for path in sorted(self.output.rglob("*"))
            # The lock is an empty file that says nothing about the evidence.
            if path.is_file() and path.name != ".collect.lock"
        }


def once(response, kind: str = "nodes"):
    """Answer the first `kind` call with `response`, then behave."""

    pending = [response]
    return lambda called, ids: pending.pop() if called == kind and pending else None


class BoundedWaitTest(CollectCase):
    def test_a_wait_within_the_cap_is_slept_and_announced(self) -> None:
        manifest = self.collect(FakeFigma(once(status(429, Retry_After="30"))))
        self.assertTrue(manifest["complete"])
        self.assertEqual(self.slept, [30.0])
        self.assertEqual(
            self.err,
            "waiting 30 seconds before trying again: HTTP 429 from api.figma.com "
            "(attempt 1 of 5)\n",
        )

    def test_the_cap_itself_is_still_slept(self) -> None:
        self.collect(FakeFigma(once(status(429, Retry_After="60"))))
        self.assertEqual(self.slept, [60.0])

    def test_a_short_wait_is_silent(self) -> None:
        self.collect(FakeFigma(once(status(503, Retry_After="4.9"))))
        self.assertEqual((self.slept, self.err), ([4.9], ""))

    def test_backoff_is_announced_and_capped_too(self) -> None:
        down = FakeFigma(lambda kind, ids: status(500) if kind == "nodes" else None)
        manifest = self.collect(down)
        self.assertFalse(manifest["complete"])
        self.assertEqual(self.slept, [1.0, 2.0, 4.0, 8.0])
        self.assertEqual(self.err.count("\n"), 1)
        self.assertIn("waiting 8 seconds", self.err)

        self.slept.clear()
        self.cap = 3.0
        self.collect(down, max_wait_seconds=3.0)
        self.assertEqual(self.slept, [1.0, 2.0])

    def test_backoff_after_a_network_error_is_capped_too(self) -> None:
        self.cap = 10.0
        figma = FakeFigma(
            lambda kind, ids: ConnectionResetError("reset") if kind == "nodes" else None
        )
        manifest = self.collect(figma, max_wait_seconds=10.0, backoff_factor=10.0)
        self.assertEqual(self.slept, [1.0, 10.0])
        self.assertIn("the request failed", self.err)
        self.assertIn("reset", manifest["failures"][0]["reason"])

    def test_a_cut_off_answer_is_retried_not_a_crash(self) -> None:
        manifest = self.collect(FakeFigma(once(http.client.IncompleteRead(b"{"))))
        self.assertTrue(manifest["complete"])

    def test_retry_after_as_a_date(self) -> None:
        soon = formatdate(time.time() + 20, usegmt=True)
        self.assertTrue(
            self.collect(FakeFigma(once(status(429, Retry_After=soon))))["complete"]
        )
        self.assertEqual(len(self.slept), 1)
        self.assertTrue(15 < self.slept[0] <= 20, self.slept)

        self.slept.clear()
        far = formatdate(time.time() + 398058 + 5, usegmt=True)
        manifest = self.collect(
            FakeFigma(once(status(429, Retry_After=far))), ["2:1"]
        )
        self.assertFalse(manifest["complete"])
        self.assertEqual(self.slept, [])
        self.assertIn("about 4 days 14 hours", self.err)

    def test_an_unusable_retry_after_falls_back_to_the_normal_backoff(self) -> None:
        past = formatdate(time.time() - 500, usegmt=True)
        for index, value in enumerate(
            ("-5", "nan", "inf", "Infinity", "-inf", "", "soon", "0", past,
             "Wed, 99 Foo 2026 00:00:00 GMT")
        ):
            with self.subTest(value):
                self.slept.clear()
                manifest = self.collect(
                    FakeFigma(once(status(429, Retry_After=value))), [f"{index}:1"]
                )
                self.assertTrue(manifest["complete"])
                self.assertEqual(self.slept, [1.0])

    def test_an_absurdly_long_number_is_not_slept(self) -> None:
        manifest = self.collect(FakeFigma(once(status(429, Retry_After="9" * 400))))
        self.assertFalse(manifest["complete"])
        self.assertEqual(self.slept, [])
        self.assertIn("more than a year", self.err)

    def test_max_wait_on_the_command_line(self) -> None:
        limited = FakeFigma(once(status(429, Retry_After="90")))
        self.assertEqual(self.cli(limited, "--node-ids", "1:1"), 2)
        self.assertEqual(self.slept, [])
        self.cap = 90.0
        limited = FakeFigma(once(status(429, Retry_After="90")))
        self.assertEqual(
            self.cli(limited, "--node-ids", "1:1", "--max-wait", "90"), 0
        )
        self.assertEqual(self.slept, [90.0])

    def test_max_wait_must_be_a_real_number_of_seconds(self) -> None:
        for value in ("inf", "nan", "-1", "soon"):
            with self.subTest(value), self.assertRaises(SystemExit) as raised:
                self.cli(FakeFigma(), "--node-ids", "1:1", "--max-wait", value)
            self.assertEqual(raised.exception.code, 2)

    def test_durations_read_like_a_person_wrote_them(self) -> None:
        for seconds, text in (
            (1, "1 second"), (45, "45 seconds"), (59.5, "about 1 minute"),
            (90, "about 1 minute 30 seconds"), (3600, "about 1 hour"),
            (86400 + 59, "about 1 day"), (398058, "about 4 days 14 hours"),
        ):
            with self.subTest(seconds):
                self.assertEqual(_human_duration(seconds), text)


class LimitReachedTest(CollectCase):
    def limit(self, kind: str = "nodes", response: HTTPResponse = LIMITED):
        return lambda called, ids: response if called == kind else None

    def test_the_run_stops_at_once_and_says_why(self) -> None:
        figma = FakeFigma(self.limit())
        code = self.cli(figma, "--node-ids", "1:1,1:2", "--include-images")
        self.assertEqual(code, 2)
        self.assertEqual(self.slept, [])
        # One try. No retry, no split, no images.
        self.assertEqual(figma.limited, ["nodes"])
        for text in (
            "Figma's API limit was reached",
            "plan: starter", "limit type: high",
            "retry in about 4 days 14 hours",
            "is kept", "the same command again", "only for what is missing",
            RATE_LIMIT_DOCS_URL,
        ):
            with self.subTest(text):
                self.assertIn(text, self.err)
        self.assertEqual(self.err.count("API limit was reached"), 1)
        self.assertNotIn("pgrade", self.err)
        manifest = read_json(self.manifest_path)
        self.assertEqual(
            [item["id"] for item in manifest["failures"]], ["1:1", "1:2"]
        )
        self.assertIn("about 4 days 14 hours", manifest["failures"][0]["reason"])

    def test_headers_are_optional(self) -> None:
        self.collect(FakeFigma(self.limit(response=status(429, Retry_After="7200"))))
        self.assertIn("limit was reached; Figma says to retry in about 2 hours", self.err)

    def test_a_limit_that_outlasts_the_retries_ends_the_run_too(self) -> None:
        figma = FakeFigma(self.limit(response=status(429)))
        self.collect(figma, include_images=True)
        self.assertEqual(figma.limited, ["nodes"] * 5)
        self.assertIn("Figma did not say when to retry", self.err)

    def test_what_arrived_before_the_limit_is_kept(self) -> None:
        ids = [f"{index}:1" for index in range(1000, 1400)]
        calls = []

        def answer(kind, asked):
            if kind == "nodes":
                calls.append(asked)
                return LIMITED if len(calls) == 2 else None
            return None

        figma = FakeFigma(answer)
        manifest = self.collect(figma, ids, include_images=True)
        self.assertEqual(figma.limited, ["nodes", "nodes"])
        self.assertEqual(manifest["collectedNodeIds"], calls[0])
        self.assertEqual(
            [item["id"] for item in manifest["failures"]], ids[len(calls[0]):]
        )
        self.assertFalse(manifest["imagesComplete"])
        self.assertEqual(len(manifest["imageFailures"]), len(calls[0]))
        for item in manifest["imageFailures"]:
            self.assertIn("API limit was reached", item["reason"])

        again = FakeFigma()
        manifest = self.collect(again, ids)
        self.assertTrue(manifest["complete"])
        asked = [item for batch in again.ids("nodes") for item in batch]
        self.assertEqual(asked, ids[len(calls[0]):])

    def test_a_limit_on_images_keeps_the_nodes(self) -> None:
        figma = FakeFigma(self.limit("images"))
        code = self.cli(figma, "--node-ids", "1:1,1:2", "--include-images")
        self.assertEqual(code, 2)
        self.assertEqual(figma.limited, ["nodes", "images"])
        manifest = read_json(self.manifest_path)
        self.assertTrue(manifest["complete"])
        self.assertFalse(manifest["imagesComplete"])
        self.assertIn("about 4 days 14 hours", manifest["imageFailures"][0]["reason"])
        self.assertIn("about 4 days 14 hours", self.err)

    def test_a_limited_version_lookup_leaves_everything_alone(self) -> None:
        self.assertEqual(self.cli(FakeFigma(), "--node-ids", "1:1"), 0)
        before = self.evidence()

        def no_scope(kind, ids):
            return {"meta": status(403), "file": LIMITED}.get(kind)

        for answer, limited in ((self.limit("meta"), []), (no_scope, ["file"])):
            with self.subTest(limited):
                figma = FakeFigma(answer)
                self.assertEqual(self.cli(figma, "--node-ids", "1:1,1:2"), 1)
                self.assertEqual(figma.limited, limited)
                self.assertIn("about 4 days 14 hours", self.err)
                self.assertIn(RATE_LIMIT_DOCS_URL, self.err)
                self.assertEqual(self.evidence(), before)
        self.assertEqual(self.slept, [])

    def test_a_limit_right_after_a_version_change_keeps_the_old_evidence(self) -> None:
        self.cli(FakeFigma(version="7"), "--node-ids", "1:1", "--include-images")
        before = self.evidence()
        code = self.cli(FakeFigma(self.limit(), version="8"), "--node-ids", "1:1")
        self.assertEqual(code, 1)
        self.assertEqual(self.evidence(), before)
        self.assertIn("about 4 days 14 hours", self.err)
        self.assertIn("(file FILE, version 7) is unchanged", self.err)

    def test_the_upgrade_link_is_printed_only_when_it_is_figmas(self) -> None:
        good = "https://www.figma.com/pricing?from=api&plan=a"
        for link, shown in (
            (good, True),
            ("http://www.figma.com/pricing", False),
            ("https://figma.com.example.com/", False),
            ("https://notfigma.com/", False),
            ("https://www.figma.com@example.com/", False),
            ("https://www.figma.com/\x1b[2J", False),
            (f"https://www.figma.com/?t={TOKEN}", False),
            ("javascript:alert(1)", False),
        ):
            with self.subTest(link):
                headers = {**STARTER_LIMIT, "X-Figma-Upgrade-Link": link}
                self.collect(FakeFigma(self.limit(response=HTTPResponse(429, headers, b""))))
                self.assertEqual(link in self.err, shown)
                self.assertEqual("pgrade" in self.err, shown)
                self.assertNotIn("\x1b", self.err)

    def test_odd_headers_never_reach_the_terminal_or_the_manifest(self) -> None:
        for value in (TOKEN, "a\x1b[2Jb", "x" * 500, "two words"):
            with self.subTest(value[:20]):
                headers = {**STARTER_LIMIT, "X-Figma-Plan-Tier": value}
                self.collect(FakeFigma(self.limit(response=HTTPResponse(429, headers, b""))))
                self.assertIn("about 4 days 14 hours", self.err)
                for text in (self.err, self.manifest_path.read_text(encoding="utf-8")):
                    self.assertNotIn(value, text)

    def test_a_limited_image_host_is_not_figmas_limit(self) -> None:
        figma = FakeFigma(self.limit("download"))
        manifest = self.collect(figma, ["1:1", "1:2"], include_images=True)
        self.assertEqual(len(figma.ids("download")), 2)
        self.assertEqual(manifest["imageFailures"][0]["reason"], "HTTP 429")
        self.assertEqual((self.slept, self.err), ([], ""))


class TotalWaitTest(CollectCase):
    """Waits that are each short enough must not add up to an endless run."""

    def down(self, *kinds: str, response: HTTPResponse = status(503, Retry_After="60")):
        return FakeFigma(lambda kind, ids: response if kind in kinds else None)

    def assert_stopped(self) -> None:
        self.assertEqual(self.err.count("5 minutes of waiting in total"), 1)
        for text in ("HTTP 503 from", "(about 1 minute)", "is kept", "the same command again"):
            self.assertIn(text, self.err)

    def test_the_run_stops_before_it_waits_too_long(self) -> None:
        ids = [f"{index}:1" for index in range(1000, 1700)]
        figma = self.down("nodes")
        manifest = self.collect(figma, ids, include_images=True)
        self.assertEqual(sum(self.slept), MAX_TOTAL_WAIT_SECONDS)
        self.assertEqual(figma.limited, ["nodes"] * 7)
        self.assert_stopped()
        self.assertEqual(len(manifest["failures"]), len(ids))
        self.assertIn("waiting in total", manifest["failures"][-1]["reason"])

    def test_waits_of_every_request_count(self) -> None:
        figma = self.down("meta", "file")
        with self.assertRaises(CollectorError) as raised:
            self.collect(figma)
        self.assertIn("waiting in total", str(raised.exception))
        self.assertEqual(sum(self.slept), MAX_TOTAL_WAIT_SECONDS)

    def test_a_slow_image_host_stops_the_run_and_keeps_the_rest(self) -> None:
        ids = ["1:1", "1:2", "1:3", "1:4"]
        figma = self.down("download")
        manifest = self.collect(figma, ids, include_images=True)
        self.assertEqual(sum(self.slept), MAX_TOTAL_WAIT_SECONDS)
        self.assertEqual(len(figma.ids("download")), 7)
        self.assert_stopped()
        self.assertTrue(manifest["complete"])
        self.assertEqual([item["id"] for item in manifest["imageFailures"]], ids)

        again = FakeFigma()
        self.assertTrue(self.collect(again, ids, include_images=True)["imagesComplete"])
        self.assertEqual(again.limited, ["images"])

    def test_each_run_has_its_own_total(self) -> None:
        for _ in range(3):
            self.slept.clear()
            self.collect(self.down("nodes"))
            self.assertEqual(sum(self.slept), 240)


class VersionLookupTest(CollectCase):
    def test_the_metadata_endpoint_is_enough(self) -> None:
        figma = FakeFigma()
        manifest = self.collect(figma)
        self.assertEqual([kind for kind, _ in figma.calls], ["meta", "nodes"])
        self.assertEqual(figma.urls[0], "https://api.figma.com/v1/files/FILE/meta")
        self.assertEqual(manifest["fileVersionSource"], "file-metadata")
        self.assertEqual(manifest["fileVersion"], "7")
        self.assertEqual(manifest["fileName"], "Shop")
        self.assertEqual(manifest["fileLastTouchedAt"], "2026-01-02T03:04:05Z")

    def test_nothing_about_people_is_stored(self) -> None:
        self.collect(FakeFigma(), include_images=True)
        stored = b"".join(self.evidence().values())
        for text in (b"Alex", b"Sam Lee", b"example.com", b"creator", b"last_touched_by",
                     b"link_access"):
            with self.subTest(text):
                self.assertNotIn(text, stored)

    def test_without_the_metadata_the_file_endpoint_answers(self) -> None:
        def body(payload) -> HTTPResponse:
            return HTTPResponse(200, {}, json.dumps(payload).encode("utf-8"))

        for index, answer in enumerate(
            (
                status(403), status(404), status(500), status(503, Retry_After="9999"),
                body({}), body([]), body({"file": None}), body({"file": {"name": "x"}}),
                body({"file": {"version": ""}}), body({"file": {"version": True}}),
                HTTPResponse(200, {}, b"<html>"),
            )
        ):
            with self.subTest(index):
                figma = FakeFigma(
                    lambda kind, ids, answer=answer: answer if kind == "meta" else None
                )
                manifest = self.collect(figma, [f"{index}:1"])
                self.assertEqual(figma.limited, ["file", "nodes"])
                self.assertTrue(manifest["complete"])
                self.assertEqual(manifest["fileVersionSource"], "file")
                self.assertEqual(manifest["fileName"], "Shop")

    def test_a_limited_metadata_endpoint_is_not_worked_around(self) -> None:
        for response in (LIMITED, status(429)):
            figma = FakeFigma(lambda kind, ids: response if kind == "meta" else None)
            with self.assertRaises(CollectorError):
                self.collect(figma)
            self.assertEqual(figma.limited, [])
        self.assertFalse(self.manifest_path.exists())

    def test_both_sources_name_the_same_version(self) -> None:
        # A numeric version from one and text from the other is one version.
        self.collect(FakeFigma())
        figma = FakeFigma(
            lambda kind, ids: HTTPResponse(200, {}, b'{"file":{"name":"Shop","version":7}}')
            if kind == "meta" else None
        )
        self.assertTrue(self.collect(figma)["complete"])
        self.assertEqual(figma.limited, [])


class BatchTest(CollectCase):
    def test_all_nodes_come_in_one_request(self) -> None:
        figma = FakeFigma()
        manifest = self.collect(figma, ["1:1", "1:2", "1:3"])
        self.assertTrue(manifest["complete"])
        self.assertEqual(figma.ids("nodes"), [["1:1", "1:2", "1:3"]])
        query = parse_qs(urlsplit(figma.urls[-1]).query)
        self.assertEqual((query["version"], query["geometry"]), (["7"], ["paths"]))

    def test_each_node_file_is_an_exact_cut_of_the_response(self) -> None:
        figma = FakeFigma()
        manifest = self.collect(figma, ["1:1", "1:2"])
        whole = figma.bodies[0]
        for node_id in ("1:1", "1:2"):
            with self.subTest(node_id):
                entry = manifest["perNode"][node_id]
                path = self.output / entry["path"]
                self.assertEqual(path.name, node_id.replace(":", "-") + ".json")
                self.assertEqual(entry["sha256"], sha256_file(path))
                self.assertIs(entry["slice"], True)
                self.assertEqual(
                    entry["fullResponseSha256"], hashlib.sha256(whole).hexdigest()
                )
                expected = json.loads(whole)
                expected["nodes"] = {node_id: expected["nodes"][node_id]}
                self.assertEqual(read_json(path), expected)
                # Not merely equal after parsing: the same characters.
                raw = path.read_bytes()
                value = re.search(
                    rb'"%s" : (\{.*?1\.0e1 \})' % node_id.encode(), whole
                ).group(1)
                self.assertIn(value, raw)
                self.assertIn(b"2.50", raw)

    def test_a_single_node_is_stored_byte_for_byte(self) -> None:
        figma = FakeFigma()
        manifest = self.collect(figma)
        entry = manifest["perNode"]["1:1"]
        self.assertEqual((self.output / entry["path"]).read_bytes(), figma.bodies[0])
        self.assertNotIn("slice", entry)

    def test_a_kept_slice_stays_marked(self) -> None:
        first = self.collect(FakeFigma(), ["1:1", "1:2"])
        second = self.collect(FakeFigma(), ["1:1", "1:2"])
        self.assertEqual(first["perNode"], second["perNode"])

    def test_sliced_evidence_compiles_like_whole_evidence(self) -> None:
        def bundle(name: str, *batches) -> dict[str, dict]:
            self.output = self.root / name
            for ids in batches:
                # The last call names every node, so the manifest lists them all.
                self.collect(FakeFigma(), ids)
            target = self.root / f"{name}-bundle"
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(
                    ["compile", "--rest-input", str(self.output), "--output",
                     str(target), "--feature-id", "x"]
                )
            self.assertEqual(code, 0)
            return {
                path.name: read_json(path)["elements"]
                for path in (target / "screens").glob("*.json")
            }

        sliced = bundle("sliced", ["1:1", "1:2"])
        whole = bundle("whole", ["1:1"], ["1:1", "1:2"])
        self.assertEqual(len(sliced), 2)
        self.assertEqual(sliced, whole)

    def test_a_null_node_fails_alone(self) -> None:
        figma = FakeFigma()
        figma.missing = {"1:2"}
        manifest = self.collect(figma, ["1:1", "1:2", "1:3"])
        self.assertEqual(len(figma.ids("nodes")), 1)
        self.assertEqual(manifest["collectedNodeIds"], ["1:1", "1:3"])
        self.assertEqual(
            manifest["failures"],
            [{"id": "1:2", "reason": "node 1:2 missing from response"}],
        )

    def test_a_node_left_out_of_the_response_fails_alone(self) -> None:
        figma = FakeFigma()
        figma.answer = lambda kind, ids: (
            HTTPResponse(200, {}, figma.nodes_body(["1:1"])) if kind == "nodes" else None
        )
        manifest = self.collect(figma, ["1:1", "1:2"])
        self.assertEqual(manifest["collectedNodeIds"], ["1:1"])
        self.assertIn("missing from response", manifest["failures"][0]["reason"])

    def test_the_token_in_one_node_fails_only_that_node(self) -> None:
        figma = FakeFigma()

        def answer(kind, ids):
            if kind != "nodes":
                return None
            body = json.loads(figma.nodes_body(ids))
            body["nodes"]["1:2"]["echo"] = TOKEN
            return HTTPResponse(200, {}, json.dumps(body).encode("utf-8"))

        figma.answer = answer
        manifest = self.collect(figma, ["1:1", "1:2"])
        self.assertEqual(manifest["collectedNodeIds"], ["1:1"])
        self.assertIn("contains the Figma token", manifest["failures"][0]["reason"])
        self.assertNotIn(TOKEN.encode(), b"".join(self.evidence().values()))

    def test_a_batch_that_is_too_much_is_halved_down_to_the_culprit(self) -> None:
        ids = ["1:1", "1:2", "1:3", "1:4"]
        timeouts = (
            socket.timeout("timed out"),
            TimeoutError("timed out"),
            urllib.error.URLError(socket.timeout("timed out")),
        )
        for index, bad in enumerate(
            (status(400), status(413), status(414), *timeouts)
        ):
            with self.subTest(bad):
                self.output = self.root / f"run-{index}"
                figma = FakeFigma(
                    lambda kind, asked: bad if kind == "nodes" and "1:3" in asked else None
                )
                manifest = self.collect(figma, ids, max_attempts=2)
                self.assertEqual(manifest["collectedNodeIds"], ["1:1", "1:2", "1:4"])
                self.assertEqual([item["id"] for item in manifest["failures"]], ["1:3"])
                asked = figma.ids("nodes")
                distinct = [item for n, item in enumerate(asked) if item not in asked[:n]]
                self.assertEqual(
                    distinct, [ids, ["1:1", "1:2"], ["1:3", "1:4"], ["1:3"], ["1:4"]]
                )

    def test_a_large_batch_is_not_sent_again_after_a_timeout(self) -> None:
        figma = FakeFigma(
            lambda kind, ids: socket.timeout("timed out")
            if kind == "nodes" and len(ids) > 1 else None
        )
        self.assertTrue(self.collect(figma, ["1:1", "1:2"])["complete"])
        self.assertEqual(figma.ids("nodes"), [["1:1", "1:2"], ["1:1"], ["1:2"]])
        self.assertEqual(self.slept, [])

    def test_a_server_error_is_retried_but_not_split(self) -> None:
        for response in (status(500), status(503, Retry_After="60"), status(504)):
            for attempts in (1, 5):
                with self.subTest(response=response, attempts=attempts):
                    figma = FakeFigma(
                        lambda kind, ids: response if kind == "nodes" else None
                    )
                    manifest = self.collect(
                        figma, ["1:1", "1:2", "1:3", "1:4"], max_attempts=attempts
                    )
                    self.assertEqual(figma.limited, ["nodes"] * attempts)
                    self.assertEqual(
                        {item["reason"] for item in manifest["failures"]},
                        {f"HTTP {response.status}"},
                    )

    def test_a_refusal_is_not_split(self) -> None:
        for response in (status(403), status(404), status(503, Retry_After="3600")):
            with self.subTest(response):
                figma = FakeFigma(
                    lambda kind, ids: response if kind == "nodes" else None
                )
                manifest = self.collect(figma, ["1:1", "1:2"])
                self.assertEqual(figma.ids("nodes"), [["1:1", "1:2"]])
                self.assertEqual(len(manifest["failures"]), 2)
                self.assertIn(
                    f"HTTP {response.status}", manifest["failures"][0]["reason"]
                )
        self.assertIn("about 1 hour", manifest["failures"][0]["reason"])

    def test_urls_stay_short(self) -> None:
        ids = [f"{index}:{index}" for index in range(10000, 10700)]
        figma = FakeFigma()
        manifest = self.collect(figma, ids, include_images=True)
        self.assertTrue(manifest["complete"] and manifest["imagesComplete"])
        self.assertLessEqual(max(map(len, figma.urls)), MAX_URL_LENGTH)
        for kind in ("nodes", "images"):
            batches = figma.ids(kind)
            self.assertEqual([item for batch in batches for item in batch], ids)
            self.assertLess(len(batches), 5)


class RerunTest(CollectCase):
    IDS = ("1:1", "1:2")

    def test_a_complete_collection_needs_no_limited_request(self) -> None:
        first = self.collect(FakeFigma(), self.IDS, include_images=True)
        self.assertTrue(first["imagesComplete"])
        before = self.evidence()
        figma = FakeFigma()
        second = self.collect(figma, self.IDS, include_images=True)
        self.assertEqual([kind for kind, _ in figma.calls], ["meta"])
        self.assertEqual(second, first)
        self.assertEqual(self.evidence(), before)

    def test_only_missing_images_are_asked_for(self) -> None:
        self.collect(FakeFigma(), self.IDS, include_images=True)
        for label, damage in (
            ("gone", lambda path: path.unlink()),
            ("changed", lambda path: path.write_bytes(PNG + b"x")),
        ):
            with self.subTest(label):
                damage(self.output / "rest" / "images" / "1-2.png")
                figma = FakeFigma()
                manifest = self.collect(figma, self.IDS, include_images=True)
                self.assertEqual(figma.limited, ["images"])
                self.assertEqual(figma.ids("images"), [["1:2"]])
                self.assertTrue(manifest["imagesComplete"])
                self.assertEqual(set(manifest["perNode"]["1:1"]["image"]), {"path", "sha256"})

    def test_images_of_another_version_are_not_kept(self) -> None:
        self.collect(FakeFigma(), self.IDS, include_images=True)
        figma = FakeFigma(version="8")
        self.assertTrue(
            self.collect(figma, self.IDS, include_images=True)["imagesComplete"]
        )
        self.assertEqual(figma.limited, ["nodes", "images"])

    def test_one_new_node_costs_one_request_for_that_node(self) -> None:
        self.collect(FakeFigma(), self.IDS)
        figma = FakeFigma()
        manifest = self.collect(figma, [*self.IDS, "1:3"])
        self.assertEqual(figma.ids("nodes"), [["1:3"]])
        self.assertTrue(manifest["complete"])


if __name__ == "__main__":
    unittest.main()
