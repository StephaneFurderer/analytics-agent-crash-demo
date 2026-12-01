"""The context inspector: see what nao sends to the model, one page per question.

`Proxy` is a local proxy on 127.0.0.1. `demo chat --inspect` points nao's base URL at it. It accepts any request on
any path, forwards it unchanged to the Route's real base URL (same path, so the `/v1` difference between Anthropic and
OpenRouter still works) and streams the response back as it arrives (SSE). Each Messages request, with the response's
token usage and cost, is added to its question's page: one self-contained HTML file per question in
`inspect/<chapter tag>/` (git-ignored), rewritten after every request while the agent works, so a reload shows the
latest. The terminal gets one line per request with the page's name.

A question's page holds every request nao made for it: the agent's steps and the side calls (chat title, memory
extractor). It opens on the Anatomy tab: the **Upfront context** (system prompt, tools, the question) to scale, and
the **Retrieved context** the agent read with its tools. Timeline shows one row per request; Folder lays the same
content out as files, raw requests included.

The key never reaches a page: the `x-api-key` and `authorization` headers are not kept, and their values are scrubbed
from everything that is. The one change to a forwarded request: `Accept-Encoding: identity`, so the proxy can read
the usage. nao's chat server (nao-core 0.4.x, AI SDK) calls `<base URL>/messages`; its binary also builds
`<base URL>/models/` URLs. Everything is forwarded; only Messages requests go on a page.
"""

from __future__ import annotations

import http.client
import json
import re
import subprocess
import threading
from collections import defaultdict
from datetime import datetime, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import chain, count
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
# Tools that read context files into the conversation (Retrieved context); execute_sql brings query results.
CONTEXT_TOOLS = {"read", "grep", "list", "search", "load_skill"}


class Proxy:
    """Forward every request to `upstream` (a base URL), adding each Messages request to its question's page in
    `page_dir`.

    Use as a context manager; `base_url` is what nao should use instead of `upstream`. `port=0` picks a free port.
    """

    def __init__(self, upstream: str, page_dir: Path, port: int = DEFAULT_PORT):
        self.upstream = urlsplit(upstream)
        if not self.upstream.hostname:
            raise ValueError(f"Not a base URL: {upstream}")
        self._host: str = self.upstream.hostname
        self.pages = Pages(page_dir)
        self._server = ThreadingHTTPServer(("127.0.0.1", port), _handler(self))
        self._server.daemon_threads = True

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

    def _log(self, record: dict, secrets: list[str]) -> None:
        line = f"[inspect] {record['method']} {record['path']} -> {record['status']}"
        if is_messages(record):
            text = json.dumps(record, ensure_ascii=False)
            for secret in secrets:
                text = text.replace(secret, REDACTED)
            scrubbed = json.loads(text)
            page = self.pages.add(scrubbed)
            line += f"  {_label(scrubbed)}  {_shown(page)}{_tokens(scrubbed, '  ')}"
        print(line, flush=True)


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


def is_messages(record: dict) -> bool:
    return urlsplit(str(record.get("path", ""))).path.endswith("/messages") and isinstance(record.get("request"), dict)


# --- One page per question ----------------------------------------------------------------------------------------


class Pages:
    """The questions seen so far, each with its requests and its page file in `page_dir`. Thread-safe."""

    def __init__(self, page_dir: Path):
        self.page_dir = page_dir
        self._lock = threading.Lock()
        self._records: dict[Path, list[dict]] = defaultdict(list)
        self._latest: dict[str, Path] = {}  # question -> its current page

    def add(self, record: dict) -> Path:
        """Add a scrubbed Messages record to its question's page, rewrite the page and return its path."""
        with self._lock:
            question = question_of(record["request"], list(self._latest))
            page = self._latest.get(question)
            if page is None or _starts_a_new_chat(record, self._records[page]):
                page = self._new_page(question, moved_from=page)
            self._records[page].append(record)
            self.page_dir.mkdir(parents=True, exist_ok=True)
            page.write_text(html_page(question, self._records[page], self.page_dir.name))
            return page

    def _new_page(self, question: str, moved_from: Path | None) -> Path:
        """A fresh page for `question`: asking again never overwrites an earlier page, it adds a time suffix."""
        slug = slugify(question)
        stamped = f"{slug}-{datetime.now().strftime('%H%M%S')}"
        names = chain([slug, stamped], (f"{stamped}-{i}" for i in count(2)))
        page = next(p for n in names if not (p := self.page_dir / f"{n}.html").exists() and p not in self._records)
        if moved_from is not None:
            # The new chat's side calls may have landed on the old page just before its first agent step.
            old = self._records[moved_from]
            last_agent = max((i for i, r in enumerate(old) if kind_of(r["request"]) == "agent"), default=-1)
            self._records[page] = old[last_agent + 1:]
            del old[last_agent + 1:]
        self._latest[question] = page
        return page


def _starts_a_new_chat(record: dict, earlier: list[dict]) -> bool:
    """The same question asked again in a new chat: an agent's first step, on a page that already has one."""
    request = record["request"]
    if kind_of(request) != "agent" or len(request.get("messages") or []) != 1:
        return False
    return any(kind_of(r["request"]) == "agent" and len(r["request"].get("messages") or []) == 1 for r in earlier)


def kind_of(request: dict) -> str:
    """`agent` (a step of the Analytics agent: it has tools), or a side call: `title`, `memory` or `side`."""
    if request.get("tools"):
        return "agent"
    head = system_text(request)[:300].lower()
    return "title" if "title" in head else "memory" if "memor" in head else "side"


def question_of(request: dict, known: list[str]) -> str:
    """The user's question a request is for.

    An agent step carries it as the latest user text (a follow-up's earlier turns come before it). The chat-title
    call wraps it in <content>; other side calls are matched to a question already seen, else their first user text.
    """
    texts = [t for m in request.get("messages") or [] if m.get("role") == "user" for t in _user_texts(m)]
    kind = kind_of(request)
    if kind == "agent" and texts:
        return texts[-1].strip()
    if kind == "title" and texts and (found := re.search(r"<content>\s*(.*?)\s*</content>", texts[-1], re.S)):
        return found.group(1)
    for question in reversed(known):
        if any(question in text for text in texts):
            return question
    return texts[0].strip() if texts else "(no question)"


def _user_texts(message: dict) -> list[str]:
    return [b if isinstance(b, str) else b.get("text", "") for b in _blocks(message.get("content"))
            if isinstance(b, str) or (isinstance(b, dict) and b.get("type") == "text")]


def slugify(question: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", question.lower()).strip("-")[:60].rstrip("-") or "question"


def chapter_folder(repo: Path) -> str:
    """The folder for this Chapter's pages: the nearest `chN-*` tag (`ch2-nao-setup`), or `untagged`."""
    found = subprocess.run(["git", "-C", str(repo), "describe", "--tags", "--match", "ch[0-9]*", "--abbrev=0"],
                           capture_output=True, text=True)
    return found.stdout.strip() if found.returncode == 0 and found.stdout.strip() else "untagged"


# --- What a page shows --------------------------------------------------------------------------------------------


def view(question: str, records: list[dict], chapter: str) -> dict:
    """Everything the page renders, worked out here so the page's script only lays it out."""
    requests = []
    for n, record in enumerate(records, 1):
        request, usage = record["request"], record.get("usage") or {}
        kind, system = kind_of(request), system_text(request)
        requests.append({
            "n": n, "time": str(record.get("time", ""))[11:19], "kind": kind, "status": record.get("status"),
            "tokens": _input_tokens(usage), "cost": usage.get("cost"),
            "systemChars": len(system), "toolsChars": sum(len(json.dumps(t)) for t in request.get("tools") or []),
            "messagesChars": len(json.dumps(request.get("messages") or [])),
            "system": system if kind != "agent" else "",
        })
    agent = [r for r in records if kind_of(r["request"]) == "agent"]
    costs = [r["cost"] for r in requests if r["cost"] is not None]
    return {
        "question": question, "chapter": chapter, "requests": requests,
        "agentSteps": len(agent), "cost": sum(costs) if costs else None,
        "upfront": _upfront(agent[0], question) if agent else None,
        "steps": _steps(agent[-1]["request"], question) if agent else [],
        "files": _files(question, records),
    }


def _upfront(record: dict, question: str) -> dict:
    """What nao sends before the agent does anything: the system prompt by section, the tools, the question."""
    request = record["request"]
    messages = request.get("messages") or []
    earlier = messages[:_question_index(messages, question)]
    return {
        "tokens": _input_tokens(record.get("usage") or {}),
        "sections": sections(system_text(request)),
        "tools": [{"name": t.get("name", "?"), "chars": len(json.dumps(t)), "text": _tool(t)}
                  for t in request.get("tools") or []],
        "earlierChars": len(json.dumps(earlier)) if earlier else 0,
        "earlier": "\n\n".join(f"{m.get('role')}: {_message_text(m)}" for m in earlier),
    }


def sections(system: str) -> list[dict]:
    """The system prompt cut at its `## ` headings, with sizes; `project` marks what comes from this project."""
    parts = [p for p in re.split(r"(?m)^(?=## )", system) if p.strip()]
    out = []
    for part in parts:
        title = part.splitlines()[0].lstrip("# ").strip() if part.startswith("## ") else "(preamble)"
        out.append({"title": title, "chars": len(part), "text": part,
                    "project": bool(re.search(r"Current User Connections", title))})
    return out


def _question_index(messages: list, question: str) -> int:
    """Where this question starts in a conversation: its last plain user message."""
    for i in range(len(messages) - 1, -1, -1):
        if messages[i].get("role") == "user" and any(t.strip() == question for t in _user_texts(messages[i])):
            return i
    return 0


def _steps(request: dict, question: str) -> list[dict]:
    """Every tool call the agent made for this question, with its result: Retrieved context, query results or UI."""
    messages = (request.get("messages") or [])
    messages = messages[_question_index(messages, question):]
    results = {b.get("tool_use_id"): b for m in messages for b in _blocks(m.get("content"))
               if isinstance(b, dict) and b.get("type") == "tool_result"}
    steps = []
    for message in messages:
        for block in _blocks(message.get("content")):
            if not (isinstance(block, dict) and block.get("type") == "tool_use"):
                continue
            name, given = block.get("name", "?"), block.get("input") or {}
            result = "".join(_text(b) for b in _blocks(results.get(block.get("id"), {}).get("content")))
            what = next((str(given[k]) for k in ("file_path", "pattern", "path", "name", "sql_query") if k in given),
                        "")
            steps.append({"tool": name, "cls": "ret" if name in CONTEXT_TOOLS else "data" if name == "execute_sql"
                          else "ui", "what": what, "input": json.dumps(given, ensure_ascii=False, indent=1),
                          "result": result, "chars": len(result)})
    return steps


def _files(question: str, records: list[dict]) -> list[dict]:
    """The page's Folder tab: the same content laid out as files."""
    files = []
    agent = [r for r in records if kind_of(r["request"]) == "agent"]
    if agent:
        upfront = _upfront(agent[0], question)
        for i, section in enumerate(upfront["sections"], 1):
            files.append({"path": f"upfront/system-prompt/{i:02d}-{slugify(section['title'])}.md",
                          "text": section["text"]})
        files += [{"path": f"upfront/tools/{t['name']}.md", "text": t["text"]} for t in upfront["tools"]]
        files.append({"path": "upfront/question.md", "text": question})
        for i, step in enumerate(_steps(agent[-1]["request"], question), 1):
            if step["cls"] == "ui":
                continue
            folder = "retrieved" if step["cls"] == "ret" else "queries"
            name = slugify(step["what"].rsplit("/", 1)[-1] or step["tool"])[:40]
            files.append({"path": f"{folder}/{i:02d}-{step['tool']}-{name}.md",
                          "text": f"{step['tool']} {step['input']}\n\n{step['result']}"})
    for record in records:
        if (kind := kind_of(record["request"])) != "agent":
            files.append({"path": f"side-calls/{kind}.md", "text": system_text(record["request"])})
    for n, record in enumerate(records, 1):
        files.append({"path": f"steps/{n:02d}-{kind_of(record['request'])}.json",
                      "text": json.dumps(record, indent=2, ensure_ascii=False)})
    return files


def html_page(question: str, records: list[dict], chapter: str) -> str:
    """The question's page: self-contained, its data embedded, three tabs."""
    data = json.dumps(view(question, records, chapter), ensure_ascii=False).replace("</", "<\\/")
    head, marker, tail = _PAGE.partition("__DATA__")
    return head.replace("__TITLE__", escape(question)) + data + tail


def system_text(request: dict) -> str:
    system = request.get("system") or ""
    return system if isinstance(system, str) else "\n".join(_text(b) for b in system)


def _input_tokens(usage: dict) -> int:
    return sum(usage.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))


def _label(record: dict) -> str:
    return {"agent": "agent step", "title": "chat title", "memory": "memory extractor"}.get(
        kind_of(record["request"]), "side call")


def _shown(page: Path) -> str:
    try:
        return str(page.relative_to(LOG_DIR.parent))
    except ValueError:
        return str(page)


def _tokens(record: dict, sep: str) -> str:
    """The input tokens the response reported (uncached + cache read + cache write), if it reported any."""
    usage = record.get("usage") or {}
    if "input_tokens" not in usage:
        return ""
    return f"{sep}input tokens {_input_tokens(usage):,}"


def _tool(tool: dict) -> str:
    schema = {k: v for k, v in tool.items() if k not in ("name", "description")}
    return f"{tool.get('description') or ''}\n\n{json.dumps(schema, indent=2, ensure_ascii=False)}"


def _blocks(content) -> list:
    return [content] if isinstance(content, str) else list(content or [])


def _message_text(message: dict) -> str:
    return "\n".join(_text(b) for b in _blocks(message.get("content")))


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


_PAGE = r"""<!doctype html><meta charset=utf-8><title>What nao sent: __TITLE__</title>
<style>
:root{--up:#2563eb;--ret:#d97706;--data:#059669;--ui:#9ca3af;--side:#a855f7}
body{font:16px/1.45 system-ui,sans-serif;margin:0;color:#111}
main{max-width:76rem;margin:1rem auto 4rem;padding:0 1.25rem}
h1{font-size:1.6rem;margin:.2rem 0}h2{font-size:1.15rem;margin:1.5rem 0 .5rem}h3{margin:1rem 0 .3rem;font-size:1rem}
small,.muted{color:#666}pre{white-space:pre-wrap;background:#f6f6f6;padding:.6rem;font-size:13px;max-height:24rem;overflow:auto;margin:.3rem 0}
.tag{display:inline-block;border-radius:4px;padding:0 .4rem;font-size:12px;color:#fff;font-weight:600}
.up{background:var(--up)}.ret{background:var(--ret)}.data{background:var(--data)}.ui{background:var(--ui)}.side{background:var(--side)}
details>summary{cursor:pointer}
nav{display:flex;gap:.4rem;margin:.8rem 0}nav a{padding:.35rem .9rem;border-radius:999px;background:#eee;color:#111;text-decoration:none;font-weight:600}
nav a.on{background:#111;color:#fff}
.anat{display:grid;grid-template-columns:1fr 1fr;gap:1.5rem}
.blocks{display:flex;flex-direction:column;gap:2px}
.blk{color:#fff;padding:.15rem .5rem;font-size:13px;display:flex;justify-content:space-between;cursor:pointer;overflow:hidden}
.blk.mine{outline:3px solid #111;outline-offset:-3px}
.row{display:grid;grid-template-columns:2.5rem 6rem 10rem 1fr 8rem;gap:.6rem;align-items:center;padding:.35rem 0;border-bottom:1px solid #eee;cursor:pointer}
.row.dim{opacity:.6}.stack{display:flex;height:1.1rem;border-radius:3px;overflow:hidden;background:#eee}.stack>div{height:100%}
.split{display:grid;grid-template-columns:22rem 1fr;gap:1rem;font-family:ui-monospace,monospace;font-size:14px}
.tree div{padding:.1rem .3rem;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tree div:hover,.tree .sel{background:#e0e7ff}.tree .dir{font-weight:700;cursor:default;background:none}
.viewer pre{max-height:none;min-height:30rem}
</style>
<main><p class=muted>Context inspector · <code id=chapter></code> · reload for the latest</p><h1 id=q></h1><p id=sum></p>
<p><span class="tag up">Upfront context</span> sent with every question &nbsp;
<span class="tag ret">Retrieved context</span> read by the agent when it decides to &nbsp;
<span class="tag data">Query results</span> &nbsp;<span class="tag side">Side calls</span></p>
<nav><a href=#anatomy>Anatomy</a><a href=#timeline>Timeline</a><a href=#folder>Folder</a></nav><div id=app></div></main>
<script>
const D=__DATA__;
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const k=n=>n>=1000?(n/1000).toFixed(1)+'K':String(n);
const tok=n=>n.toLocaleString()+' tokens';
const sideName={title:'Chat title',memory:'Memory extractor',side:'Side call'};
document.getElementById('chapter').textContent=D.chapter;
document.getElementById('q').textContent='“'+D.question+'”';
document.getElementById('sum').textContent=`${D.requests.length} requests to the model · ${D.agentSteps} agent steps · `+
  `${tok(D.requests.reduce((a,r)=>a+r.tokens,0))}`+(D.cost!=null?` · $${D.cost.toFixed(2)}`:'');
const blk=(cls,label,chars,total,text,mine)=>`<details><summary class="blk ${cls}${mine?' mine':''}" style="min-height:${Math.max(1.3,24*chars/total)}rem"><span>${esc(label)}</span><span>${k(chars)}</span></summary><pre>${esc(text)}</pre></details>`;

function anatomy(){
  const U=D.upfront;
  if(!U)return '<p>Waiting for the agent’s first step: reload in a moment.</p>';
  const sys=U.sections.reduce((a,s)=>a+s.chars,0), tools=U.tools.reduce((a,t)=>a+t.chars,0), total=sys+tools;
  const mine=U.sections.filter(s=>s.project).map(s=>s.title);
  const side=D.requests.filter(r=>r.kind!=='agent');
  return `<div class=anat><div>
   <h2><span class="tag up">Upfront</span> before the agent does anything · ${k(total+D.question.length)} chars · ${tok(U.tokens)}</h2>
   <p class=muted>${mine.length?`From this project: only <b>${esc(mine.join(', '))}</b> (outlined). The rest is nao’s generic instructions.`:'All of it is nao’s generic instructions.'}</p>
   <h3>System prompt · ${k(sys)}</h3><div class=blocks>${U.sections.map(s=>blk('up',s.title,s.chars,total,s.text,s.project)).join('')}</div>
   <h3>${U.tools.length} tools · ${k(tools)} (schemas included)</h3><div class=blocks>${U.tools.map(t=>blk('up','tool: '+t.name,t.chars,total,t.text)).join('')}</div>
   ${U.earlierChars?`<h3>Earlier in this chat · ${k(U.earlierChars)}</h3><div class=blocks>${blk('ui','the conversation so far',U.earlierChars,total,U.earlier)}</div>`:''}
   <h3>The question · ${D.question.length}</h3><div class=blocks>${blk('ui','user: '+D.question,D.question.length,total,D.question)}</div></div>
  <div><h2><span class="tag ret">Retrieved</span> what the agent chose to read, then queried</h2>
   <p class=muted>Not sent by nao: the agent pulled these in with its tools, step by step.</p>
   <div class=blocks>${D.steps.filter(s=>s.cls!=='ui').map(s=>blk(s.cls,`${s.tool} ${s.what}`,s.chars,total,s.input+'\n\n'+s.result)).join('')||'<p class=muted>Nothing yet.</p>'}</div>
   <h2><span class="tag side">Also sent</span> for the same question</h2>
   ${side.map(r=>`<details><summary>${sideName[r.kind]} · ${tok(r.tokens)}</summary><pre>${esc(r.system)}</pre></details>`).join('')||'<p class=muted>None.</p>'}
  </div></div>`;
}

function timeline(){
  const size=r=>r.systemChars+r.toolsChars+r.messagesChars, max=Math.max(...D.requests.map(size),1);
  let step=0;
  const rows=D.requests.map(r=>{
    const up=r.systemChars+r.toolsChars, all=size(r)||1, isA=r.kind==='agent';
    const what=isA?`Agent step ${++step}`:`<span class="tag side">${sideName[r.kind]}</span>`;
    const bar=`<div class=stack style="width:${100*all/max}%"><div class="${isA?'up':'side'}" style="width:${100*up/all}%"></div><div class=ret style="width:${100*r.messagesChars/all}%"></div></div>`;
    const detail=isA?`<b>Upfront</b>: system prompt ${k(r.systemChars)} chars + tools ${k(r.toolsChars)} chars, the same at every step · <b>Conversation so far</b>: ${k(r.messagesChars)} chars`:`<pre>${esc(r.system)}</pre>`;
    return `<div class="row ${isA?'':'dim'}" onclick="this.nextElementSibling.toggleAttribute('hidden')"><b>${r.n}</b><span>${r.time}</span><span>${what}</span>${bar}<span>${tok(r.tokens)}${r.cost!=null?'<br><small>$'+r.cost.toFixed(4)+'</small>':''}</span></div><div hidden style="padding:.4rem 0 .8rem 3rem">${detail}</div>`;
  }).join('');
  return `<p class=muted>One row per request, in order. Bar = request size: blue/purple is what nao sends before the agent does anything, orange the conversation it builds up (question, tool calls, what it retrieved).</p>${rows}
   <h2>What the agent did between steps</h2><ol>${D.steps.map(s=>`<li><span class="tag ${s.cls}">${esc(s.tool)}</span> <code>${esc(s.what).slice(0,140)}</code> <small>→ ${k(s.chars)} chars</small></li>`).join('')}</ol>`;
}

function folder(){
  let last='';
  const tree=D.files.map((f,j)=>{const parts=f.path.split('/'),dir=parts.slice(0,-1).join('/');let s='';
    if(dir!==last){s+=`<div class=dir>${esc(dir)}/</div>`;last=dir;}
    const c={upfront:'up',retrieved:'ret',queries:'data','side-calls':'side'}[parts[0]]||'ui';
    return s+`<div data-j=${j} style="padding-left:1.2rem;border-left:4px solid var(--${c})">${esc(parts.at(-1))} <small>${k(f.text.length)}</small></div>`}).join('');
  setTimeout(()=>{const v=document.querySelector('.viewer pre'),h=document.querySelector('.viewer h3'),t=document.querySelector('.tree');
    t.onclick=e=>{const d=e.target.closest('[data-j]');if(!d)return;t.querySelectorAll('.sel').forEach(x=>x.classList.remove('sel'));
      d.classList.add('sel');v.textContent=D.files[d.dataset.j].text;h.textContent=D.files[d.dataset.j].path};
    t.querySelector('[data-j]')?.click()});
  return `<div class=split><div class=tree>${tree}</div><div class=viewer><h3></h3><pre></pre></div></div>`;
}

const TABS={anatomy,timeline,folder};
function render(){const tab=TABS[location.hash.slice(1)]?location.hash.slice(1):'anatomy';
  document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('on',a.hash==='#'+tab));
  document.getElementById('app').innerHTML=TABS[tab]();}
addEventListener('hashchange',render);render();
</script>
"""
