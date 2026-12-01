"""The context inspector: a logging proxy in front of a fake LLM upstream, and `demo inspect` on what it logged.

No real provider and no real key: the fake upstream records what reached it and answers like the Messages API.
"""

import http.client
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import pytest

from compass import cli, inspector

KEY = "sk-ant-secret-never-logged"
SSE = [
    b'event: message_start\ndata: {"type":"message_start","message":{"usage":{"input_tokens":1234,'
    b'"cache_read_input_tokens":1000,"cache_creation_input_tokens":0,"output_tokens":1}}}\n\n',
    b'event: content_block_delta\ndata: {"type":"content_block_delta","delta":{"type":"text_delta","text":"42"}}\n\n',
    b'event: message_delta\ndata: {"type":"message_delta","usage":{"output_tokens":7}}\n\n',
    b'event: message_stop\ndata: {"type":"message_stop"}\n\n',
]
MESSAGES_REQUEST = {
    "model": "claude-opus-5-5",
    "stream": True,
    "system": [{"type": "text", "text": "You are nao. Tables: policies, claims.", "cache_control": {"type": "ephemeral"}}],
    "tools": [{"name": "execute_sql", "description": "Run a SQL query on the warehouse.",
               "input_schema": {"type": "object", "properties": {"sql_query": {"type": "string"}}}}],
    "messages": [
        {"role": "user", "content": "How many policies in 2025?"},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "execute_sql",
                                           "input": {"sql_query": "SELECT count(*) FROM policies"}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "[[812]]"}]},
    ],
}


class FakeUpstream:
    """Answers any POST with the SSE stream above, waiting for `release` after the first event."""

    def __init__(self):
        self.requests = []
        self.release = threading.Event()
        upstream = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                upstream.requests.append((self.path, dict(self.headers), body))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                for i, event in enumerate(SSE):
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(event), event))
                    self.wfile.flush()
                    if i == 0:
                        upstream.release.wait(10)
                self.wfile.write(b"0\r\n\r\n")

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def url(self, path=""):
        return f"http://127.0.0.1:{self.server.server_port}{path}"


@pytest.fixture
def upstream():
    fake = FakeUpstream()
    yield fake
    fake.release.set()
    fake.server.shutdown()


@pytest.fixture
def log_dir(tmp_path):
    return tmp_path / "inspect"


def post(base_url, path, body, headers):
    """POST through `base_url` the way nao does: base URL + path, the key in a header."""
    url = urlsplit(base_url + path)
    conn = http.client.HTTPConnection(url.hostname, url.port, timeout=5)
    conn.request("POST", url.path, body=json.dumps(body), headers={"Content-Type": "application/json", **headers})
    return conn.getresponse()


@pytest.mark.parametrize("upstream_path", ["", "/api/v1"], ids=["anthropic", "openrouter"])
def test_the_proxy_streams_the_answer_through_unchanged_and_keeps_the_path(upstream, log_dir, upstream_path):
    with inspector.Proxy(upstream.url(upstream_path), log_dir, port=0) as proxy:
        response = post(proxy.base_url, "/messages", MESSAGES_REQUEST, {"x-api-key": KEY})
        assert response.status == 200
        # The first event arrives while the upstream is still holding the rest back: it streams, not buffers.
        first = b""
        while len(first) < len(SSE[0]):
            first += response.read1(len(SSE[0]) - len(first))
        assert first == SSE[0]
        upstream.release.set()
        assert first + response.read() == b"".join(SSE)

    [(path, headers, body)] = upstream.requests
    assert path == f"{upstream_path}/messages"
    assert headers["x-api-key"] == KEY
    assert json.loads(body) == MESSAGES_REQUEST


def ask(upstream, log_dir, headers, body=MESSAGES_REQUEST, path="/v1/messages"):
    """One full exchange through the proxy."""
    upstream.release.set()
    with inspector.Proxy(upstream.url(), log_dir, port=0) as proxy:
        response = post(proxy.base_url, path, body, headers)
        response.read()


@pytest.mark.parametrize("headers", [{"x-api-key": KEY}, {"Authorization": f"Bearer {KEY}"}],
                         ids=["x-api-key", "authorization"])
def test_the_key_is_never_logged_nor_shown(upstream, log_dir, headers, capsys):
    # Even a key that ends up in the body (a pasted key in a chat message) is scrubbed.
    leaky = {**MESSAGES_REQUEST, "messages": [{"role": "user", "content": f"my key is {KEY}"}]}
    ask(upstream, log_dir, headers, body=leaky)

    for logged in log_dir.iterdir():  # the JSON and its Markdown page
        assert KEY not in logged.read_text()
    assert upstream.requests[0][1].get("x-api-key", upstream.requests[0][1].get("Authorization", "")).endswith(KEY)

    for args in (["inspect"], ["inspect", "--all"], ["inspect", "--full"], ["inspect", "--html"]):
        assert cli.main([*args, "--dir", str(log_dir)]) == 0
    assert KEY not in capsys.readouterr().out
    for page in log_dir.glob("*.html"):
        assert KEY not in page.read_text()


def test_inspect_splits_the_latest_request_into_system_prompt_tools_and_messages(upstream, log_dir, capsys):
    ask(upstream, log_dir, {"x-api-key": KEY})

    assert cli.main(["inspect", "--dir", str(log_dir)]) == 0

    out = capsys.readouterr().out
    system, tools, messages = (out.index(h) for h in ("System prompt", "Tools", "Messages"))
    assert system < tools < messages
    assert "You are nao. Tables: policies, claims." in out[system:tools]
    assert "execute_sql" in out[tools:messages] and "Run a SQL query on the warehouse." in out[tools:messages]
    assert "sql_query" not in out[tools:messages]  # the full schema only with --full
    assert "How many policies in 2025?" in out[messages:]
    assert "SELECT count(*) FROM policies" in out[messages:] and "[[812]]" in out[messages:]
    # Sizes per part: the system prompt is 38 characters long.
    assert "38 chars" in out[system:tools]
    # The input tokens from the response's usage: 1,234 uncached + cache.
    assert "1,234" in out


def test_inspect_full_shows_the_tool_schemas(upstream, log_dir, capsys):
    ask(upstream, log_dir, {"x-api-key": KEY})

    assert cli.main(["inspect", "--full", "--dir", str(log_dir)]) == 0

    assert "sql_query" in capsys.readouterr().out


def test_inspect_shows_only_messages_requests_and_lists_them_all(upstream, log_dir, capsys):
    ask(upstream, log_dir, {"x-api-key": KEY})
    ask(upstream, log_dir, {"x-api-key": KEY}, body={"model": "claude-opus-5-5"}, path="/v1/models")

    assert cli.main(["inspect", "--dir", str(log_dir)]) == 0
    assert "You are nao." in capsys.readouterr().out

    assert cli.main(["inspect", "--all", "--dir", str(log_dir)]) == 0
    listing = capsys.readouterr().out
    assert "/v1/messages" in listing and "/v1/models" not in listing


def test_inspect_with_nothing_captured_says_how_to_capture(log_dir, capsys):
    assert cli.main(["inspect", "--dir", str(log_dir)]) == 1

    assert "demo chat --inspect" in capsys.readouterr().err


def test_an_unreachable_upstream_answers_502_and_the_request_is_still_logged(log_dir, capsys):
    with inspector.Proxy("http://127.0.0.1:9", log_dir, port=0) as proxy:  # port 9: nothing listens
        response = post(proxy.base_url, "/v1/messages", MESSAGES_REQUEST, {"x-api-key": KEY})
        assert response.status == 502
        assert KEY not in response.read().decode()

    assert cli.main(["inspect", "--dir", str(log_dir)]) == 0
    assert "You are nao." in capsys.readouterr().out


def test_inspect_skips_a_file_it_cannot_read(upstream, log_dir, capsys):
    ask(upstream, log_dir, {"x-api-key": KEY})
    (log_dir / "99999999T999999999999Z-9999.json").write_text("{truncated")

    assert cli.main(["inspect", "--all", "--dir", str(log_dir)]) == 0
    assert cli.main(["inspect", "--dir", str(log_dir)]) == 0
    assert "You are nao." in capsys.readouterr().out


def test_a_chunked_request_body_is_forwarded_whole(upstream, log_dir):
    upstream.release.set()
    body = json.dumps(MESSAGES_REQUEST).encode()
    with inspector.Proxy(upstream.url(), log_dir, port=0) as proxy:
        url = urlsplit(proxy.base_url)
        conn = http.client.HTTPConnection(url.hostname, url.port, timeout=5)
        conn.request("POST", "/v1/messages", body=iter([body[:50], body[50:]]),
                     headers={"x-api-key": KEY, "Content-Type": "application/json"}, encode_chunked=True)
        conn.getresponse().read()

    assert json.loads(upstream.requests[0][2]) == MESSAGES_REQUEST


def test_each_request_is_also_written_as_a_readable_markdown_file(upstream, log_dir, capsys):
    ask(upstream, log_dir, {"x-api-key": KEY})

    [page] = log_dir.glob("*.md")
    text = page.read_text()
    system, tools, messages = (text.index(h) for h in ("## 1. System prompt", "## 2. Tools", "## 3. Messages"))
    assert system < tools < messages
    assert "You are nao. Tables: policies, claims." in text[system:tools]
    assert "execute_sql" in text[tools:messages] and "sql_query" in text[tools:messages]  # the file has it all
    assert "[[812]]" in text[messages:] and "1,234" in text
    assert KEY not in text
    # The terminal says where each request went, as the chat runs.
    assert page.name in capsys.readouterr().out
