from __future__ import annotations

import contextlib
import hashlib
import html
import http.client
import itertools
import json
import math
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable, Iterator, NamedTuple

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None  # type: ignore[assignment]

from . import __version__
from .util import (
    MAX_RAW_RESPONSE_BYTES,
    check_png_header,
    ensure_gitignore_all,
    read_json,
    refuse_escaping_outputs,
    resolve_within,
    safe_slug,
)


DEFAULT_BASE_URL = "https://api.figma.com"
DEFAULT_TOKEN_FILE = Path.home() / ".figma-token"
DEFAULT_MAX_ATTEMPTS = 5
DEFAULT_BACKOFF_BASE_SECONDS = 1.0
DEFAULT_BACKOFF_FACTOR = 2.0
# A wait above this is refused instead of slept: on a small plan Figma can ask
# for days.
DEFAULT_MAX_WAIT_SECONDS = 60.0
# All waits of one run together. Past this the run stops, as it does at the cap.
MAX_TOTAL_WAIT_SECONDS = 300.0
# A shorter wait passes without a word on stderr.
_ANNOUNCED_WAIT_SECONDS = 5.0
RATE_LIMIT_DOCS_URL = "https://developers.figma.com/docs/rest-api/rate-limits/"
# Node ids are sent in the URL, so a long list takes more than one request.
MAX_URL_LENGTH = 4000
# Statuses that mean "this batch is too much". A 5xx is not one of them: the
# server is down for half the nodes too, and every half costs its own retries.
_SPLITTABLE_STATUSES = frozenset({400, 413, 414})
_ALLOWED_API_HOST = "api.figma.com"
MAX_IMAGE_BYTES = 20 * 1024 * 1024
_MANIFEST = "rest/collection-manifest.json"
# Everything this collector writes, relative to the output directory.
_OUTPUTS = ("rest", "rest/nodes", "rest/images", _MANIFEST)
_EVIDENCE_DIRECTORIES = (Path("rest/nodes"), Path("rest/images"))
# `KEY=value` names a token file may use to name a Figma credential. Names
# must be unambiguously Figma-scoped (FIGMA_TOKEN, FIGMA_READ_TOKEN,
# FIGMA_API_TOKEN, ...) so a shared .env can never leak an unrelated secret.
ACCEPTED_TOKEN_KEY_PATTERN = re.compile(r"^FIGMA(?:_[A-Z0-9]+)*_?TOKEN$")
_EXPORT_PREFIX = re.compile(r"^export\s+")


# Manifest fields that mark a node file as cut out of a larger response.
_SLICE_KEYS = ("slice", "fullResponseSha256")
_TOKEN_IN_BODY = "response contains the Figma token; it was not written to disk"
_TOKEN_IN_URL = "the address contains the Figma token; it was not requested"


class CollectorError(ValueError):
    """Input/config or unrecoverable transport error while collecting evidence."""


class HTTPResponse(NamedTuple):
    status: int
    headers: dict[str, str]
    body: bytes


class _RequestTimedOut(CollectorError):
    """No answer in time; a batch that does this may just be too large."""


class _RunStopped(CollectorError):
    """This run asks for nothing more; what it collected is kept.

    `reason` is recorded for each thing that was not collected. `str()` is the
    full message for the person running the command.
    """

    reason: str


_RESUME_HINT = (
    "The evidence collected so far is kept, and running the same command again "
    "later asks only for what is missing."
)


class _WaitedEnough(_RunStopped):
    """Retries that would take the run past `MAX_TOTAL_WAIT_SECONDS`."""

    def __init__(self, cause: str, wait: float):
        self.reason = (
            f"{cause}, and the next wait ({_human_duration(wait)}) would take this run past "
            f"{MAX_TOTAL_WAIT_SECONDS / 60:g} minutes of waiting in total"
        )
        super().__init__(f"{self.reason}. This run stopped asking. {_RESUME_HINT}")


class _LimitReached(_RunStopped):
    """Figma's rate limit, with a wait this run will not sit out."""

    def __init__(self, headers: dict[str, str], token: str):
        details = [
            f"{label}: {value}"
            for label, value in (
                ("plan", _header_word(headers, "X-Figma-Plan-Tier")),
                ("limit type", _header_word(headers, "X-Figma-Rate-Limit-Type")),
            )
            if value
        ]
        wait = _retry_after_seconds(headers)
        self.reason = (
            "Figma's API limit was reached"
            + (f" ({', '.join(details)})" if details else "")
            + (
                f"; Figma says to retry in {_human_duration(wait)}"
                if wait is not None
                else "; Figma did not say when to retry"
            )
        ).replace(token, "[token removed]")
        message = (
            f"{self.reason}. This run stopped asking Figma. {_RESUME_HINT} "
            f"About the limits: {RATE_LIMIT_DOCS_URL}"
        )
        link = _upgrade_link(headers)
        if link:
            try:
                _refuse_token_in_url(link, token)
            except CollectorError:
                pass
            else:
                message += f" Upgrade link sent by Figma: {link}"
        super().__init__(message)


Transport = Callable[[str, dict[str, str], float], HTTPResponse]


@dataclass
class CollectOptions:
    file_key: str
    output_dir: Path
    node_ids: list[str] = field(default_factory=list)
    manifest_path: Path | None = None
    token_file: Path | None = None
    base_url: str = DEFAULT_BASE_URL
    transport: Transport | None = None
    timeout_seconds: float = 30.0
    max_attempts: int = DEFAULT_MAX_ATTEMPTS
    backoff_base_seconds: float = DEFAULT_BACKOFF_BASE_SECONDS
    backoff_factor: float = DEFAULT_BACKOFF_FACTOR
    sleep: Callable[[float], None] = time.sleep
    include_images: bool = False
    image_transport: Transport | None = None
    max_wait_seconds: float = DEFAULT_MAX_WAIT_SECONDS


def resolve_token(token_file: Path | None, env: dict[str, str] | None = None) -> str:
    path = token_file or DEFAULT_TOKEN_FILE
    if path.exists():
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            # The decoder's own message quotes bytes of the file.
            raise CollectorError("Token file is not UTF-8 text") from None
        token = _parse_token_file(content)
        if token:
            return _checked_token(token)
    env_map = os.environ if env is None else env
    value = (env_map.get("FIGMA_TOKEN") or "").strip()
    if value:
        return _checked_token(value)
    raise CollectorError(
        f"No Figma token found (checked {path} and the FIGMA_TOKEN environment variable)"
    )


def _checked_token(token: str) -> str:
    """Refuse a value no HTTP header can carry.

    `http.client` would refuse it too, but by quoting the whole value in the
    error message.
    """

    if not all(33 <= ord(character) <= 126 for character in token):
        raise CollectorError(
            "The Figma token contains a space or a non-ASCII character "
            "(value not shown)"
        )
    return token


def _parse_token_file(content: str) -> str | None:
    """Read a token file that is either a bare token or a Figma `KEY=value`.

    In a shared `.env` only the Figma entry is used and the other lines are
    ignored. Without one, taking the first value would send whatever secret
    happens to sit at the top — an AWS key, a database password — to
    api.figma.com, so the file is refused. Error messages never quote the
    file: what looks like a key may be part of a secret.
    """

    bare: str | None = None
    foreign = 0
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        # Token files are often written to be `source`-able by a shell.
        line = _EXPORT_PREFIX.sub("", line, count=1)
        if "=" in line:
            key, _, value = line.partition("=")
            if ACCEPTED_TOKEN_KEY_PATTERN.match(key.strip().upper()):
                value = value.strip().strip("'\"")
                if value:
                    return value
                continue
            foreign += 1
            continue
        if bare is None:
            bare = line.strip("'\"")
    if foreign:
        raise CollectorError(
            f"Token file holds {foreign} other assignment(s) and no "
            "FIGMA_TOKEN / FIGMA_*_TOKEN entry; refusing to send an "
            "unrelated secret to the Figma API (contents not shown)"
        )
    return bare or None


def normalize_node_id(value: str) -> str:
    value = value.strip()
    if not value:
        raise CollectorError("Empty Figma node id")
    if ":" not in value and "-" not in value:
        raise CollectorError(f"Invalid Figma node id: {value}")
    # An address in the browser writes `I1:2;3:4` as `I1-2;3-4`.
    return re.sub(r"(?<=\d)-(?=\d)", ":", value)


def _resolve_expected_node_ids(
    node_ids: list[str], manifest_path: Path | None
) -> list[str]:
    ids: set[str] = set()
    for raw in node_ids:
        raw = raw.strip()
        if raw:
            ids.add(normalize_node_id(raw))
    if manifest_path is not None:
        manifest = read_json(manifest_path)
        for raw in manifest.get("expectedNodeIds", []):
            ids.add(normalize_node_id(str(raw)))
    return sorted(ids)


_JSON_ESCAPE = re.compile(r"\\(?:u([0-9a-fA-F]{4})|(.))", re.S)
_JSON_CONTROLS = {"b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}


def _without_escapes(text: str) -> str:
    """Undo one layer of JSON, URL and XML escapes.

    In the text itself, not by parsing it, so this also covers what a parser
    drops: a repeated key, a body that is not valid JSON.
    """

    if "\\" in text:
        text = _JSON_ESCAPE.sub(
            lambda match: chr(int(match[1], 16))
            if match[1]
            else _JSON_CONTROLS.get(match[2], match[2]),
            text,
        )
    if "%" in text:
        text = urllib.parse.unquote(text)
    return html.unescape(text) if "&" in text else text


def _holds_token(value: bytes | str, token: str) -> bool:
    """Whether a text spells the token, literally or escaped."""

    text = value if isinstance(value, str) else value.decode("utf-8", "replace")
    while token:
        if token in text:
            return True
        plain = _without_escapes(text)
        if plain == text:
            break
        text = plain
    return False


def _refuse_token_in_url(url: str, token: str) -> None:
    """Refuse an address a server built around the token."""

    if _holds_token(url, token):
        raise CollectorError(_TOKEN_IN_URL)


def _validate_figma_api_url(value: str) -> None:
    parsed = urllib.parse.urlparse(value)
    if (
        parsed.scheme != "https"
        or parsed.hostname != _ALLOWED_API_HOST
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
    ):
        raise CollectorError("Only https://api.figma.com requests are allowed")


def _asked_version(url: str) -> list[str]:
    return urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("version", [])


class _FigmaApiOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_figma_api_url(newurl)
        _refuse_token_in_url(newurl, req.get_header("X-figma-token", ""))
        if _asked_version(newurl) != _asked_version(req.full_url):
            raise CollectorError("Figma redirected the request to another file version")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_FigmaApiOnlyRedirectHandler())


def default_transport(url: str, headers: dict[str, str], timeout: float) -> HTTPResponse:
    _validate_figma_api_url(url)
    request = urllib.request.Request(url, headers=headers)
    try:
        with _opener.open(request, timeout=timeout) as response:
            _validate_figma_api_url(response.geturl())
            return HTTPResponse(response.status, dict(response.headers), response.read())
    except urllib.error.HTTPError as error:
        return HTTPResponse(error.code, dict(error.headers or {}), error.read())


def _header(headers: dict[str, str], name: str) -> str | None:
    lowered = name.lower()
    for key, value in headers.items():
        if key.lower() == lowered:
            return value
    return None


def _header_word(headers: dict[str, str], name: str) -> str | None:
    """A header value that is safe to print: one short word, or nothing."""

    value = (_header(headers, name) or "").strip()
    return value if re.fullmatch(r"[A-Za-z0-9_-]{1,40}", value) else None


def _upgrade_link(headers: dict[str, str]) -> str | None:
    """Figma's upgrade link, only if it really is an https figma.com address."""

    value = (_header(headers, "X-Figma-Upgrade-Link") or "").strip()
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:[/?#][\w./?#&=%+~:,;-]*)?", value, re.A):
        return None
    host = (urllib.parse.urlparse(value).hostname or "").lower()
    return value if host == "figma.com" or host.endswith(".figma.com") else None


def _human_duration(seconds: float) -> str:
    """The two largest units of a wait: "about 4 days 14 hours"."""

    if seconds > 365 * 86400:
        return "more than a year"
    left = math.ceil(seconds)
    if left < 60:
        return _counted(left, "second")
    parts = []
    for name, size in (("day", 86400), ("hour", 3600), ("minute", 60), ("second", 1)):
        count, left = divmod(left, size)
        if count or parts:
            parts.append(_counted(count, name) if count else "")
        if len(parts) == 2:
            break
    return "about " + " ".join(part for part in parts if part)


def _counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _is_retryable_status(status: int) -> bool:
    return status == 429 or 500 <= status < 600


def _retry_after_seconds(headers: dict[str, str]) -> float | None:
    """The wait `Retry-After` asks for, as seconds or an HTTP date.

    None when the header is missing, is neither form (negative, "nan", "inf"),
    or names a moment that has passed.
    """

    value = (_header(headers, "Retry-After") or "").strip()
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        seconds = float(value)  # Too many digits give infinity, not an error.
    else:
        try:
            moment = parsedate_to_datetime(value)
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            seconds = moment.timestamp() - time.time()
        except (TypeError, ValueError, IndexError, OverflowError):
            return None
    return seconds if seconds > 0 else None


def _backoff_delay(
    response: HTTPResponse | None, attempt: int, base: float, factor: float
) -> float:
    if response is not None:
        retry_after = _retry_after_seconds(response.headers)
        if retry_after is not None:
            return retry_after
    return base * (factor ** (attempt - 1))


def _is_timeout(error: Exception) -> bool:
    # socket.timeout is not a TimeoutError before Python 3.10.
    kinds = (TimeoutError, socket.timeout)
    return isinstance(error, kinds) or isinstance(
        getattr(error, "reason", None), kinds
    )


def _notice(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _request_with_retry(
    transport: Transport,
    url: str,
    headers: dict[str, str],
    *,
    max_attempts: int,
    backoff_base_seconds: float,
    backoff_factor: float,
    max_wait_seconds: float,
    may_wait: Callable[[float], bool],
    sleep: Callable[[float], None],
    timeout: float,
    retry_timeouts: bool = True,
) -> HTTPResponse:
    """Send a request, retrying 429, 5xx and network errors.

    Gives up, with the last answer or error, when the attempts run out or when
    the next wait would be longer than `max_wait_seconds`. Such a wait is never
    slept. A wait `may_wait` turns down ends the whole run instead.
    """

    attempt = 1
    while True:
        response: HTTPResponse | None = None
        error: Exception | None = None
        try:
            response = transport(url, headers, timeout)
        except (OSError, http.client.HTTPException) as raised:
            error = raised
        if response is not None and not _is_retryable_status(response.status):
            return response

        wait = _backoff_delay(response, attempt, backoff_base_seconds, backoff_factor)
        timed_out = error is not None and _is_timeout(error)
        if (
            attempt >= max_attempts
            or not wait <= max_wait_seconds
            or (timed_out and not retry_timeouts)
        ):
            if response is not None:
                return response
            kind = _RequestTimedOut if timed_out else CollectorError
            raise kind(f"request to Figma API failed: {error}") from error

        cause = (
            f"HTTP {response.status} from {urllib.parse.urlparse(url).hostname}"
            if response is not None
            else "the request timed out" if timed_out else "the request failed"
        )
        if not may_wait(wait):
            raise _WaitedEnough(cause, wait)
        if wait >= _ANNOUNCED_WAIT_SECONDS:
            _notice(
                f"waiting {math.ceil(wait)} seconds before trying again: {cause} "
                f"(attempt {attempt} of {max_attempts})"
            )
        sleep(wait)
        attempt += 1


def _file_url(base_url: str, file_key: str) -> str:
    key = urllib.parse.quote(file_key, safe="")
    return f"{base_url}/v1/files/{key}?depth=1"


def _file_metadata_url(base_url: str, file_key: str) -> str:
    key = urllib.parse.quote(file_key, safe="")
    return f"{base_url}/v1/files/{key}/meta"


def _nodes_url(base_url: str, file_key: str, node_ids: list[str], version: str) -> str:
    key = urllib.parse.quote(file_key, safe="")
    query = urllib.parse.urlencode(
        {"ids": ",".join(node_ids), "version": version, "geometry": "paths"}
    )
    return f"{base_url}/v1/files/{key}/nodes?{query}"


def _images_url(
    base_url: str, file_key: str, node_ids: list[str], version: str,
    format: str = "png", scale: float = 1,
) -> str:
    key = urllib.parse.quote(file_key, safe="")
    query = urllib.parse.urlencode(
        {
            "ids": ",".join(node_ids),
            "format": format,
            # A vector file has no size in pixels.
            **({"scale": f"{scale:g}"} if format == "png" else {}),
            "version": version,
        }
    )
    return f"{base_url}/v1/images/{key}?{query}"


def _batches(node_ids: list[str], url_for: Callable[[list[str]], str]) -> list[list[str]]:
    """Group node ids so that each group's request URL stays short enough."""

    batches: list[list[str]] = []
    for node_id in node_ids:
        if batches and len(url_for([*batches[-1], node_id])) <= MAX_URL_LENGTH:
            batches[-1].append(node_id)
        else:
            batches.append([node_id])
    return batches


def _parse_payload(body: bytes) -> tuple[dict[str, Any] | None, str | None]:
    """A response body as an object, or the reason it cannot be used."""

    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "response is not valid JSON"
    if not isinstance(data, dict):
        return None, "response is not a JSON object"
    if data.get("err"):
        return None, f"figma api error: {data['err']}"
    return data, None


def _usable_version(value: Any) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    return str(value) or None


def _response_version(body: bytes) -> str | None:
    """The top-level `version` a nodes response reports, or None if absent."""

    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    value = data.get("version")
    if value is None or value == "":
        return None
    return str(value)


def _validate_node_payload(
    body: bytes, node_id: str, pinned_version: str | None = None
) -> tuple[bool, str | None]:
    """Check one node's evidence.

    When the response names its own `version`, it must equal the version this
    run pinned: the request asked for that version, and an answer from another
    one means the evidence is not what the manifest claims. A response without
    the field is not a failure; the caller records it as unknown.
    """

    data, reason = _parse_payload(body)
    if data is None:
        return False, reason
    nodes = data.get("nodes")
    if not isinstance(nodes, dict) or nodes.get(node_id) is None:
        return False, f"node {node_id} missing from response"
    node = nodes[node_id]
    document = node.get("document") if isinstance(node, dict) else None
    if not isinstance(document, dict):
        return False, f"the response for node {node_id} has no document"
    if document.get("id") != node_id:
        return False, (
            f"the response for node {node_id} holds another node, "
            f"{document.get('id')!r}"
        )
    reported = _response_version(body)
    if pinned_version is not None and reported is not None:
        if reported != str(pinned_version):
            return (
                False,
                f"response version {reported} does not match the pinned "
                f"file version {pinned_version}",
            )
    return True, None


_JSON_SPACE = re.compile(r"[ \t\n\r]*")


def _raw_members(text: str) -> dict[str, str]:
    """The members of a valid JSON object, each value as its original text."""

    def skip(index: int) -> int:
        return _JSON_SPACE.match(text, index).end()

    decoder = json.JSONDecoder()
    members: dict[str, str] = {}
    index = skip(skip(0) + 1)  # past "{"
    while text[index] != "}":
        key, index = decoder.raw_decode(text, index)
        index = skip(skip(index) + 1)  # past ":"
        _, end = decoder.raw_decode(text, index)
        members[key] = text[index:end]
        index = skip(end)
        if text[index] == ",":
            index = skip(index + 1)
    return members


def _slice_nodes_response(body: bytes) -> tuple[dict[str, bytes], str | None]:
    """Cut a response for several nodes into one response per node.

    Each piece has every top-level field of the response and a `nodes` map with
    that one node. Values are copied as text, not parsed and written again, so
    a piece holds exactly what Figma sent.
    """

    data, reason = _parse_payload(body)
    if data is None:
        return {}, reason
    if not isinstance(data.get("nodes"), dict):
        return {}, "response has no nodes map"
    fields = _raw_members(body.decode("utf-8"))
    nodes = _raw_members(fields.pop("nodes"))
    shared = "".join(f"{json.dumps(key)}:{value}," for key, value in fields.items())
    return {
        node_id: f'{{{shared}"nodes":{{{json.dumps(node_id)}:{value}}}}}'.encode("utf-8")
        for node_id, value in nodes.items()
    }, None


def _validate_images_payload(
    body: bytes, pinned_version: str
) -> tuple[dict[str, Any] | None, str | None]:
    data, reason = _parse_payload(body)
    if data is None:
        return None, reason
    images = data.get("images")
    if not isinstance(images, dict):
        return None, "response has no images map"
    # Figma does not document a version here; hold it to the pin if it is sent.
    reported = _response_version(body)
    if reported is not None and reported != pinned_version:
        return None, (
            f"images response version {reported} does not match the pinned "
            f"file version {pinned_version}"
        )
    return images, None


def _validate_image_payload(body: bytes) -> str | None:
    if len(body) > MAX_IMAGE_BYTES:
        return "rendered image exceeds the configured byte limit"
    try:
        check_png_header(body, "rendered image")
    except ValueError as error:
        return str(error)
    return None


def _validate_image_url(value: str, token: str) -> None:
    """Check scheme/credential hygiene on a temporary Figma render URL.

    Rendered-image URLs are pre-signed storage links on a host Figma picks
    per-request, so — unlike `_validate_figma_api_url` — this cannot pin a
    single hostname. It still refuses non-https, embedded credentials and an
    address with the Figma token in it.
    """

    _refuse_token_in_url(value, token)
    parsed = urllib.parse.urlparse(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise CollectorError(
            "Only https rendered-image URLs without embedded credentials are allowed"
        )


class _RenderedImageRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, token: str):
        self._token = token

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_image_url(newurl, self._token)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def default_image_transport(
    url: str, headers: dict[str, str], timeout: float, token: str = ""
) -> HTTPResponse:
    """Download a temporary rendered-image URL. Never sends the Figma token.

    The URL's host is not api.figma.com, so this never reuses `default_transport`
    or its headers — a bearer token has no business leaving api.figma.com.
    `token` is only for refusing an address or a redirect that contains it.
    """

    _validate_image_url(url, token)
    request = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(_RenderedImageRedirectHandler(token))
    try:
        with opener.open(request, timeout=timeout) as response:
            _validate_image_url(response.geturl(), token)
            content_length = response.headers.get("Content-Length")
            if content_length is not None:
                try:
                    oversized = int(content_length) > MAX_IMAGE_BYTES
                except ValueError:
                    oversized = False
                if oversized:
                    raise CollectorError(
                        "rendered image exceeds the configured byte limit"
                    )
            chunks = []
            received = 0
            while True:
                chunk = response.read(min(64 * 1024, MAX_IMAGE_BYTES - received + 1))
                if not chunk:
                    break
                received += len(chunk)
                if received > MAX_IMAGE_BYTES:
                    raise CollectorError(
                        "rendered image exceeds the configured byte limit"
                    )
                chunks.append(chunk)
            return HTTPResponse(
                response.status, dict(response.headers), b"".join(chunks)
            )
    except urllib.error.HTTPError as error:
        return HTTPResponse(error.code, dict(error.headers or {}), error.read())


@dataclass
class _Run:
    """What one `collect` has so far: enough to write a manifest at any moment."""

    file_info: dict[str, Any]
    expected_ids: list[str]
    # The manifest on disk, if it describes this file and version.
    reusable: dict[str, Any] | None
    # The manifest on disk, if it describes another. None once replaced.
    replaced: dict[str, Any] | None
    per_node: dict[str, Any] = field(default_factory=dict)
    reasons: dict[str, str] = field(default_factory=dict)
    images: dict[str, Any] = field(default_factory=dict)
    image_reasons: dict[str, str] = field(default_factory=dict)
    # Accepted by an earlier run at this version, but not asked for now. Kept,
    # because asking again costs a request the plan may not have.
    kept: dict[str, Any] = field(default_factory=dict)
    # Received, but not on disk yet.
    unsaved: dict[Path, bytes] = field(default_factory=dict)

    @property
    def version(self) -> str:
        return self.file_info["fileVersion"]

    @property
    def collected_ids(self) -> list[str]:
        return [
            node_id
            for node_id in self.expected_ids
            if node_id in self.per_node and node_id not in self.reasons
        ]

    @property
    def must_keep_replaced(self) -> bool:
        """The directory holds good evidence and this run has none to replace it."""

        return bool(_accepted_entries(self.replaced)) and not self.collected_ids


def _staged_path(path: Path, sha256: str) -> Path:
    """Where a file waits until the manifest that records it is on disk."""

    return path.with_name(f".{path.name}.{sha256[:16]}.new")


def _write_new(path: Path, body: bytes) -> None:
    """Create a file. Whatever held the name, a link included, is let go first."""

    path.unlink(missing_ok=True)
    with path.open("xb") as file:
        file.write(body)


def _set_aside(path: Path) -> None:
    """Move a file this tool did not write out of the way, over nothing."""

    names = (path.with_name(f"{path.name}.{number}.kept") for number in itertools.count(1))
    aside = next(name for name in names if not os.path.lexists(name))
    path.rename(aside)
    _notice(
        f"{path.name} was not written by this tool; it is now {aside.name} "
        "in the same directory"
    )


def _accepted_entries(manifest: dict[str, Any] | None) -> dict[str, Any]:
    """The nodes a manifest holds good evidence for, asked for last or before."""

    if manifest is None:
        return {}
    per_node, kept = manifest.get("perNode"), manifest.get("keptNodes")
    entries = dict(kept) if isinstance(kept, dict) else {}
    if isinstance(per_node, dict):
        collected = manifest.get("collectedNodeIds") or []
        entries.update((key, per_node[key]) for key in collected if key in per_node)
    return {key: entry for key, entry in entries.items() if isinstance(entry, dict)}


def _recorded_files(manifest: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Every file entry of a manifest: node evidence and images, kept ones too."""

    groups = [(manifest or {}).get(key) for key in ("perNode", "keptNodes")]
    return [
        item
        for group in groups
        for entry in (group.values() if isinstance(group, dict) else ())
        if isinstance(entry, dict)
        for item in (entry, entry.get("image"))
        if isinstance(item, dict) and isinstance(item.get("path"), str)
    ]


@contextlib.contextmanager
def _only_run_in(directory: Path) -> Iterator[None]:
    """Hold a directory for one run; the system lets go when the process ends."""

    if fcntl is None:
        yield
        return
    held = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(held)
        raise CollectorError(
            f"Another run is writing to {directory}. Wait for it to finish, "
            "or use another output directory"
        ) from None
    except OSError as error:
        _notice(
            f"{directory} cannot be locked ({error.strerror}); do not start a second "
            "run on it before this one ends"
        )
    try:
        yield
    finally:
        os.close(held)


class FigmaCollector:
    def __init__(self, options: CollectOptions):
        self.options = options
        self.output_dir = options.output_dir.resolve()
        self.transport = options.transport or default_transport
        self.image_transport = options.image_transport or self._default_image_transport
        self._token = ""
        self._headers: dict[str, str] = {}
        # Set once something ends the run; nothing is requested after that.
        self._stopped: _RunStopped | None = None
        self._waited = 0.0
        # Path and hash of the files this tool is known to have put here.
        self._own_files: set[tuple[Path, str]] = set()

    def collect(self) -> dict[str, Any]:
        """Pin the file version, then fetch what is not on disk at that version.

        Progress is saved after every request that brought something, so a run
        that is killed leaves a manifest the next one continues from. Evidence
        of another file or version stays until the first node of this one is
        accepted.
        """

        self._sign_in()
        expected_ids = _resolve_expected_node_ids(
            self.options.node_ids, self.options.manifest_path
        )
        if not expected_ids:
            raise CollectorError(
                "No expected node ids provided (use --node-ids and/or --manifest)"
            )

        refuse_escaping_outputs(self.output_dir, _OUTPUTS)
        for name in ("rest", *map(str, _EVIDENCE_DIRECTORIES)):
            if (self.output_dir / name).is_symlink():
                raise CollectorError(f"{name} in the output directory is a link")
        nodes_dir = resolve_within(self.output_dir, "rest/nodes", label="nodes directory")
        nodes_dir.mkdir(parents=True, exist_ok=True)
        ensure_gitignore_all(self.output_dir, ("rest",))
        with _only_run_in(self.output_dir / "rest"):
            return self._collect(expected_ids)

    def _sign_in(self) -> None:
        token = resolve_token(self.options.token_file)
        self._token = token
        self._headers = {"X-Figma-Token": token, "Accept": "application/json"}
        self._stopped = None
        self._waited = 0.0
        if token in self.options.file_key:
            raise CollectorError("The file key contains the Figma token")

    def _collect(self, expected_ids: list[str]) -> dict[str, Any]:
        file_info = self._look_up_file()
        previous = self._load_previous_manifest()
        self._own_files = {
            (self.output_dir / item["path"], str(item.get("sha256")))
            for item in _recorded_files(previous)
        }
        # Version numbers are only comparable inside one file.
        same = (
            previous is not None
            and previous.get("fileKey") == self.options.file_key
            and str(previous.get("fileVersion")) == file_info["fileVersion"]
        )
        run = _Run(
            file_info,
            expected_ids,
            reusable=previous if same else None,
            replaced=None if same else previous,
        )
        run.kept = {
            node_id: entry
            for node_id, entry in _accepted_entries(run.reusable).items()
            if node_id not in expected_ids
        }
        to_fetch: list[str] = []
        for node_id in expected_ids:
            entry = self._reuse_node(node_id, run)
            if entry is None:
                to_fetch.append(node_id)
            else:
                run.per_node[node_id] = entry
            # Also when no images were asked for, so the manifest keeps them.
            image = self._reuse_image(node_id, run)
            if image is not None:
                run.images[node_id] = image
        self._fetch_nodes(to_fetch, run)
        if run.must_keep_replaced:
            raise CollectorError(self._nothing_collected(run))
        if self.options.include_images:
            self._collect_images(run)
        return self._save(run, finished=True)

    def _nothing_collected(self, run: _Run) -> str:
        why = ""
        if self._stopped is None:
            failed = [f"{node_id}: {reason}" for node_id, reason in run.reasons.items()]
            why = " (" + "; ".join(failed[:3])
            why += f"; and {len(failed) - 3} more)" if len(failed) > 3 else ")"
            # A reason can quote the server; keep control characters off the terminal.
            why = "".join(
                character if character.isprintable() else "?"
                for character in self._without_token(why)
            )
        return (
            f"Nothing was collected{why}. The evidence an earlier run left in "
            f"this directory (file {run.replaced.get('fileKey')}, "
            f"version {run.replaced.get('fileVersion')}) is unchanged."
        )

    def _manifest(self, run: _Run, finished: bool) -> dict[str, Any]:
        collected_ids = run.collected_ids
        per_node = {
            node_id: dict(run.per_node[node_id])
            for node_id in run.expected_ids
            if node_id in run.per_node
        }
        for node_id in collected_ids:
            if node_id in run.images:
                per_node[node_id]["image"] = run.images[node_id]
        manifest = {
            "fileKey": self.options.file_key,
            **run.file_info,
            "expectedNodeIds": run.expected_ids,
            "collectedNodeIds": collected_ids,
            "perNode": per_node,
            "complete": finished and collected_ids == run.expected_ids,
            "failures": [
                {"id": node_id, "reason": run.reasons[node_id]}
                for node_id in run.expected_ids
                if node_id in run.reasons
            ],
            # Nodes whose response did not state its own version, so the pin
            # could be requested but not confirmed. Not a failure.
            "versionUnconfirmedNodeIds": [
                node_id
                for node_id, entry in per_node.items()
                if entry["responseVersion"] is None
            ],
        }
        if run.kept:
            manifest["keptNodes"] = run.kept
        if self.options.include_images:
            manifest["imagesComplete"] = finished and all(
                "image" in per_node.get(node_id, {}) for node_id in run.expected_ids
            )
            # Only images of collected nodes: a node that failed is in `failures`.
            manifest["imageFailures"] = [
                {"id": node_id, "reason": run.image_reasons[node_id]}
                for node_id in collected_ids
                if node_id in run.image_reasons
            ]
        return self._without_token(manifest)

    def _save(self, run: _Run, *, finished: bool = False) -> dict[str, Any]:
        """Put what arrived, and a manifest that records it, on disk.

        New files are first written beside the old ones, then the manifest is
        replaced, then the new files take their names. Killed before the
        manifest, the earlier evidence is whole; killed after it, the next run
        finds the waiting files by the recorded hash (`_recorded_bytes`).
        """

        manifest = self._manifest(run, finished)
        staged = []
        for path, body in run.unsaved.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            waiting = _staged_path(path, hashlib.sha256(body).hexdigest())
            _write_new(waiting, body)
            staged.append((waiting, path))
        manifest_path = self.output_dir / _MANIFEST
        # Named per process, so two runs never write into one file.
        temporary = manifest_path.with_name(f".{manifest_path.name}.{os.getpid()}.new")
        text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
        _write_new(temporary, text.encode("utf-8"))
        os.replace(temporary, manifest_path)
        for waiting, path in staged:
            self._take_name(waiting, path)
        run.unsaved.clear()
        if run.replaced is not None:
            self._remove_replaced_evidence(run.replaced, manifest)
            run.replaced = None
        return manifest

    def _take_name(self, waiting: Path, path: Path) -> None:
        """Give a finished file its name. A file of unknown origin there is kept."""

        new = hashlib.sha256(waiting.read_bytes()).hexdigest()
        if path.is_file() and not path.is_symlink():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != new and (path, digest) not in self._own_files:
                _set_aside(path)
        os.replace(waiting, path)
        self._own_files.add((path, new))

    def _look_up_file(self) -> dict[str, Any]:
        """The file's current version and name.

        The metadata endpoint has a far larger request budget than the file
        endpoint, so it goes first. A token without its scope gets 403, and
        then the file endpoint answers instead. The metadata also names people
        (creator, last editor); none of that is kept.
        """

        response = self._request(
            _file_metadata_url(self.options.base_url, self.options.file_key)
        )
        if response.status < 400:
            data, _ = _parse_payload(response.body)
            info = (data or {}).get("file")
            version = _usable_version(info.get("version")) if isinstance(info, dict) else None
            if version is not None:
                touched = info.get("last_touched_at")
                return {
                    "fileName": info.get("name") if isinstance(info.get("name"), str) else None,
                    "fileVersion": version,
                    "fileVersionSource": "file-metadata",
                    "fileLastTouchedAt": touched if isinstance(touched, str) else None,
                }

        response = self._request(
            _file_url(self.options.base_url, self.options.file_key)
        )
        if response.status >= 400:
            raise CollectorError(
                f"Failed to fetch Figma file metadata: HTTP {response.status}"
            )
        data, reason = _parse_payload(response.body)
        if data is None:
            raise CollectorError(
                "Failed to fetch Figma file metadata: "
                + self._without_token(str(reason))
            )
        version = _usable_version(data.get("version"))
        if version is None:
            raise CollectorError("Figma file response did not include a version")
        return {
            "fileName": data.get("name"),
            "fileVersion": version,
            "fileVersionSource": "file",
        }

    def _evidence_path(self, name: str) -> Path:
        """A path to write to. A link at that name is replaced, never followed."""

        resolve_within(self.output_dir, name, label="evidence path")
        return self.output_dir / name

    def _node_path(self, node_id: str) -> Path:
        return self._evidence_path(f"rest/nodes/{safe_slug(node_id)}.json")

    def _image_path(self, node_id: str) -> Path:
        return self._evidence_path(f"rest/images/{safe_slug(node_id)}.png")

    def _recorded_bytes(self, path: Path, entry: Any) -> bytes | None:
        """A file an earlier run stored, if it is still what that run recorded."""

        recorded = entry.get("sha256") if isinstance(entry, dict) else None
        if not isinstance(recorded, str) or not re.fullmatch(r"[0-9a-f]{64}", recorded):
            return None
        # A run killed right after it wrote the manifest left the file waiting.
        for candidate in (path, _staged_path(path, recorded)):
            if not candidate.is_file():
                continue
            body = candidate.read_bytes()
            if hashlib.sha256(body).hexdigest() != recorded:
                continue
            if _holds_token(body, self._token):
                self._remove_recorded(entry)
                return None
            if candidate != path:
                self._take_name(candidate, path)
            return body
        return None

    def _reuse_node(self, node_id: str, run: _Run) -> dict[str, Any] | None:
        # Only a node an earlier run accepted is worth reusing. One it fetched
        # and then rejected (a wrong version, an error payload) is on disk with
        # a matching hash too, and would be rejected again forever.
        entry = _accepted_entries(run.reusable).get(node_id)
        if entry is None:
            return None
        path = self._node_path(node_id)
        body = self._recorded_bytes(path, entry)
        if (
            body is None
            or len(body) > MAX_RAW_RESPONSE_BYTES
            or not _validate_node_payload(body, node_id, run.version)[0]
        ):
            return None
        kept = {key: entry[key] for key in _SLICE_KEYS if key in entry}
        return self._node_entry(path, body, entry.get("httpStatus", 200), kept)

    def _node_entry(
        self, path: Path, body: bytes, http_status: int, slice_fields: dict[str, Any]
    ) -> dict[str, Any]:
        return {
            "path": str(path.relative_to(self.output_dir)),
            "sha256": hashlib.sha256(body).hexdigest(),
            "httpStatus": http_status,
            "responseVersion": _response_version(body),
            **slice_fields,
        }

    def _fetch_nodes(self, node_ids: list[str], run: _Run) -> None:
        """Fetch nodes with as few requests as Figma accepts.

        Fills `run.per_node` with what was stored and `run.reasons` with why a
        node is not collected. A batch that is too much for Figma is halved
        until it is not, or until the node at fault is alone.
        """

        reasons = run.reasons

        def url_for(ids: list[str]) -> str:
            return _nodes_url(
                self.options.base_url, self.options.file_key, ids, run.version
            )

        waiting = _batches(node_ids, url_for)
        while waiting:
            batch = waiting.pop(0)
            halves = [batch[: len(batch) // 2], batch[len(batch) // 2 :]]
            splittable = len(batch) > 1
            try:
                # Asking for the same large batch again would time out again.
                response = self._request(url_for(batch), retry_timeouts=not splittable)
            except _RunStopped as stopped:
                reason = self._stop(stopped)
                for node_id in [*batch, *(item for rest in waiting for item in rest)]:
                    reasons[node_id] = reason
                return
            except CollectorError as error:
                if splittable and isinstance(error, _RequestTimedOut):
                    waiting[:0] = halves
                    continue
                reasons.update(dict.fromkeys(batch, str(error)))
                continue
            if response.status >= 400:
                wait = self._refused_wait(response)
                if wait is not None:
                    reason = (
                        f"HTTP {response.status}; the server asks to wait "
                        f"{_human_duration(wait)}"
                    )
                elif splittable and response.status in _SPLITTABLE_STATUSES:
                    waiting[:0] = halves
                    continue
                else:
                    reason = f"HTTP {response.status}"
                reasons.update(dict.fromkeys(batch, reason))
                continue
            self._accept_nodes(batch, response, run)
            if not run.must_keep_replaced:
                self._save(run)

    def _stop(self, stopped: _RunStopped) -> str:
        self._stopped = stopped
        _notice(str(stopped))
        return stopped.reason

    def _refused_wait(self, response: HTTPResponse) -> float | None:
        """The wait a response asked for, when it is above the cap."""

        wait = _retry_after_seconds(response.headers)
        if wait is None or wait <= self.options.max_wait_seconds:
            return None
        return wait

    def _accept_nodes(
        self, batch: list[str], response: HTTPResponse, run: _Run
    ) -> None:
        """Make one evidence file per node and check each on its own."""

        if len(batch) == 1:
            bodies, reason, slice_fields = {batch[0]: response.body}, None, {}
        else:
            bodies, reason = _slice_nodes_response(response.body)
            slice_fields = {
                "slice": True,
                "fullResponseSha256": hashlib.sha256(response.body).hexdigest(),
            }
        for node_id in batch:
            body = bodies.get(node_id)
            if body is None:
                run.reasons[node_id] = (
                    reason or f"node {node_id} missing from response"
                )
                continue
            if _holds_token(body, self._token):
                run.reasons[node_id] = _TOKEN_IN_BODY
                continue
            if len(body) > MAX_RAW_RESPONSE_BYTES:
                run.reasons[node_id] = (
                    f"the answer for node {node_id} is larger than "
                    f"{MAX_RAW_RESPONSE_BYTES // 2**20} MB; collect smaller parts of it"
                )
                continue
            path = self._node_path(node_id)
            run.unsaved[path] = body
            run.per_node[node_id] = self._node_entry(
                path, body, response.status, slice_fields
            )
            valid, problem = _validate_node_payload(body, node_id, run.version)
            if not valid:
                run.reasons[node_id] = str(problem)

    def _without_token(self, value: Any) -> Any:
        """Last guard before a write: an API error text may echo the request."""

        if isinstance(value, str):
            value = value.replace(self._token, "[token removed]")
            if _holds_token(value, self._token):
                return "[text removed: it spelled the Figma token]"
            return value
        if isinstance(value, list):
            return [self._without_token(item) for item in value]
        if isinstance(value, dict):
            return {key: self._without_token(item) for key, item in value.items()}
        return value

    def _remove_replaced_evidence(
        self, previous: dict[str, Any], current: dict[str, Any]
    ) -> None:
        """Drop files an earlier file or version left in this directory."""

        kept = {Path(item["path"]) for item in _recorded_files(current)}
        for item in _recorded_files(previous):
            if Path(item["path"]) not in kept:
                self._remove_recorded(item)

    def _remove_recorded(self, entry: dict[str, Any]) -> None:
        """Delete a file an earlier run wrote, if it surely still is that file.

        It has to be where this collector writes, a regular file reached
        through no link, with the recorded SHA-256. Anything else is the
        user's own.
        """

        relative = Path(str(entry.get("path")))
        if relative.parent not in _EVIDENCE_DIRECTORIES:
            return
        path = self.output_dir / relative
        try:
            if any(
                step.is_symlink() for step in (path, path.parent, path.parent.parent)
            ) or not path.is_file():
                return
            if hashlib.sha256(path.read_bytes()).hexdigest() == entry.get("sha256"):
                path.unlink()
        except (OSError, ValueError):
            return

    def _collect_images(self, run: _Run) -> None:
        """Render every collected node to a PNG pinned to the collected version.

        Node evidence and rendered images are independent proofs: a failure
        here never touches `collectedNodeIds`/`complete`. An image an earlier
        run stored at this same version is kept, and only the rest is asked
        for. The pinned `version` query param is never dropped and retried
        unpinned: any failure fetching the mapping (including a rejected
        `version`) fails the request's whole batch loudly instead of silently
        falling back.
        """

        missing = [
            node_id for node_id in run.collected_ids if node_id not in run.images
        ]
        for batch in _batches(missing, lambda ids: self._images_url(ids, run.version)):
            urls, reason = self._rendered_image_urls(
                self._images_url(batch, run.version), run.version
            )
            for node_id in batch:
                body = None
                if urls is not None:
                    body, reason = self._download_image(urls.get(node_id))
                if body is None:
                    run.image_reasons[node_id] = str(reason)
                    continue
                path = self._image_path(node_id)
                run.unsaved[path] = body
                run.images[node_id] = self._image_entry(path, body)
                self._save(run)

    def _reuse_image(self, node_id: str, run: _Run) -> dict[str, Any] | None:
        entry = (_accepted_entries(run.reusable).get(node_id) or {}).get("image")
        path = self._image_path(node_id)
        body = self._recorded_bytes(path, entry)
        if body is None or _validate_image_payload(body) is not None:
            return None
        return self._image_entry(path, body)

    def _image_entry(self, path: Path, body: bytes) -> dict[str, Any]:
        return {
            "path": str(path.relative_to(self.output_dir)),
            "sha256": hashlib.sha256(body).hexdigest(),
        }

    def _images_url(self, node_ids: list[str], file_version: str) -> str:
        return _images_url(
            self.options.base_url, self.options.file_key, node_ids, file_version
        )

    def _rendered_image_urls(
        self, url: str, file_version: str
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Ask Figma to render nodes; None and the reason when it did not."""

        if self._stopped is not None:
            return None, self._stopped.reason
        try:
            response = self._request(url)
        except _RunStopped as stopped:
            return None, self._stop(stopped)
        except CollectorError as error:
            return None, str(error)
        if response.status >= 400:
            return None, f"HTTP {response.status}"
        return _validate_images_payload(response.body, file_version)

    def _download_image(self, image_url: Any) -> tuple[bytes | None, str | None]:
        if self._stopped is not None:
            return None, self._stopped.reason
        if not image_url or not isinstance(image_url, str):
            return None, "no rendered image returned for node"
        try:
            _validate_image_url(image_url, self._token)
            response = self._send(
                self.image_transport,
                image_url,
                {"User-Agent": f"exact-design-spec/{__version__}"},
            )
        except _RunStopped as stopped:
            return None, self._stop(stopped)
        except ValueError as error:
            return None, str(error)
        if response.status >= 400:
            return None, f"HTTP {response.status}"
        problem = self._body_problem(response.body)
        return (None, problem) if problem is not None else (response.body, None)

    def _body_problem(self, body: bytes) -> str | None:
        return _TOKEN_IN_BODY if _holds_token(body, self._token) else self._image_problem(body)

    def _image_problem(self, body: bytes) -> str | None:
        return _validate_image_payload(body)

    def _default_image_transport(
        self, url: str, headers: dict[str, str], timeout: float
    ) -> HTTPResponse:
        return default_image_transport(url, headers, timeout, self._token)

    def _load_previous_manifest(self) -> dict[str, Any] | None:
        try:
            manifest = read_json(self.output_dir / _MANIFEST)
        except (OSError, ValueError):  # missing, cut off, or not text
            return None
        return manifest if isinstance(manifest, dict) else None

    def _request(self, url: str, *, retry_timeouts: bool = True) -> HTTPResponse:
        """Ask the Figma API. Raises `_RunStopped` when a 429 is final."""

        response = self._send(
            self.transport, url, self._headers, retry_timeouts=retry_timeouts
        )
        if response.status == 429:
            raise _LimitReached(response.headers, self._token)
        return response

    def _send(
        self,
        transport: Transport,
        url: str,
        headers: dict[str, str],
        *,
        retry_timeouts: bool = True,
    ) -> HTTPResponse:
        def may_wait(seconds: float) -> bool:
            return self._waited + seconds <= MAX_TOTAL_WAIT_SECONDS

        def sleep(seconds: float) -> None:
            self._waited += seconds
            self.options.sleep(seconds)

        try:
            return _request_with_retry(
                transport,
                url,
                headers,
                max_attempts=self.options.max_attempts,
                backoff_base_seconds=self.options.backoff_base_seconds,
                backoff_factor=self.options.backoff_factor,
                max_wait_seconds=self.options.max_wait_seconds,
                may_wait=may_wait,
                sleep=sleep,
                timeout=self.options.timeout_seconds,
                retry_timeouts=retry_timeouts,
            )
        except CollectorError as error:
            # A network error can quote the request it failed on.
            if not _holds_token(str(error), self._token):
                raise
            raise type(error)(self._without_token(str(error))) from None
