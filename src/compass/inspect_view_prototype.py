"""PROTOTYPE, throwaway: how should `demo inspect` show the Built-in context on camera?

Three structurally different views of ONE question's capture, switchable with ?variant=A|B|C and the floating bar
(or the arrow keys). Reads a real capture folder (default: inspect/ch2-first-run-2026-12-01) and writes a single
HTML file next to it. Not wired into `demo`; no tests. Delete once the ticket is resolved.

    uv run python src/compass/inspect_view_prototype.py [capture-folder]
"""

from __future__ import annotations

import json
import re
import sys
import webbrowser
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CONTEXT_TOOLS = {"read", "grep", "list", "search", "load_skill"}  # tools that pull context files in


def load(folder: Path) -> dict:
    records = [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"), key=lambda p: p.stem.split("-")[-1])]
    requests = []
    for n, rec in enumerate(records, 1):
        req, usage = rec["request"], rec.get("usage") or {}
        system = req.get("system") or ""
        system = system if isinstance(system, str) else "\n".join(b.get("text", "") for b in system)
        tools = req.get("tools") or []
        kind = ("agent" if tools else "title" if "title" in system[:300].lower()
                else "memory" if "memor" in system[:300].lower() else "side")
        tokens = sum(usage.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens",
                                                 "cache_creation_input_tokens"))
        requests.append({
            "n": n, "time": rec["time"][11:19], "kind": kind, "tokens": tokens, "cost": usage.get("cost"),
            "system": system, "sections": sections(system),
            "tools": [{"name": t["name"], "description": t.get("description", ""),
                       "chars": len(json.dumps(t)), "descChars": len(t.get("description", ""))} for t in tools],
            "messages": req.get("messages") or [],
        })
    agent = [r for r in requests if r["kind"] == "agent"]
    return {"folder": folder.name, "requests": requests,
            "question": first_text(agent[0]["messages"]) if agent else "?",
            "steps": steps(agent[-1]["messages"]) if agent else []}


def sections(system: str) -> list[dict]:
    """The system prompt cut at its `## ` headings, with sizes."""
    parts = re.split(r"(?m)^(?=## )", system)
    return [{"title": (p.splitlines()[0].lstrip("# ").strip() or "(preamble)") if p.strip() else "(preamble)",
             "chars": len(p), "text": p} for p in parts if p.strip()]


def first_text(messages: list) -> str:
    c = messages[0]["content"]
    return c if isinstance(c, str) else next((b["text"] for b in c if b["type"] == "text"), "?")


def steps(messages: list) -> list[dict]:
    """Every tool call of the turn with its result, classed as Retrieved context, query result or UI."""
    results = {b["tool_use_id"]: b for m in messages if isinstance(m["content"], list)
               for b in m["content"] if b["type"] == "tool_result"}
    out = []
    for m in messages:
        if not isinstance(m["content"], list):
            continue
        for b in m["content"]:
            if b["type"] != "tool_use":
                continue
            res = results.get(b["id"], {}).get("content", "")
            res = res if isinstance(res, str) else "".join(x.get("text", "") for x in res if isinstance(x, dict))
            name = b["name"]
            cls = "retrieved" if name in CONTEXT_TOOLS else "data" if name == "execute_sql" else "ui"
            out.append({"tool": name, "cls": cls, "input": b["input"], "result": res, "chars": len(res)})
    return out


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "inspect" / "ch2-first-run-2026-12-01"
    data = load(folder)
    out = folder / "PROTOTYPE-view.html"
    out.write_text(PAGE.replace("/*DATA*/null", json.dumps(data)))
    print(f"Written: {out}\nVariants: ?variant=A (Timeline)  B (Anatomy)  C (Folder)")
    webbrowser.open(out.as_uri())


PAGE = r"""<!doctype html><meta charset=utf-8><title>PROTOTYPE: what nao sends</title>
<style>
:root{--up:#2563eb;--ret:#d97706;--data:#059669;--ui:#9ca3af;--side:#a855f7}
body{font:16px/1.45 system-ui,sans-serif;margin:0;color:#111}
main{max-width:76rem;margin:1.5rem auto 6rem;padding:0 1.25rem}
h1{font-size:1.6rem;margin:.2rem 0}h2{font-size:1.15rem;margin:1.5rem 0 .5rem}
small,.muted{color:#666}pre{white-space:pre-wrap;background:#f6f6f6;padding:.6rem;font-size:13px;max-height:24rem;overflow:auto;margin:.3rem 0}
.tag{display:inline-block;border-radius:4px;padding:0 .4rem;font-size:12px;color:#fff;font-weight:600}
.up{background:var(--up)}.ret{background:var(--ret)}.data{background:var(--data)}.ui{background:var(--ui)}.side{background:var(--side)}
details>summary{cursor:pointer}
#bar{position:fixed;bottom:1rem;left:50%;transform:translateX(-50%);background:#111;color:#fff;border-radius:999px;
 padding:.4rem .6rem;display:flex;gap:.6rem;align-items:center;box-shadow:0 4px 18px #0005;font:600 14px system-ui;z-index:9}
#bar button{background:#333;color:#fff;border:0;border-radius:999px;width:2rem;height:2rem;cursor:pointer;font-size:16px}
/* A */
.row{display:grid;grid-template-columns:2.5rem 6rem 9rem 1fr 7rem;gap:.6rem;align-items:center;padding:.35rem 0;border-bottom:1px solid #eee;cursor:pointer}
.row.dim{opacity:.55}.stack{display:flex;height:1.1rem;border-radius:3px;overflow:hidden;background:#eee}
.stack>div{height:100%}
/* B */
.anat{display:grid;grid-template-columns:1fr 1fr;gap:1.5rem}
.blocks{display:flex;flex-direction:column;gap:2px}
.blk{color:#fff;padding:.15rem .5rem;font-size:13px;display:flex;justify-content:space-between;cursor:pointer;overflow:hidden}
/* C */
.split{display:grid;grid-template-columns:22rem 1fr;gap:1rem;font-family:ui-monospace,monospace;font-size:14px}
.tree div{padding:.1rem .3rem;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tree div:hover,.tree .sel{background:#e0e7ff}.tree .dir{font-weight:700;cursor:default;background:none}
.viewer pre{max-height:none;min-height:30rem}
</style>
<main id=app></main>
<div id=bar><button id=prev>&larr;</button><span id=label></span><button id=next>&rarr;</button></div>
<script>
const D=/*DATA*/null;
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const k=n=>n>=1000?(n/1000).toFixed(1)+'K':String(n);
const agent=D.requests.filter(r=>r.kind==='agent'), first=agent[0];
const upChars=r=>r.system.length+r.tools.reduce((a,t)=>a+t.chars,0);
const msgChars=r=>JSON.stringify(r.messages).length;
const sideName={title:'Chat title',memory:'Memory extractor',side:'Side call'};
const cost=D.requests.reduce((a,r)=>a+(r.cost||0),0);
const header=sub=>`<p class=muted>PROTOTYPE · capture <code>${esc(D.folder)}</code></p>
 <h1>“${esc(D.question)}”</h1><p>${D.requests.length} requests to the model · ${agent.length} agent steps · $${cost.toFixed(2)} · ${sub}</p>`;
const legend=`<p><span class="tag up">Upfront context</span> sent with every question &nbsp;
 <span class="tag ret">Retrieved context</span> read by the agent when it decides to &nbsp;
 <span class="tag data">Query results</span> &nbsp;<span class="tag side">Side calls</span></p>`;

/* ---------- A: Timeline of the question ---------- */
function A(){
  const max=Math.max(...D.requests.map(r=>upChars(r)+msgChars(r)));
  const rows=D.requests.map(r=>{
    const up=upChars(r), msg=msgChars(r), isA=r.kind==='agent';
    const what=isA?`Agent step ${agent.indexOf(r)+1}`:`<span class="tag side">${sideName[r.kind]}</span>`;
    const bar=`<div class=stack style="width:${100*(up+msg)/max}%"><div class="${isA?'up':'side'}" style="width:${100*up/(up+msg)}%"></div><div class=ret style="width:${100*msg/(up+msg)}%"></div></div>`;
    const detail=isA?`<b>Upfront</b>: system prompt ${k(r.system.length)} chars + ${r.tools.length} tools ${k(r.tools.reduce((a,t)=>a+t.chars,0))} chars (identical in every step) · <b>Conversation so far</b>: ${k(msg)} chars`
      :`<pre>${esc(r.system)}</pre>`;
    return `<div class="row ${isA?'':'dim'}" onclick="this.nextElementSibling.toggleAttribute('hidden')"><b>${r.n}</b><span>${r.time}</span><span>${what}</span>${bar}<span>${r.tokens.toLocaleString()} tok</span></div><div hidden style="padding:.4rem 0 .8rem 3rem">${detail}</div>`;
  }).join('');
  const ret=D.steps.map(s=>`<li><span class="tag ${s.cls==='retrieved'?'ret':s.cls}">${s.tool}</span> <code>${esc(JSON.stringify(s.input)).slice(0,140)}</code> <small>→ ${k(s.chars)} chars</small></li>`).join('');
  return header('one row per request, in order')+legend+
   `<p class=muted>Bar = request size: blue/purple = what nao sends before the agent does anything, orange = the conversation it builds up (question, tool calls, what it retrieved).</p>${rows}
   <h2>What the agent did between steps</h2><ol>${ret}</ol>`;
}

/* ---------- B: Anatomy of what the agent gets ---------- */
function B(){
  const total=upChars(first);
  const blk=(cls,label,chars,text)=>`<details><summary class="blk ${cls}" style="min-height:${Math.max(1.3,24*chars/total)}rem"><span>${esc(label)}</span><span>${k(chars)}</span></summary><pre>${esc(text)}</pre></details>`;
  const sys=first.sections.map(s=>blk('up',s.title,s.chars,s.text)).join('');
  const tools=first.tools.map(t=>blk('up','tool: '+t.name,t.chars,t.description)).join('');
  const ret=D.steps.filter(s=>s.cls!=='ui').map(s=>blk(s.cls==='retrieved'?'ret':'data',
     `${s.tool} ${s.input.file_path||s.input.pattern||s.input.name||''}`,s.chars,s.result)).join('');
  const project=first.sections.filter(s=>/Current User Connections|How nao Works/.test(s.title)).map(s=>s.title).join(', ');
  return header(`agent step 1 (request ${first.n}), sized to scale`)+legend+`<div class=anat>
   <div><h2><span class="tag up">Upfront</span> before the agent does anything · ${k(total)} chars · ${first.tokens.toLocaleString()} tokens</h2>
    <p class=muted>Only project-specific bits: ${esc(project)}. Everything else is nao's generic instructions.</p>
    <h3>System prompt · ${k(first.system.length)}</h3><div class=blocks>${sys}</div>
    <h3>${first.tools.length} tools · ${k(total-first.system.length)} (schemas included)</h3><div class=blocks>${tools}</div>
    <h3>The question · ${D.question.length}</h3><div class=blocks>${blk('ui','user: '+D.question,D.question.length,D.question)}</div></div>
   <div><h2><span class="tag ret">Retrieved</span> what the agent chose to read, then queried</h2>
    <p class=muted>Not sent by nao: the agent pulled these in with its tools, step by step.</p><div class=blocks>${ret}</div>
    <h2><span class="tag side">Also sent</span> for the same question</h2>
    ${D.requests.filter(r=>r.kind!=='agent').map(r=>`<details><summary>${sideName[r.kind]} · ${r.tokens.toLocaleString()} tokens</summary><pre>${esc(r.system)}</pre></details>`).join('')}
   </div></div>`;
}

/* ---------- C: the inspect folder, restructured ---------- */
function C(){
  const files=[];const add=(path,text)=>files.push({path,text});
  add('README.md',`# ${D.question}\n\n${D.requests.length} requests, ${agent.length} agent steps, $${cost.toFixed(2)}.\n\nupfront/    sent by nao with every question\nretrieved/  read by the agent with its tools, in order\nqueries/    SQL it ran and the rows it got\nside-calls/ extra requests nao makes for the same question\nsteps/      every raw request, as sent`);
  first.sections.forEach((s,i)=>add(`upfront/system-prompt/${String(i+1).padStart(2,'0')}-${s.title.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')}.md`,s.text));
  first.tools.forEach(t=>add(`upfront/tools/${t.name}.md`,t.description));
  let i=0;D.steps.forEach(s=>{i++;const n=String(i).padStart(2,'0');
    if(s.cls==='retrieved')add(`retrieved/${n}-${s.tool}-${(s.input.file_path||s.input.pattern||'').toString().split('/').pop()||'x'}.md`,`> ${s.tool} ${JSON.stringify(s.input)}\n\n${s.result}`);
    else if(s.cls==='data')add(`queries/${n}-${(s.input.name||'query').toLowerCase().replace(/\W+/g,'-')}.md`,`${s.input.sql_query}\n\n${s.result}`);});
  D.requests.filter(r=>r.kind!=='agent').forEach(r=>add(`side-calls/${r.kind}.md`,r.system));
  D.requests.forEach(r=>add(`steps/${String(r.n).padStart(2,'0')}-${r.kind}.json`,`(raw request ${r.n}, ${r.tokens.toLocaleString()} input tokens)`));
  let last='';const tree=files.map((f,j)=>{const parts=f.path.split('/');let s='';
    const dir=parts.slice(0,-1).join('/');if(dir&&dir!==last){s+=`<div class=dir>${dir}/</div>`;last=dir;}
    const cls=f.path.startsWith('upfront')?'up':f.path.startsWith('retrieved')?'ret':f.path.startsWith('queries')?'data':f.path.startsWith('side')?'side':'';
    return s+`<div data-j=${j} style="padding-left:${dir?1.2:0}rem;border-left:4px solid var(--${cls||'ui'})">${parts.at(-1)} <small>${k(f.text.length)}</small></div>`}).join('');
  setTimeout(()=>{const v=document.querySelector('.viewer pre'),t=document.querySelector('.tree');
    t.onclick=e=>{const d=e.target.closest('[data-j]');if(!d)return;t.querySelectorAll('.sel').forEach(x=>x.classList.remove('sel'));d.classList.add('sel');
      v.textContent=files[d.dataset.j].text;document.querySelector('.viewer h3').textContent='inspect/'+files[d.dataset.j].path};
    t.querySelector('[data-j]').click()});
  return header('as files in inspect/, opened in the editor')+legend+`<div class=split><div class=tree><div class=dir>inspect/what-is-the-volume-of-bookings/</div>${tree}</div><div class=viewer><h3></h3><pre></pre></div></div>`;
}

const V={A:['Timeline',A],B:['Anatomy',B],C:['Folder',C]},keys=Object.keys(V);
function render(){let v=new URLSearchParams(location.search).get('variant');if(!V[v])v='A';
  document.getElementById('app').innerHTML=V[v][1]();document.getElementById('label').textContent=`${v} (${V[v][0]})`;}
function go(d){const cur=new URLSearchParams(location.search).get('variant')||'A';
  const n=keys[(keys.indexOf(cur)+d+keys.length)%keys.length];history.replaceState(null,'','?variant='+n);render();}
prev.onclick=()=>go(-1);next.onclick=()=>go(1);
addEventListener('keydown',e=>{if(e.target.closest('input,textarea,[contenteditable]'))return;
  if(e.key==='ArrowLeft')go(-1);if(e.key==='ArrowRight')go(1);});
render();
</script>"""

if __name__ == "__main__":
    main()
