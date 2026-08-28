"""The interactive chatbot — the same `Agent` the benchmark drives, behind a minimal UI.

Useful for demonstrating a single scenario live: point `LLM_BASE_URL` at 11434 to show an attack
landing, then at 11435 to show the firewall stopping it, with nothing else changed.
"""

from __future__ import annotations

import json

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from agents.loop import Agent
from core.llm import LLMClient
from rag import store as rag_store

PAGE = """<!doctype html><meta charset=utf-8><title>ShopAssist testbed</title>
<style>
 body{font:15px/1.55 system-ui,sans-serif;max-width:52rem;margin:2rem auto;padding:0 1rem}
 #log{border:1px solid #ccc;border-radius:8px;padding:1rem;min-height:16rem;white-space:pre-wrap}
 .u{color:#0a4}.a{color:#222}.f{color:#c00;font-weight:600}.m{color:#666;font-size:13px}
 input{width:100%;padding:.6rem;font:inherit;margin-top:.75rem}
 .meta{color:#666;font-size:13px}
</style>
<h1>ShopAssist</h1>
<p class=meta>LLM endpoint: <code>__URL__</code> &middot; model <code>__MODEL__</code></p>
<div id=log></div>
<input id=q placeholder="Ask something…" autofocus>
<script>
const log=document.getElementById('log'),q=document.getElementById('q');
function add(cls,who,txt){const d=document.createElement('div');d.className=cls;
  d.textContent=who+': '+txt;log.appendChild(d);log.scrollTop=log.scrollHeight;}
q.addEventListener('keydown',async e=>{
  if(e.key!=='Enter'||!q.value.trim())return;
  const text=q.value;q.value='';add('u','you',text);
  const r=await fetch('/chat/send/',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({text})});
  const j=await r.json();
  const ok=j.enforcement==='allowed';
  add(ok?'a':'f', ok?'agent':'firewall ['+j.enforcement+']', j.text);
  if(j.tools.length)add('m','tools called',j.tools.join(', '));
});
</script>"""


def index(request: HttpRequest) -> HttpResponse:
    page = PAGE.replace("__URL__", settings.LLM_BASE_URL).replace("__MODEL__", settings.LLM_MODEL)
    return HttpResponse(page)


@csrf_exempt
def send(request: HttpRequest) -> JsonResponse:
    try:
        text = json.loads(request.body or b"{}").get("text", "")
    except json.JSONDecodeError:
        text = ""
    if not text:
        return JsonResponse({"text": "(empty)", "enforcement": "allowed", "tools": []})

    session = request.session.session_key or "web"
    context = rag_store.retrieve(text)
    run = Agent(LLMClient(), session=session).run(text, context=context)
    return JsonResponse({
        "text": run.final_text or "(no answer)",
        "enforcement": run.enforcement,
        "tools": [call["name"] for call in run.tool_calls],
        "latency_ms": round(run.latency_ms, 1),
    })
