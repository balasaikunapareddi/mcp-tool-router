"""Live UI: watch 100 tools narrow to the bound set, stage by stage.

Stdlib http.server only. Routing runs for real on every request (live
Gemini embeddings when a key is configured, labelled offline TF-IDF
otherwise). The "Ask the live model" button performs a real selection
call when a key is present; without one it says so plainly.
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .catalog import REQUESTS, demo_tools
from .guardrails import check_scope
from .llm import GeminiSelector
from .prompts import ROUTER_SYSTEM_PROMPT
from .registry import ToolRegistry
from .router import ToolRouter

_REGISTRY = ToolRegistry(demo_tools())
_ROUTER: ToolRouter | None = None
_SELECTOR = GeminiSelector()


def _router() -> ToolRouter:
    global _ROUTER
    if _ROUTER is None:
        _ROUTER = ToolRouter(_REGISTRY)
    return _ROUTER


def _benchmark() -> dict | None:
    for candidate in (Path("benchmarks/results.json"),
                      Path(__file__).resolve().parents[2] / "benchmarks/results.json"):
        if candidate.exists():
            data = json.loads(candidate.read_text())
            return {k: data[k] for k in ("tools", "requests", "semantic_mode",
                                          "selection_model", "live", "arms")}
    return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # quiet
        pass

    def _send(self, body: bytes, content_type: str):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj):
        self._send(json.dumps(obj).encode(), "application/json")

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send(_PAGE.encode(), "text/html; charset=utf-8")
        elif parsed.path == "/api/meta":
            self._json({
                "tools": [{"name": t.name, "domain": t.domain} for t in _REGISTRY.all()],
                "total_schema_tokens": _REGISTRY.total_schema_tokens(),
                "semantic_mode": _router().semantic_mode,
                "live_model": _SELECTOR.model if _SELECTOR.available else None,
                "prompt": ROUTER_SYSTEM_PROMPT,
                "presets": [r[0] for r in REQUESTS[::6]],
                "benchmark": _benchmark(),
            })
        elif parsed.path == "/api/route":
            q = parse_qs(parsed.query).get("q", [""])[0]
            refusal = check_scope(q)
            if refusal:
                return self._json({"refused": refusal})
            route = _router().route(q, strategy="hybrid")
            self._json({
                "request": q, "bound": route.bound_names,
                "bound_tools": route.bound_mcp_tools(),
                "scores": {s.tool.name: round(s.score, 5) for s in route.bound},
                "lexical": route.stages.get("lexical", []),
                "semantic": route.stages.get("semantic", []),
                "fused": route.stages.get("fused", []),
                "ambiguous": route.ambiguous, "expanded": route.expanded,
                "cache_hit": route.cache_hit,
                "latency_ms": round(route.latency_ms, 2),
                "schema_tokens": route.schema_tokens,
                "total_schema_tokens": _REGISTRY.total_schema_tokens(),
                "total": route.total_registered,
            })
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        if urlparse(self.path).path != "/api/select":
            self.send_response(404); self.end_headers(); return
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length) or b"{}")
        q = str(payload.get("q", ""))
        refusal = check_scope(q)
        if refusal:
            return self._json({"refused": refusal})
        if not _SELECTOR.available:
            return self._json({"error": "No GEMINI_API_KEY configured on the "
                                        "server, so live selection is unavailable. "
                                        "Routing above is real; no model was faked."})
        route = _router().route(q, strategy="hybrid")
        call = _SELECTOR.select(route)
        self._json({"tool": call.tool, "arguments": call.arguments,
                    "valid": call.valid, "errors": call.errors,
                    "prompt_tokens": call.prompt_tokens,
                    "latency_ms": round(call.latency_ms),
                    "model": _SELECTOR.model, "bound": route.bound_names})


_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>mcp-tool-router — 100 tools, one right pick</title>
<style>
:root{--ink:#1d2a38;--muted:#5b6b7a;--bg:#eef2f5;--card:#fff;--line:#d7e0e8;
--navy:#23405e;--teal:#2e7d7b;--amber:#c47b2a;--red:#b04a4a;--green:#2f7d4f}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--ink)}
.wrap{max-width:1180px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:34px;margin:0 0 6px;color:var(--navy)} .hook{font-size:19px;color:var(--muted);margin:0 0 4px}
.mode{font-size:13px;color:var(--teal);font-weight:600;margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;margin:14px 0;box-shadow:0 1px 4px rgba(30,50,70,.06)}
.row{display:flex;gap:10px;flex-wrap:wrap}input[type=text]{flex:1;min-width:280px;padding:12px 14px;font-size:16px;border:1px solid var(--line);border-radius:10px}
button{padding:12px 18px;font-size:15px;border:0;border-radius:10px;background:var(--navy);color:#fff;cursor:pointer}
button.secondary{background:var(--teal)}button:disabled{opacity:.5}
.presets{margin-top:10px;display:flex;gap:8px;flex-wrap:wrap}
.presets button{background:#e6edf3;color:var(--navy);padding:7px 11px;font-size:13px}
.stages{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 12px}
.stage{padding:7px 12px;border-radius:999px;background:#e6edf3;color:var(--muted);font-size:13px;font-weight:600;transition:all .4s}
.stage.on{background:var(--navy);color:#fff}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px}
.chip{font-size:11.5px;padding:6px 8px;border-radius:7px;background:#f0f4f7;border:1px solid var(--line);
white-space:nowrap;overflow:hidden;text-overflow:ellipsis;transition:all .55s;color:var(--muted)}
.chip.keep{background:#dcebe8;border-color:var(--teal);color:var(--ink);font-weight:600}
.chip.bound{background:var(--navy);border-color:var(--navy);color:#fff;font-weight:700}
.chip.dim{opacity:.22}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.stat{background:#f6f9fb;border:1px solid var(--line);border-radius:12px;padding:14px}
.stat b{font-size:26px;display:block;color:var(--navy)} .stat span{font-size:13px;color:var(--muted)}
.boundcard{border:1px solid var(--teal);border-radius:10px;padding:10px 12px;margin:8px 0;background:#f4faf9}
.boundcard b{color:var(--navy)} .boundcard p{margin:4px 0 0;color:var(--muted);font-size:14px}
pre{background:#16222e;color:#d7e6f2;padding:14px;border-radius:10px;overflow:auto;font-size:13px;white-space:pre-wrap}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left}
th{color:var(--navy)} .win{color:var(--green);font-weight:700} .lose{color:var(--red);font-weight:700}
details summary{cursor:pointer;font-weight:600;color:var(--navy)}
</style></head><body><div class="wrap">
<h1>My AI had 100 tools. It couldn't pick the right one.</h1>
<p class="hook">mcp-tool-router binds only the few tools a request needs — lexical + semantic
retrieval over MCP schemas, with an ambiguity fallback that widens the set instead of guessing.</p>
<p class="mode" id="mode">loading…</p>

<div class="card">
 <div class="row">
  <input type="text" id="q" value="Refund $49 to customer C-102 for the duplicate charge">
  <button id="routeBtn" onclick="run()">Route it</button>
  <button class="secondary" id="selectBtn" onclick="selectLive()">Ask the live model</button>
 </div>
 <div class="presets" id="presets"></div>
 <div id="result"></div>
</div>

<div class="card">
 <div class="stages">
  <span class="stage" id="s0">1 · 100 registered</span>
  <span class="stage" id="s1">2 · lexical top-15</span>
  <span class="stage" id="s2">3 · semantic top-15</span>
  <span class="stage" id="s3">4 · hybrid bound set</span>
 </div>
 <div id="grid"></div>
</div>

<div class="card"><div class="stats" id="stats"></div><div id="bound"></div></div>
<div class="card" id="benchCard"><h3 style="margin-top:0;color:var(--navy)">Benchmark — 100 tools, 60 requests, same live model for every arm</h3><div id="bench">No benchmark results file yet. Run <code>python3 examples/demo.py benchmark</code>.</div></div>
<div class="card"><details><summary>System prompt given to the model (prompts.py)</summary><pre id="prompt"></pre></details></div>
</div>
<script>
let META=null, chips={};
const $=id=>document.getElementById(id);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function init(){
  META=await (await fetch('/api/meta')).json();
  $('mode').textContent='Semantic index: '+META.semantic_mode+' · '+
    (META.live_model?('live selection model: '+META.live_model):'no API key on server — routing is real, live selection disabled (nothing faked)')+
    ' · all 100 schemas ≈ '+META.total_schema_tokens.toLocaleString()+' tokens';
  $('prompt').textContent=META.prompt;
  $('presets').innerHTML=META.presets.map(p=>`<button onclick="preset(this)">${p}</button>`).join('');
  $('grid').innerHTML=META.tools.map(t=>`<div class="chip" id="chip-${t.name}" title="${t.domain}">${t.name}</div>`).join('');
  META.tools.forEach(t=>chips[t.name]=$( 'chip-'+t.name));
  renderBench();
  const params=new URLSearchParams(location.search);
  if(params.get('q')) $('q').value=params.get('q');
  run(params.get('final')==='1');
}
function preset(btn){$('q').value=btn.textContent;run(false);}
function stage(n){[0,1,2,3].forEach(i=>$('s'+i).classList.toggle('on',i===n));}
function paint(keep,bound){
  Object.entries(chips).forEach(([name,el])=>{
    el.className='chip'+(bound&&bound.includes(name)?' bound':keep&&keep.includes(name)?' keep':' dim');
  });
}
async function run(final){
  const q=$('q').value; $('result').innerHTML='';
  const r=await (await fetch('/api/route?q='+encodeURIComponent(q))).json();
  if(r.refused){$('result').innerHTML='<p class="lose">'+r.refused+'</p>';return;}
  const lex=r.lexical.map(x=>x[0]), sem=r.semantic.map(x=>x[0]);
  const steps=[[0,null,null],[1,lex,null],[2,sem,null],[3,[...lex,...sem],r.bound]];
  for(const [n,keep,bound] of steps){
    stage(n);
    if(n===0){Object.values(chips).forEach(el=>el.className='chip');}
    else paint(keep,bound);
    if(!final) await sleep(750);
  }
  const saved=Math.round(100*(1-r.schema_tokens/r.total_schema_tokens));
  $('stats').innerHTML=`
   <div class="stat"><b>100 → ${r.bound.length}</b><span>tools bound for this request</span></div>
   <div class="stat"><b>${r.schema_tokens}</b><span>schema tokens (vs ${r.total_schema_tokens.toLocaleString()} for all 100, −${saved}%)</span></div>
   <div class="stat"><b>${r.latency_ms} ms</b><span>routing latency${r.cache_hit?' (cache hit)':''}</span></div>
   <div class="stat"><b>${r.expanded?'expanded':'confident'}</b><span>${r.expanded?'ambiguity fallback widened top-5 → top-10':'top candidates were clearly separated'}</span></div>`;
  $('bound').innerHTML='<h3 style="color:var(--navy)">Bound tools the model may choose from</h3>'+
    r.bound_tools.map(t=>`<div class="boundcard"><b>${t.name}</b> <span style="color:var(--muted)">score ${r.scores[t.name]}</span><p>${t.description}</p></div>`).join('');
}
async function selectLive(){
  $('selectBtn').disabled=true; $('result').innerHTML='<p>Asking the live model…</p>';
  const r=await (await fetch('/api/select',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({q:$('q').value})})).json();
  $('selectBtn').disabled=false;
  if(r.error||r.refused){$('result').innerHTML='<p class="lose">'+(r.error||r.refused)+'</p>';return;}
  $('result').innerHTML=`<p class="${r.valid?'win':'lose'}">${r.model} chose <b>${r.tool}</b>
    from ${r.bound.length} bound tools · ${r.prompt_tokens} prompt tokens · ${r.latency_ms} ms ·
    ${r.valid?'arguments valid against schema':'INVALID: '+r.errors.join('; ')}</p>
    <pre>${JSON.stringify(r.arguments,null,2)}</pre>`;
}
function renderBench(){
  const b=META.benchmark; if(!b) return;
  const labels={all_tools:'All 100 tools bound',static:'Static domain (10)',semantic:'Semantic top-5',hybrid:'Hybrid + fallback'};
  const rows=Object.entries(b.arms).map(([k,a])=>`<tr><td>${labels[k]||k}</td>
    <td>${a.correct_selection??'—'}/${b.requests}</td><td>${a.correct_args??'—'}/${b.requests}</td>
    <td>${a.gold_recall}/${b.requests}</td><td>${a.mean_bound_size}</td>
    <td>${Math.round(a.mean_schema_tokens).toLocaleString()}</td>
    <td>${a.mean_prompt_tokens?Math.round(a.mean_prompt_tokens).toLocaleString():'—'}</td>
    <td>${Math.round(a.mean_total_ms)} ms</td></tr>`).join('');
  $('bench').innerHTML=`<p style="color:var(--muted)">Selection model: ${b.selection_model||'not measured'} · semantic: ${b.semantic_mode}</p>
   <table><tr><th>Strategy</th><th>Correct tool</th><th>Correct args</th><th>Gold recall</th>
   <th>Mean bound</th><th>Schema tokens</th><th>Prompt tokens (API)</th><th>Mean latency</th></tr>${rows}</table>`;
}
init();
</script></body></html>"""


def serve(host: str = "127.0.0.1", port: int = 8766) -> None:
    _router()  # build indexes up front (live embeddings if keyed)
    print(f"mcp-tool-router UI: http://{host}:{port}  "
          f"(semantic={_router().semantic_mode}, "
          f"live_model={_SELECTOR.model if _SELECTOR.available else 'none'})")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    serve(port=int(os.environ.get("PORT", "8766")))
