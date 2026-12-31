from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from exact_design_spec.collector import (
    CollectOptions,
    CollectorError,
    FigmaCollector,
    HTTPResponse,
    _parse_token_file,
    resolve_token,
)
from exact_design_spec.util import read_json, sha256_file, write_json


def file_body(version: str, name: str = "Demo File") -> bytes:
    return json.dumps({"version": version, "name": name}).encode("utf-8")


def node_body(node_ids: str) -> bytes:
    """What Figma answers for the comma-separated `ids` of a nodes request."""

    return json.dumps(
        {
            "nodes": {
                node_id: {"document": {"id": node_id, "type": "FRAME"}}
                for node_id in node_ids.split(",")
            }
        }
    ).encode("utf-8")


class FakeTransport:
    """Records every request and answers it via a test-supplied handler."""

    def __init__(self, handler):
        self.calls: list[str] = []
        self.headers_seen: list[dict[str, str]] = []
        self._handler = handler

    def __call__(self, url: str, headers: dict[str, str], timeout: float) -> HTTPResponse:
        self.calls.append(url)
        self.headers_seen.append(dict(headers))
        return self._handler(url)


class CollectorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.output = self.root / "evidence"
        self.token_file = self.root / "token"
        self.token_file.write_text("figd_test_token", encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _options(self, transport, node_ids, **overrides) -> CollectOptions:
        kwargs = dict(
            file_key="ABC123",
            output_dir=self.output,
            node_ids=node_ids,
            transport=transport,
            token_file=self.token_file,
            sleep=lambda seconds: None,
        )
        kwargs.update(overrides)
        return CollectOptions(**kwargs)

    # ---- happy path -----------------------------------------------------

    def test_happy_path_two_nodes(self) -> None:
        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                params = parse_qs(parsed.query)
                self.assertEqual(params["version"], ["42"])
                return HTTPResponse(200, {}, node_body(params["ids"][0]))
            self.assertIn(parsed.path, ("/v1/files/ABC123/meta", "/v1/files/ABC123"))
            return HTTPResponse(200, {}, file_body(version="42"))

        transport = FakeTransport(handler)
        options = self._options(transport, ["12:34", "12-35"])
        manifest = FigmaCollector(options).collect()

        self.assertTrue(manifest["complete"])
        self.assertEqual(
            manifest["expectedNodeIds"], ["12:34", "12:35"]
        )
        self.assertEqual(
            manifest["collectedNodeIds"], ["12:34", "12:35"]
        )
        self.assertEqual(manifest["fileVersion"], "42")
        self.assertEqual(manifest["failures"], [])

        for node_id in manifest["expectedNodeIds"]:
            entry = manifest["perNode"][node_id]
            node_path = self.output / entry["path"]
            self.assertTrue(node_path.exists())
            self.assertEqual(entry["sha256"], sha256_file(node_path))
            self.assertEqual(entry["httpStatus"], 200)

        dash_path = self.output / "rest" / "nodes" / "12-35.json"
        self.assertTrue(dash_path.exists())

        on_disk = read_json(self.output / "rest" / "collection-manifest.json")
        self.assertEqual(on_disk, manifest)

    # ---- node-level err payload ------------------------------------------

    def test_node_error_payload_marks_incomplete(self) -> None:
        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                return HTTPResponse(
                    200, {}, json.dumps({"err": "Node not found"}).encode("utf-8")
                )
            return HTTPResponse(200, {}, file_body(version="3"))

        for node_ids in (["1:2"], ["1:1", "1:2"]):
            with self.subTest(node_ids):
                options = self._options(FakeTransport(handler), node_ids)
                manifest = FigmaCollector(options).collect()
                self.assertFalse(manifest["complete"])
                self.assertEqual(manifest["collectedNodeIds"], [])
                self.assertEqual(
                    [item["id"] for item in manifest["failures"]], node_ids
                )
                for failure in manifest["failures"]:
                    self.assertIn("Node not found", failure["reason"])
        # Mirrors the CLI's exit-code mapping: incomplete runs must exit 2.
        exit_code = 0 if manifest["complete"] else 2
        self.assertEqual(exit_code, 2)

    # ---- token parsing -----------------------------------------------------

    def test_parse_token_file_bare_token(self) -> None:
        self.assertEqual(_parse_token_file("figd_bare_token"), "figd_bare_token")

    def test_parse_token_file_key_value_form(self) -> None:
        self.assertEqual(
            _parse_token_file("FIGMA_TOKEN=figd_kv_token"), "figd_kv_token"
        )

    def test_parse_token_file_trailing_newline_and_quotes(self) -> None:
        self.assertEqual(
            _parse_token_file('FIGMA_TOKEN="figd_quoted_token"\n'), "figd_quoted_token"
        )
        self.assertEqual(_parse_token_file("figd_bare_token\n\n"), "figd_bare_token")

    def test_parse_token_file_picks_the_figma_entry_out_of_a_shared_env(
        self,
    ) -> None:
        # Taking the first value would ship the AWS secret to api.figma.com.
        content = (
            "# deploy credentials\n"
            "AWS_SECRET_ACCESS_KEY=aws_super_secret_value\n"
            "DATABASE_URL=postgres://user:pw@host/db\n"
            "FIGMA_TOKEN=figd_the_only_right_one\n"
        )
        self.assertEqual(_parse_token_file(content), "figd_the_only_right_one")

    def test_parse_token_file_accepts_the_personal_access_token_name(self) -> None:
        self.assertEqual(
            _parse_token_file(
                "OPENAI_API_KEY=sk-nope\nFIGMA_PERSONAL_ACCESS_TOKEN=figd_pat\n"
            ),
            "figd_pat",
        )

    def test_parse_token_file_accepts_figma_scoped_token_names(self) -> None:
        self.assertEqual(
            _parse_token_file("FIGMA_READ_TOKEN=figd_read\n"), "figd_read"
        )
        self.assertEqual(
            _parse_token_file("FIGMA_API_TOKEN=figd_api\n"), "figd_api"
        )

    def test_parse_token_file_refuses_figma_named_non_token_keys(self) -> None:
        with self.assertRaises(CollectorError):
            _parse_token_file("FIGMA_SECRET=not_a_token_name\n")

    def test_parse_token_file_refuses_a_file_with_no_figma_entry(self) -> None:
        with self.assertRaises(CollectorError):
            _parse_token_file("AWS_SECRET_ACCESS_KEY=aws_super_secret_value\n")

    def test_parse_token_file_accepts_a_shell_export_prefix(self) -> None:
        self.assertEqual(
            _parse_token_file("export FIGMA_TOKEN=figd_exported\n"),
            "figd_exported",
        )
        self.assertEqual(
            _parse_token_file('  export   FIGMA_TOKEN="figd_spaced"  \n'),
            "figd_spaced",
        )

    def test_parse_token_file_still_refuses_an_exported_foreign_key(self) -> None:
        with self.assertRaises(CollectorError):
            _parse_token_file("export AWS_SECRET_ACCESS_KEY=aws_secret\n")

    def test_foreign_secret_is_never_sent_to_the_figma_api(self) -> None:
        env_file = self.root / "shared.env"
        env_file.write_text(
            "AWS_SECRET_ACCESS_KEY=aws_super_secret_value\n"
            "DATABASE_URL=postgres://user:pw@host/db\n",
            encoding="utf-8",
        )
        transport = FakeTransport(
            lambda url: HTTPResponse(200, {}, file_body(version="1"))
        )
        options = self._options(transport, ["1:1"], token_file=env_file)
        with self.assertRaises(CollectorError):
            FigmaCollector(options).collect()
        self.assertEqual(transport.calls, [])
        self.assertEqual(transport.headers_seen, [])
        self.assertNotIn(
            "aws_super_secret_value", json.dumps(transport.headers_seen)
        )

    def test_resolve_token_falls_back_to_env(self) -> None:
        missing = self.root / "does-not-exist"
        token = resolve_token(missing, env={"FIGMA_TOKEN": " figd_env_token \n"})
        self.assertEqual(token, "figd_env_token")

    def test_resolve_token_raises_without_file_or_env(self) -> None:
        missing = self.root / "does-not-exist"
        with self.assertRaises(CollectorError):
            resolve_token(missing, env={})

    def test_token_never_appears_in_written_evidence(self) -> None:
        secret_token_file = self.root / "secret-token"
        secret_token_file.write_text(
            "FIGMA_TOKEN=figd_super_secret_value\n", encoding="utf-8"
        )

        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                params = parse_qs(parsed.query)
                return HTTPResponse(200, {}, node_body(params["ids"][0]))
            return HTTPResponse(200, {}, file_body(version="1"))

        transport = FakeTransport(handler)
        options = self._options(
            transport, ["1:1"], token_file=secret_token_file
        )
        manifest = FigmaCollector(options).collect()
        self.assertTrue(manifest["complete"])

        self.assertNotIn("figd_super_secret_value", json.dumps(manifest))
        for path in self.output.rglob("*"):
            if path.is_file():
                content = path.read_bytes()
                self.assertNotIn(b"figd_super_secret_value", content)

    # ---- retry behaviour -----------------------------------------------

    def test_retries_on_429_then_succeeds(self) -> None:
        node_calls = {"count": 0}
        sleeps: list[float] = []

        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                node_calls["count"] += 1
                if node_calls["count"] == 1:
                    return HTTPResponse(429, {"Retry-After": "2"}, b"")
                params = parse_qs(parsed.query)
                return HTTPResponse(200, {}, node_body(params["ids"][0]))
            return HTTPResponse(200, {}, file_body(version="7"))

        transport = FakeTransport(handler)
        options = self._options(transport, ["1:1"], sleep=sleeps.append)
        manifest = FigmaCollector(options).collect()

        self.assertTrue(manifest["complete"])
        self.assertEqual(node_calls["count"], 2)
        self.assertEqual(sleeps, [2.0])

    # ---- version pinning -------------------------------------------------

    def test_file_endpoint_called_first_and_version_pins_node_urls(self) -> None:
        order: list[str] = []

        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                order.append("nodes")
                params = parse_qs(parsed.query)
                self.assertEqual(params["version"], ["99"])
                return HTTPResponse(200, {}, node_body(params["ids"][0]))
            order.append("meta" if parsed.path.endswith("/meta") else "file")
            return HTTPResponse(200, {}, file_body(version="99"))

        transport = FakeTransport(handler)
        options = self._options(transport, ["1:1", "1:2"])
        FigmaCollector(options).collect()

        self.assertEqual(order, ["meta", "file", "nodes"])

    def _version_handler(self, node_version):
        """File pins version 7; a nodes answer reports `node_version(ids)`."""

        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                node_id = parse_qs(parsed.query)["ids"][0]
                body = json.loads(node_body(node_id))
                reported = node_version(node_id)
                if reported is not None:
                    body["version"] = reported
                return HTTPResponse(200, {}, json.dumps(body).encode("utf-8"))
            return HTTPResponse(200, {}, file_body(version="7"))

        return handler

    def test_response_version_matching_the_pin_is_recorded(self) -> None:
        transport = FakeTransport(self._version_handler(lambda node_id: "7"))
        manifest = FigmaCollector(self._options(transport, ["1:1"])).collect()
        self.assertTrue(manifest["complete"])
        self.assertEqual(manifest["perNode"]["1:1"]["responseVersion"], "7")
        self.assertEqual(manifest["versionUnconfirmedNodeIds"], [])

    def test_response_version_mismatch_fails_every_node_of_that_response(self) -> None:
        for node_ids in (["1:1"], ["1:1", "1:2"]):
            with self.subTest(node_ids):
                transport = FakeTransport(self._version_handler(lambda ids: "8"))
                manifest = FigmaCollector(self._options(transport, node_ids)).collect()
                self.assertFalse(manifest["complete"])
                self.assertEqual(manifest["collectedNodeIds"], [])
                self.assertEqual(
                    [item["id"] for item in manifest["failures"]], node_ids
                )
                for failure in manifest["failures"]:
                    self.assertIn("response version 8", failure["reason"])
                    self.assertIn("pinned file version 7", failure["reason"])
                for node_id in node_ids:
                    self.assertEqual(
                        manifest["perNode"][node_id]["responseVersion"], "8"
                    )

    def test_numeric_response_version_compares_as_text(self) -> None:
        transport = FakeTransport(self._version_handler(lambda node_id: 7))
        manifest = FigmaCollector(self._options(transport, ["1:1"])).collect()
        self.assertTrue(manifest["complete"])

    def test_missing_response_version_is_unknown_not_a_failure(self) -> None:
        transport = FakeTransport(self._version_handler(lambda node_id: None))
        manifest = FigmaCollector(self._options(transport, ["1:1", "1:2"])).collect()
        self.assertTrue(manifest["complete"])
        self.assertIsNone(manifest["perNode"]["1:1"]["responseVersion"])
        self.assertEqual(manifest["versionUnconfirmedNodeIds"], ["1:1", "1:2"])

    def test_cli_exits_2_when_a_response_version_mismatches(self) -> None:
        from unittest import mock

        from exact_design_spec.cli import main

        transport = FakeTransport(self._version_handler(lambda node_id: "8"))
        with mock.patch("exact_design_spec.collector.default_transport", transport):
            with mock.patch("sys.stdout", new=__import__("io").StringIO()):
                code = main(
                    [
                        "collect", "--file-key", "ABC123", "--node-ids", "1:1",
                        "--output", str(self.output), "--token-file", str(self.token_file),
                    ]
                )
        self.assertEqual(code, 2)

    def test_collect_writes_a_gitignore_that_ignores_everything(self) -> None:
        transport = FakeTransport(self._version_handler(lambda node_id: "7"))
        FigmaCollector(self._options(transport, ["1:1"])).collect()
        ignore = (self.output / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("\n*\n", ignore)

    def test_collect_keeps_an_existing_gitignore(self) -> None:
        self.output.mkdir(parents=True)
        (self.output / ".gitignore").write_text("keep-me\n", encoding="utf-8")
        transport = FakeTransport(self._version_handler(lambda node_id: "7"))
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            FigmaCollector(self._options(transport, ["1:1"])).collect()
        self.assertEqual(
            (self.output / ".gitignore").read_text(encoding="utf-8"), "keep-me\n"
        )
        self.assertIn("does not ignore the generated files", errors.getvalue())

    # ---- resume ----------------------------------------------------------

    def test_resume_skips_already_collected_nodes(self) -> None:
        node_calls = {"count": 0}
        meta_calls = {"count": 0}

        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                node_calls["count"] += 1
                params = parse_qs(parsed.query)
                return HTTPResponse(200, {}, node_body(params["ids"][0]))
            meta_calls["count"] += parsed.path.endswith("/meta")
            return HTTPResponse(200, {}, file_body(version="5"))

        transport = FakeTransport(handler)
        first = FigmaCollector(
            self._options(transport, ["1:1", "1:2"])
        ).collect()
        self.assertTrue(first["complete"])
        # Both nodes in one request.
        self.assertEqual(node_calls["count"], 1)
        self.assertEqual(meta_calls["count"], 1)

        second = FigmaCollector(
            self._options(transport, ["1:1", "1:2"])
        ).collect()
        self.assertTrue(second["complete"])
        # No additional node fetches: both nodes resumed from disk.
        self.assertEqual(node_calls["count"], 1)
        # The version is always looked up again to (re)pin it.
        self.assertEqual(meta_calls["count"], 2)

    def test_resume_refetches_everything_when_version_changes(self) -> None:
        node_calls = {"count": 0}
        version = {"current": "1"}

        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                node_calls["count"] += 1
                params = parse_qs(parsed.query)
                return HTTPResponse(200, {}, node_body(params["ids"][0]))
            return HTTPResponse(200, {}, file_body(version=version["current"]))

        transport = FakeTransport(handler)
        FigmaCollector(self._options(transport, ["1:1"])).collect()
        self.assertEqual(node_calls["count"], 1)

        version["current"] = "2"
        second = FigmaCollector(self._options(transport, ["1:1"])).collect()
        self.assertTrue(second["complete"])
        self.assertEqual(node_calls["count"], 2)
        self.assertEqual(second["fileVersion"], "2")

    def _file_handler(self, label: str, version: str = "5", fail: bool = False):
        """One file whose node evidence says which file it came from."""

        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                if fail:
                    return HTTPResponse(404, {}, b"")
                body = json.loads(node_body(parse_qs(parsed.query)["ids"][0]))
                for node in body["nodes"].values():
                    node["document"]["name"] = label
                return HTTPResponse(200, {}, json.dumps(body).encode("utf-8"))
            return HTTPResponse(200, {}, file_body(version=version, name=label))

        return FakeTransport(handler)

    def _stored(self) -> dict[str, str]:
        return {
            path.name: path.read_text(encoding="utf-8")
            for path in (self.output / "rest" / "nodes").glob("*.json")
        }

    def test_evidence_of_another_file_is_never_reused(self) -> None:
        # Same output directory, same node id and the same version string.
        first = self._file_handler("from-a")
        FigmaCollector(self._options(first, ["1:1"], file_key="FILEA")).collect()
        second = self._file_handler("from-b")
        manifest = FigmaCollector(
            self._options(second, ["1:1"], file_key="FILEB")
        ).collect()
        self.assertEqual(manifest["fileKey"], "FILEB")
        self.assertTrue(manifest["complete"])
        self.assertIn("from-b", self._stored()["1-1.json"])
        self.assertEqual(sum("/nodes" in url for url in second.calls), 1)

    def test_nodes_left_by_another_file_are_removed(self) -> None:
        FigmaCollector(
            self._options(self._file_handler("a"), ["1:1", "2:1"], file_key="FILEA")
        ).collect()
        self.assertEqual(set(self._stored()), {"1-1.json", "2-1.json"})
        mine = self.output / "rest" / "nodes" / "notes.txt"
        mine.write_text("mine", encoding="utf-8")
        FigmaCollector(
            self._options(self._file_handler("b"), ["1:1"], file_key="FILEB")
        ).collect()
        self.assertEqual(set(self._stored()), {"1-1.json"})
        self.assertTrue(mine.exists())

    def test_a_failed_refetch_does_not_fall_back_to_the_other_file(self) -> None:
        FigmaCollector(
            self._options(self._file_handler("a"), ["1:1"], file_key="FILEA")
        ).collect()
        stored = self._stored()
        # Not a manifest of FILEB, and not a result: FILEA's evidence stays FILEA's.
        with self.assertRaises(CollectorError) as raised:
            FigmaCollector(
                self._options(self._file_handler("b", fail=True), ["1:1"], file_key="FILEB")
            ).collect()
        self.assertIn("(file FILEA, version 5) is unchanged", str(raised.exception))
        manifest = read_json(self.output / "rest" / "collection-manifest.json")
        self.assertEqual(manifest["fileKey"], "FILEA")
        self.assertEqual(self._stored(), stored)

    def test_a_node_the_previous_run_rejected_is_fetched_again(self) -> None:
        # The rejected response is on disk with a matching hash.
        wrong = FakeTransport(self._version_handler(lambda node_id: "8"))
        first = FigmaCollector(self._options(wrong, ["1:1"])).collect()
        self.assertFalse(first["complete"])
        right = FakeTransport(self._version_handler(lambda node_id: "7"))
        second = FigmaCollector(self._options(right, ["1:1"])).collect()
        self.assertTrue(second["complete"])
        self.assertEqual(sum("/nodes" in url for url in right.calls), 1)

    # ---- the token stays out of everything ---------------------------------

    def test_token_file_errors_never_quote_the_file(self) -> None:
        for content in (
            "figd_SECRETBODY=",
            "SECRETBODY=SECRETBODY\n",
            "export SECRETBODY=1\nOTHER_SECRETBODY=2\n",
        ):
            with self.subTest(content):
                with self.assertRaises(CollectorError) as raised:
                    _parse_token_file(content)
                self.assertNotIn("SECRETBODY", str(raised.exception))
        for raw in (b"figd_SECRETBODY\xff", "figd_SECRETBODY é".encode("utf-8")):
            with self.subTest(raw):
                self.token_file.write_bytes(raw)
                with self.assertRaises(CollectorError) as raised:
                    resolve_token(self.token_file, env={})
                self.assertNotIn("SECRETBODY", str(raised.exception))

    def _echo_handler(self, *, node: bool = False, name: bool = False):
        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                node_id = parse_qs(parsed.query)["ids"][0]
                body = json.loads(node_body(node_id))
                if node:
                    body["debug"] = {"X-Figma-Token": "figd_test_token"}
                return HTTPResponse(200, {}, json.dumps(body).encode("utf-8"))
            return HTTPResponse(
                200, {},
                file_body(version="7", name="figd_test_token" if name else "Demo"),
            )

        return FakeTransport(handler)

    def _assert_token_not_on_disk(self) -> None:
        for path in self.output.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"figd_test_token", path.read_bytes(), path)

    def test_a_node_response_containing_the_token_is_not_written(self) -> None:
        manifest = FigmaCollector(
            self._options(self._echo_handler(node=True), ["1:1"])
        ).collect()
        self.assertFalse(manifest["complete"])
        self.assertIn("contains the Figma token", manifest["failures"][0]["reason"])
        self.assertEqual(self._stored(), {})
        self._assert_token_not_on_disk()

    def test_the_token_is_removed_from_the_manifest(self) -> None:
        manifest = FigmaCollector(
            self._options(self._echo_handler(name=True), ["1:1"])
        ).collect()
        self.assertEqual(manifest["fileName"], "[token removed]")
        self._assert_token_not_on_disk()

    def test_a_rendered_image_containing_the_token_is_not_written(self) -> None:
        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.startswith("/v1/images/"):
                return HTTPResponse(
                    200, {},
                    json.dumps({"images": {"1:1": "https://img.example.com/a"}}).encode(),
                )
            if parsed.path.endswith("/nodes"):
                return HTTPResponse(200, {}, node_body("1:1"))
            return HTTPResponse(200, {}, file_body(version="7"))

        images = FakeTransport(lambda url: HTTPResponse(200, {}, b"..figd_test_token.."))
        manifest = FigmaCollector(
            self._options(
                FakeTransport(handler), ["1:1"],
                include_images=True, image_transport=images,
            )
        ).collect()
        self.assertFalse(manifest["imagesComplete"])
        self.assertIn(
            "contains the Figma token", manifest["imageFailures"][0]["reason"]
        )
        self._assert_token_not_on_disk()

    # ---- node id sourcing --------------------------------------------------

    def test_union_of_cli_node_ids_and_manifest(self) -> None:
        manifest_path = self.root / "expected.json"
        write_json(manifest_path, {"expectedNodeIds": ["9:9", "1-1"]})

        def handler(url: str) -> HTTPResponse:
            parsed = urlsplit(url)
            if parsed.path.endswith("/nodes"):
                params = parse_qs(parsed.query)
                return HTTPResponse(200, {}, node_body(params["ids"][0]))
            return HTTPResponse(200, {}, file_body(version="1"))

        transport = FakeTransport(handler)
        options = self._options(
            transport, ["1:1", "2:2"], manifest_path=manifest_path
        )
        manifest = FigmaCollector(options).collect()
        self.assertEqual(manifest["expectedNodeIds"], ["1:1", "2:2", "9:9"])

    def test_empty_node_id_union_raises(self) -> None:
        options = self._options(FakeTransport(lambda url: HTTPResponse(200, {}, b"{}")), [])
        with self.assertRaises(CollectorError):
            FigmaCollector(options).collect()


if __name__ == "__main__":
    unittest.main()
