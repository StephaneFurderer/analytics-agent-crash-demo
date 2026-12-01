"""The context inspector: see what nao sends to the model.

`Proxy` is a local logging proxy on 127.0.0.1. `demo chat --inspect` points nao's base URL at it. It accepts any
request on any path, forwards it unchanged to the Route's real base URL (same path, so the `/v1` difference between
Anthropic and OpenRouter still works), streams the response back as it arrives (SSE), and logs each request body,
with the response's token usage, as one JSON file in `inspect/` (git-ignored), plus a readable Markdown file for each
Messages request, and prints one line per request with the file's name. The key never reaches a log: the
`x-api-key` and `authorization` headers are not logged, and their values are scrubbed from anything that is.
The one change to a forwarded request: `Accept-Encoding: identity`, so the proxy can read the usage it logs.

nao's chat server (nao-core 0.4.x, AI SDK) calls `<base URL>/messages`; its binary also builds `<base URL>/models/`
URLs. Everything is forwarded and logged, but `demo inspect` shows only Messages requests.
"""

from __future__ import annotations

import http.client
import json
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import count
from pathlib import Path
from urllib.parse import urlsplit

REPO_ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = REPO_ROOT / "inspect"
DEFAULT_PORT = 8787
SECRET_HEADERS = {"x-api-key", "authorization"}
# Per-connection headers (RFC 9110 section 7.6.1): the proxy sets its own for each leg.
HOP_BY_HOP = {"connection", "keep-alive", "proxy-connection", "transfer-encoding", "te", "trailer", "upgrade",
              "host", "content-length"}
REDACTED = "[redacted]"


class Proxy:
    """Forward every request to `upstream` (a base URL), logging each one into `log_dir`.

    Use as a context manager; `base_url` is what nao should use instead of `upstream`. `port=0` picks a free port.
    """

    def __init__(self, upstream: str, log_dir: Path = LOG_DIR, port: int = DEFAULT_PORT):
        self.upstream = urlsplit(upstream)
        if not self.upstream.hostname:
            raise ValueError(f"Not a base URL: {upstream}")
        self._host: str = self.upstream.hostname
        self.log_dir = log_dir
        self._server = ThreadingHTTPServer(("127.0.0.1", port), _handler(self))
        self._server.daemon_threads = True
        self._numbers = count(1)
        self._lock = threading.Lock()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_port}{self.upstream.path.rstrip('/')}"

    def __enter__(self) -> Proxy:
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc) -> None:
        self._server.shutdown()
        self._server.server_close()

    def _connect(self) -> http.client.HTTPConnection:
        kind = http.client.HTTPSConnection if self.upstream.scheme == "https" else http.client.HTTPConnection
        return kind(self._host, self.upstream.port, timeout=600)

    def _log(self, record: dict, secrets: list[str]) -> Path:
        text = json.dumps(record, indent=2, ensure_ascii=False)
        for secret in secrets:
            text = text.replace(secret, REDACTED)
        with self._lock:
            number = next(self._numbers)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        self.log_dir.mkdir(parents=True, exist_ok=True)
        path = self.log_dir / f"{stamp}-{number:04d}.json"
        path.write_text(text)
        scrubbed = json.loads(text)  # the Markdown is built from the scrubbed record, so it can't hold the key either
        line = f"[inspect] {record['method']} {record['path']} -> {record['status']}"
        if _is_messages(path):
            page = path.with_suffix(".md")
            page.write_text(markdown(scrubbed))
            line += f"  {page.relative_to(self.log_dir.parent)}{_tokens(scrubbed, '  ')}"
        print(line, flush=True)
        return path


def _handler(proxy: Proxy) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _forward(self) -> None:
            body = self._body()
            headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP_BY_HOP}
            # Ask for an uncompressed answer, so the proxy can read the usage it logs; the body is not changed.
            headers["Accept-Encoding"] = "identity"
            secrets = [v.split(" ", 1)[-1] for k, v in self.headers.items() if k.lower() in SECRET_HEADERS]

            status, received = None, b""
            upstream = proxy._connect()
            try:
                try:
                    upstream.request(self.command, self.path, body=body or None, headers=headers)
                    response = upstream.getresponse()
                except OSError as problem:
                    status, received = 502, f"Context inspector: upstream unreachable ({problem})".encode()
                    self._answer(status, received)
                else:
                    status = response.status
                    received = self._relay(response)
            finally:
                upstream.close()
                # Logged even when the chat stops mid-answer: the request is what the inspector is for.
                proxy._log(_record(self.command, self.path, self.headers, body, status, received), secrets)

        def _body(self) -> bytes:
            if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
                body = bytearray()
                while size := int(self.rfile.readline().split(b";")[0].strip() or b"0", 16):
                    body += self.rfile.read(size)
                    self.rfile.readline()
                while self.rfile.readline() not in (b"\r\n", b"\n", b""):
                    pass  # trailers
                return bytes(body)
            length = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(length) if length else b""

        def _answer(self, status: int, text: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(text)))
            self.end_headers()
            self.wfile.write(text)

        def _relay(self, response: http.client.HTTPResponse) -> bytes:
            """Send the upstream response back as it arrives; return its body for the log."""
            self.send_response(response.status, response.reason)
            for k, v in response.getheaders():
                if k.lower() not in HOP_BY_HOP:
                    self.send_header(k, v)
            if self.command == "HEAD" or response.status in (204, 304) or 100 <= response.status < 200:
                if response.status not in (204, 304):
                    self.send_header("Content-Length", "0")
                self.end_headers()
                return response.read()
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            received = bytearray()
            while chunk := response.read1(65536):
                received += chunk
                self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
            return bytes(received)

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_HEAD = _forward

        def log_message(self, format: str, *args) -> None:
            pass  # nothing on screen: the chat keeps the terminal

    return Handler


def _record(method: str, path: str, headers, body: bytes, status: int | None, response: bytes) -> dict:
    """What the log keeps of one exchange: the request body and the response's usage, never a secret header."""
    try:
        request = json.loads(body) if body else None
    except ValueError:
        request = body.decode("utf-8", "replace")
    return {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "method": method,
        "path": path,
        "request_headers": {k: v for k, v in headers.items() if k.lower() not in SECRET_HEADERS},
        "request": request,
        "status": status,
        "usage": _usage(response),
    }


def _usage(response: bytes) -> dict | None:
    """The token usage in a Messages response, plain JSON or an SSE stream (message_start, then message_delta)."""
    text = response.decode("utf-8", "replace")
    try:
        found = json.loads(text).get("usage")
        return found if isinstance(found, dict) else None
    except (ValueError, AttributeError):
        pass
    usage: dict = {}
    for line in text.splitlines():
        if not line.startswith("data:"):
            continue
        try:
            event = json.loads(line[5:])
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        usage.update((event.get("message") or {}).get("usage") or {})
        usage.update(event.get("usage") or {})
    return usage or None


# --- `demo inspect`: read what the proxy logged ---------------------------------------------------------------


class NothingCaptured(Exception):
    """No Messages request logged yet; the message says how to capture one."""


@dataclass(frozen=True)
class Item:
    label: str
    text: str

    @property
    def size(self) -> int:
        return len(self.text)


@dataclass(frozen=True)
class Part:
    title: str
    items: list[Item]

    @property
    def size(self) -> int:
        return sum(item.size for item in self.items)


def captured(log_dir: Path = LOG_DIR) -> list[Path]:
    """The logged Messages requests, oldest first (other endpoints are forwarded and logged, but not shown)."""
    paths = sorted(log_dir.glob("*.json")) if log_dir.is_dir() else []
    return [p for p in paths if _is_messages(p)]


def _is_messages(path: Path) -> bool:
    try:
        record = json.loads(path.read_text())
    except (OSError, ValueError):
        return False  # a truncated or hand-edited file: skip it rather than fail the whole view
    return isinstance(record, dict) and urlsplit(str(record.get("path", ""))).path.endswith("/messages")


def pick(log_dir: Path, number: int | None = None) -> Path:
    """Request `number` (1 = oldest, as `--all` lists them), or the latest one."""
    paths = captured(log_dir)
    if not paths:
        raise NothingCaptured(f"No Messages request captured in {log_dir}. Run `uv run demo chat --inspect`, ask a "
                              "question, then run `uv run demo inspect` again.")
    if number is None:
        return paths[-1]
    if not 1 <= number <= len(paths):
        raise NothingCaptured(f"No request {number}: {len(paths)} captured (see `uv run demo inspect --all`).")
    return paths[number - 1]


def listing(log_dir: Path) -> str:
    """One line per captured Messages request: number, time, path, sizes and input tokens."""
    lines = []
    for number, path in enumerate(captured(log_dir), 1):
        record = json.loads(path.read_text())
        sizes = ", ".join(f"{part.title.lower()} {part.size:,}" for part in parts(record))
        lines.append(f"{number:>3}  {record['time']}  {record['path']}  {sizes} chars{_tokens(record, ', ')}")
    return "\n".join(lines) + "\n"


def parts(record: dict, full: bool = False) -> list[Part]:
    """The request split into what the model gets: the system prompt, the tool definitions, the messages."""
    request = record.get("request")
    request = request if isinstance(request, dict) else {}
    system = request.get("system") or ""
    system_items = [Item("", system)] if isinstance(system, str) else [Item("", _text(b)) for b in system]
    tools = [Item(t.get("name", "?"), _tool(t, full)) for t in request.get("tools") or []]
    messages = [Item(_role(m), "\n".join(_text(b) for b in _blocks(m.get("content")))) for m in
                request.get("messages") or []]
    return [Part("System prompt", system_items), Part("Tools", tools), Part("Messages", messages)]


def describe(record: dict, full: bool = False) -> str:
    """The request as text for the terminal: each part under a heading, with its size."""
    out = [f"{record.get('time')}  {record.get('method')} {record.get('path')}  "
           f"model {_model(record)}{_tokens(record, '  ')}", ""]
    for number, part in enumerate(parts(record, full), 1):
        count = f"{len(part.items)}, " if part.title != "System prompt" else ""
        out.append(f"=== {number}. {part.title} ({count}{part.size:,} chars) ===")
        for item in part.items:
            if item.label:
                out.append(f"--- {item.label} ({item.size:,} chars)")
            out.append(item.text)
        out.append("")
    return "\n".join(out)


def html_page(record: dict, full: bool = False) -> str:
    """The same view as a standalone HTML page, one collapsible section per part, for recording."""
    sections = []
    for number, part in enumerate(parts(record, full), 1):
        items = "".join(
            f"<details{' open' if part.title != 'Tools' else ''}><summary>{escape(i.label or part.title)} "
            f"<small>{i.size:,} chars</small></summary><pre>{escape(i.text)}</pre></details>" for i in part.items)
        sections.append(f"<section><h2>{number}. {escape(part.title)} <small>{len(part.items)} items, "
                        f"{part.size:,} chars</small></h2>{items}</section>")
    title = escape(f"{record.get('time')} {record.get('path')}{_tokens(record, ', ')}")
    return (f"<!doctype html><meta charset=utf-8><title>What nao sends: {title}</title><style>{_CSS}</style>"
            f"<h1>What nao sends to the model</h1><p>{title}</p>{''.join(sections)}")


def markdown(record: dict) -> str:
    """The whole request as a Markdown file, written next to its JSON as it is captured: every part in full,
    tool schemas included, so it reads on its own in an editor."""
    out = ["# What nao sent to the model", "",
           f"- **time**: {record.get('time')}", f"- **endpoint**: {record.get('method')} {record.get('path')}",
           f"- **status**: {record.get('status')}", f"- **model**: {_model(record)}"]
    if tokens := _tokens(record, ""):
        out.append(tokens.replace("input tokens ", "- **input tokens**: ", 1))
    for number, part in enumerate(parts(record, full=True), 1):
        count = f"{len(part.items)}, " if part.title != "System prompt" else ""
        out += ["", f"## {number}. {part.title} ({count}{part.size:,} chars)"]
        for item in part.items:
            if item.label:
                out += ["", f"### {item.label} ({item.size:,} chars)"]
            out += ["", _fenced(item.text)]
    return "\n".join(out) + "\n"


def _fenced(text: str) -> str:
    """`text` in a code fence longer than any backtick run inside it, so its own Markdown can't break out."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{text}\n{fence}"


_CSS = ("body{font:16px/1.5 system-ui,sans-serif;max-width:70rem;margin:2rem auto;padding:0 1rem}"
        "small{color:#666;font-weight:normal}pre{white-space:pre-wrap;background:#f6f6f6;padding:.75rem}"
        "summary{cursor:pointer;font-weight:600}section{margin-bottom:2rem}")


def _model(record: dict) -> str:
    request = record.get("request")
    return str(request.get("model", "?")) if isinstance(request, dict) else "?"


def _tokens(record: dict, sep: str) -> str:
    """The input tokens the response reported (uncached + cache read + cache write), if it reported any."""
    usage = record.get("usage") or {}
    if "input_tokens" not in usage:
        return ""
    fresh, read, write = (usage.get(k) or 0 for k in
                          ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    return f"{sep}input tokens {fresh + read + write:,} ({fresh:,} uncached, {read:,} cache read, {write:,} cache write)"


def _tool(tool: dict, full: bool) -> str:
    description = tool.get("description") or ""
    if not full:
        return description
    schema = {k: v for k, v in tool.items() if k not in ("name", "description")}
    return f"{description}\n{json.dumps(schema, indent=2, ensure_ascii=False)}"


def _blocks(content) -> list:
    return [content] if isinstance(content, str) else list(content or [])


def _role(message: dict) -> str:
    blocks = _blocks(message.get("content"))
    if message.get("role") == "user" and blocks and all(isinstance(b, dict) and b.get("type") == "tool_result"
                                                        for b in blocks):
        return "tool results"
    return message.get("role", "?")


def _text(block: str | dict) -> str:
    """A content block as readable text."""
    if not isinstance(block, dict):
        return str(block)
    kind = block.get("type")
    if kind == "text":
        return block.get("text", "")
    if kind == "tool_use":
        return f"[tool call {block.get('name')}] {json.dumps(block.get('input'), ensure_ascii=False)}"
    if kind == "tool_result":
        return f"[tool result] {''.join(_text(b) for b in _blocks(block.get('content')))}"
    if kind in ("thinking", "redacted_thinking"):
        return f"[{kind}] {block.get('thinking', '')}"
    return f"[{kind}] {json.dumps(block, ensure_ascii=False)}"
