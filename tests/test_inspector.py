"""The context inspector: a proxy in front of a fake LLM upstream, writing one page per question.

No real provider and no real key: the fake upstream records what reached it and answers like the Messages API.
"""

import http.client
import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import pytest

from compass import inspector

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


def page_data(page):
    """The data a page embeds, as the page's script reads it."""
    text = page.read_text()
    return json.loads(text.split("const D=", 1)[1].split(";\n", 1)[0].replace("<\\/", "</"))


@pytest.mark.parametrize("headers", [{"x-api-key": KEY}, {"Authorization": f"Bearer {KEY}"}],
                         ids=["x-api-key", "authorization"])
def test_the_key_is_never_on_a_page_nor_on_screen(upstream, log_dir, headers, capsys):
    # Even a key that ends up in the body (a pasted key in a chat message) is scrubbed.
    leaky = {**MESSAGES_REQUEST, "messages": [{"role": "user", "content": f"my key is {KEY}"}]}
    ask(upstream, log_dir, headers, body=leaky)

    assert list(log_dir.iterdir())
    for written in log_dir.iterdir():
        assert KEY not in written.read_text()
    assert KEY not in capsys.readouterr().out
    assert upstream.requests[0][1].get("x-api-key", upstream.requests[0][1].get("Authorization", "")).endswith(KEY)


def test_a_question_gets_one_self_contained_page_and_nothing_else(upstream, log_dir, capsys):
    ask(upstream, log_dir, {"x-api-key": KEY})
    ask(upstream, log_dir, {"x-api-key": KEY}, body={"model": "claude-opus-5-5"}, path="/v1/models")

    [page] = log_dir.iterdir()  # no JSON or Markdown files, and nothing for the models request
    assert page.name == "how-many-policies-in-2025.html"
    text = page.read_text()
    assert "<script src" not in text and "<link" not in text  # opens on its own, offline
    for tab in ("#anatomy", "#timeline", "#folder"):
        assert tab in text
    # The terminal says which page each request went to, as the chat runs.
    out = capsys.readouterr().out
    assert "inspect/how-many-policies-in-2025.html" in out or page.name in out
    assert "/v1/models -> 200" in out


def test_the_page_splits_upfront_from_retrieved_context(upstream, log_dir):
    ask(upstream, log_dir, {"x-api-key": KEY})

    data = page_data(next(log_dir.iterdir()))
    assert data["question"] == "How many policies in 2025?"
    upfront = data["upfront"]
    assert upfront["sections"][0]["text"] == "You are nao. Tables: policies, claims."
    [tool] = upfront["tools"]
    assert tool["name"] == "execute_sql" and "sql_query" in tool["text"]  # the schema too: it is what's sent
    [step] = data["steps"]
    assert step["tool"] == "execute_sql" and step["cls"] == "data" and step["result"] == "[[812]]"
    # Tokens from the response's usage: 1,234 uncached + 1,000 cache read.
    assert data["requests"][0]["tokens"] == 2234


def test_side_calls_and_agent_steps_of_one_question_share_its_page(tmp_path):
    pages = inspector.Pages(tmp_path)
    question = "What is the volume of bookings?"
    title = {"system": [{"type": "text", "text": "Generate a short, descriptive title for this conversation"}],
             "messages": [{"role": "user", "content": [
                 {"type": "text", "text": f"Generate a title.\n<content>\n{question}\n</content>"}]}]}
    memory = {"system": "## Instructions\n\nYou are a memory extractor assistant.",
              "messages": [{"role": "user", "content": [{"type": "text", "text": question},
                                                        {"type": "text", "text": "Extract facts about me."}]}]}
    step = {**MESSAGES_REQUEST, "messages": [{"role": "user", "content": [{"type": "text", "text": question}]}]}
    later = {**step, "messages": [*step["messages"], *MESSAGES_REQUEST["messages"][1:]]}

    written = {pages.add(record(r)) for r in (title, memory, step, later)}

    assert written == {tmp_path / "what-is-the-volume-of-bookings.html"}
    data = page_data(tmp_path / "what-is-the-volume-of-bookings.html")
    assert [r["kind"] for r in data["requests"]] == ["title", "memory", "agent", "agent"]
    assert data["agentSteps"] == 2


def test_a_follow_up_gets_its_own_page_with_the_earlier_chat_as_upfront(tmp_path):
    pages = inspector.Pages(tmp_path)
    first = [{"role": "user", "content": "How many policies in 2025?"},
             {"role": "assistant", "content": "812."}]
    follow_up = {**MESSAGES_REQUEST, "messages": [*first, {"role": "user", "content": "And in 2026?"}]}

    page = pages.add(record(follow_up))

    assert page.name == "and-in-2026.html"
    upfront = page_data(page)["upfront"]
    assert "812." in upfront["earlier"] and upfront["earlierChars"] > 0


def test_asking_again_never_overwrites_an_earlier_page(tmp_path):
    (tmp_path / "how-many-policies-in-2025.html").write_text("an earlier session's page")
    pages = inspector.Pages(tmp_path)
    ask_once = {**MESSAGES_REQUEST, "messages": MESSAGES_REQUEST["messages"][:1]}

    first = pages.add(record(ask_once))
    second = pages.add(record(ask_once))  # the same question, in a new chat

    assert (tmp_path / "how-many-policies-in-2025.html").read_text() == "an earlier session's page"
    assert first.name.startswith("how-many-policies-in-2025-") and first != second
    assert len(list(tmp_path.iterdir())) == 3


def test_a_question_cannot_close_the_pages_script(tmp_path):
    question = "What about </script><script>alert(1)</script>?"
    page = inspector.Pages(tmp_path).add(record({**MESSAGES_REQUEST, "messages": [
        {"role": "user", "content": question}]}))

    assert page.read_text().count("</script>") == 1
    assert page_data(page)["question"] == question


def test_pages_go_in_a_folder_named_after_the_chapter_tag(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.test"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    assert inspector.chapter_folder(repo) == "untagged"
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "ch2"], check=True)
    subprocess.run([*git, "tag", "-a", "ch2-nao-setup", "-m", "Chapter 2"], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "work in progress"], check=True)

    assert inspector.chapter_folder(repo) == "ch2-nao-setup"


def record(request):
    return {"time": "2026-12-01T21:57:19+00:00", "method": "POST", "path": "/v1/messages",
            "request": {"model": "claude-opus-5-5", **request}, "status": 200,
            "usage": {"input_tokens": 10, "cost": 0.01}}


def test_an_unreachable_upstream_answers_502_and_the_request_still_gets_its_page(log_dir):
    with inspector.Proxy("http://127.0.0.1:9", log_dir, port=0) as proxy:  # port 9: nothing listens
        response = post(proxy.base_url, "/v1/messages", MESSAGES_REQUEST, {"x-api-key": KEY})
        assert response.status == 502
        assert KEY not in response.read().decode()

    [page] = log_dir.iterdir()
    assert page_data(page)["requests"][0]["status"] == 502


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
