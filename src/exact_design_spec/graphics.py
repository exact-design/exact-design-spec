"""Download the icons, logos and images a spec points at.

`spec.md` says where a graphic goes and which node it is, but not its shape.
This asks Figma to render those nodes, at the file version the spec was made
from and under the same rules as `collect`: one limited request for all of
them, the token only to api.figma.com, nothing fetched twice.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import replace
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from .collector import (
    MAX_IMAGE_BYTES,
    CollectOptions,
    CollectorError,
    FigmaCollector,
    _batches,
    _images_url,
    _only_run_in,
    _resolve_expected_node_ids,
    _set_aside,
    _staged_path,
    _write_new,
)
from .util import read_json, safe_slug


# What was downloaded, so that the next run asks only for the rest. Its name says
# whose it is, because the directory may be the project's own.
GRAPHICS_MANIFEST = ".exact-design-spec-graphics.json"


def _svg_problem(body: bytes) -> str | None:
    if len(body) > MAX_IMAGE_BYTES:
        return "the SVG exceeds the configured byte limit"
    if b"<!ENTITY" in body or b"\0" in body:
        return "the SVG defines entities or is not UTF-8, which Figma does not do"
    try:
        root = ElementTree.fromstring(body)
    except (ElementTree.ParseError, LookupError, ValueError) as error:
        return f"the answer is not a whole SVG: {error}"
    return None if root.tag.rpartition("}")[2] == "svg" else "the answer is not an SVG"


class GraphicsCollector(FigmaCollector):
    """Render nodes of the file a bundle was compiled from, at the same version.

    The bundle and not the evidence says which version: evidence may have been
    collected again since, and the spec in hand would name other drawings.
    """

    def __init__(
        self, bundle: Path, options: CollectOptions, *, format: str = "svg", scale: float = 2
    ):
        source: dict[str, Any] = {}
        try:
            # A file the manifest does not name is left from an earlier compile.
            accounting = read_json(bundle / "manifest.json")["propertyAccounting"]
            source = read_json(bundle / accounting["path"])["restCollection"] or {}
        except (OSError, ValueError, KeyError, TypeError):
            pass
        file_key, version = source.get("fileKey"), source.get("fileVersion")
        if not file_key or not version:
            raise CollectorError(
                f"{bundle} is not a bundle compiled from REST evidence, so the file and "
                "version to ask for are unknown"
            )
        super().__init__(replace(options, file_key=str(file_key)))
        self.version = str(version)
        self.format = format
        self.scale = scale if format == "png" else None

    def collect(self) -> dict[str, Any]:
        """Download what is not there yet. Returns the files and what failed."""

        self._sign_in()
        wanted = _resolve_expected_node_ids(self.options.node_ids, None)
        if not wanted:
            raise CollectorError("No node ids provided (use --node-ids)")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        with _only_run_in(self.output_dir):
            files = self._recorded_graphics()
            self._own_files = {
                (self.output_dir / name, str(entry.get("sha256")))
                for name, entry in files.items()
            }
            failures: dict[str, str] = {}
            missing = [item for item in wanted if not self._is_current(item, files)]
            for batch in _batches(missing, self._graphics_url):
                urls, reason = self._rendered_image_urls(
                    self._graphics_url(batch), self.version
                )
                for node_id in batch:
                    body = None
                    if urls is not None:
                        body, reason = self._download_image(urls.get(node_id))
                    if body is None:
                        failures[node_id] = str(reason)
                        continue
                    path = self.output_dir / self._name(node_id)
                    digest = hashlib.sha256(body).hexdigest()
                    waiting = _staged_path(path, digest)
                    _write_new(waiting, body)
                    self._take_name(waiting, path)
                    files[path.name] = {**self._source(node_id), "sha256": digest}
                    self._record(files)
        return self._without_token(
            {
                "fileVersion": self.version,
                "files": {
                    item: self._name(item) for item in wanted if item not in failures
                },
                "failures": [
                    {"id": item, "reason": reason} for item, reason in failures.items()
                ],
            }
        )

    def _graphics_url(self, node_ids: list[str]) -> str:
        return _images_url(
            self.options.base_url, self.options.file_key, node_ids, self.version,
            self.format, self.scale or 1,
        )

    def _image_problem(self, body: bytes) -> str | None:
        return _svg_problem(body) if self.format == "svg" else super()._image_problem(body)

    def _name(self, node_id: str) -> str:
        return f"{safe_slug(node_id)}.{self.format}"

    def _source(self, node_id: str) -> dict[str, Any]:
        """What has to be the same for a file on disk to be the one asked for."""

        return {
            "nodeId": node_id, "fileKey": self.options.file_key,
            "fileVersion": self.version, "scale": self.scale,
        }

    def _is_current(self, node_id: str, files: dict[str, dict[str, Any]]) -> bool:
        entry, path = files.get(self._name(node_id), {}), self.output_dir / self._name(node_id)
        if not path.is_file() or any(
            entry.get(key) != value for key, value in self._source(node_id).items()
        ):
            return False
        body = path.read_bytes()
        return (
            hashlib.sha256(body).hexdigest() == entry.get("sha256")
            and self._body_problem(body) is None
        )

    def _recorded_graphics(self) -> dict[str, dict[str, Any]]:
        path = self.output_dir / GRAPHICS_MANIFEST
        if not os.path.lexists(path):
            return {}
        try:
            manifest = read_json(path)
            files = manifest["files"]
            if list(manifest) == ["files"] and all(entry["sha256"] for entry in files.values()):
                return files
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
        _set_aside(path)
        return {}

    def _record(self, files: dict[str, dict[str, Any]]) -> None:
        text = json.dumps({"files": files}, ensure_ascii=False, indent=2) + "\n"
        path = self.output_dir / GRAPHICS_MANIFEST
        waiting = path.with_name(f"{path.name}.{os.getpid()}.new")
        _write_new(waiting, text.encode("utf-8"))
        waiting.replace(path)
