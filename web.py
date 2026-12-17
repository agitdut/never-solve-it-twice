#!/usr/bin/env python3
"""Local demo UI (stdlib only, offline). Run: python3 web.py  ->  http://127.0.0.1:8765

Shows the three agents, steps through the synthetic ticket stream one ticket
at a time (cold solve / memory reuse / near-miss guard / escalation), the
decision trace, and live metrics. Data comes from app.run_evaluation(); no
Meko quota, no network calls, no dependencies.
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

import app

HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Never Solve It Twice</title><style>
body{font-family:system-ui,sans-serif;margin:2rem auto;max-width:1000px;padding:0 1rem;background:#0f1115;color:#e8eaf0}
h1{margin-bottom:.2rem}.sub{color:#9aa3b2}.row{display:flex;gap:1rem;flex-wrap:wrap}
.card{background:#171b22;border:1px solid #262c38;border-radius:12px;padding:1rem;flex:1;min-width:180px}
.card.active{border-color:#5eead4}.big{font-size:1.8rem;font-weight:700}
button{background:#5eead4;border:0;border-radius:8px;padding:.6rem 1.2rem;font-weight:700;cursor:pointer}
.tag{padding:.15rem .5rem;border-radius:99px;font-size:.8rem;font-weight:700}
.reused{background:#134e4a;color:#5eead4}.solved-and-learned{background:#3b2f63;color:#c4b5fd}
.escalated{background:#5b2a2a;color:#fca5a5}table{width:100%;border-collapse:collapse;font-size:.9rem}
td,th{padding:.35rem .5rem;border-bottom:1px solid #262c38;text-align:left}
#trace{font-family:ui-monospace,monospace;font-size:.8rem;color:#9aa3b2;max-height:180px;overflow:auto}
</style></head><body>
<h1>Never Solve It Twice</h1>
<p class="sub">Three support agents, one shared memory. Search before solving &rarr; learn from every fix &rarr; prove it.
<br><b>Synthetic dataset, offline run</b> &mdash; Meko Cloud numbers come from the real seeded run, not this page.</p>
<div class="row" id="agents"></div><br>
<div class="row" id="metrics"></div><br>
<p><button id="next">Next ticket</button> <button id="all">Run all</button>
<span id="pos" class="sub"></span></p>
<div class="card" id="current">Press Next ticket.</div><br>
<table><thead><tr><th>Ticket</th><th>Agent</th><th>Kind</th><th>Decision</th><th>Case</th><th>Steps</th><th>Score</th></tr></thead>
<tbody id="rows"></tbody></table><br>
<h3>Decision trace</h3><div class="card" id="trace"></div>
<script>
const D=__DATA__;let i=0;
const agents=["agent-a","agent-b","agent-c"];
function render(){
 const done=D.outcomes.slice(0,i);
 document.getElementById('agents').innerHTML=agents.map(a=>{
  const mine=done.filter(o=>o.agent===a),cur=i&&D.outcomes[i-1].agent===a;
  return `<div class="card ${cur?'active':''}"><b>${a}</b><div class="big">${mine.length}</div>tickets &middot; ${mine.filter(o=>o.mode==='reused').length} reused &middot; ${mine.filter(o=>o.mode==='solved-and-learned').length} learned</div>`}).join('');
 const cold=done.filter(o=>o.mode==='solved-and-learned'),rep=done.filter(o=>o.mode==='reused');
 const avg=a=>a.length?(a.reduce((s,o)=>s+o.steps,0)/a.length).toFixed(2):'-';
 document.getElementById('metrics').innerHTML=
  [['First solve (avg steps)',avg(cold)],['Repeat with memory',avg(rep)],
   ['Near-miss wrong reuse',done.filter(o=>o.kind==='near-miss'&&o.mode==='reused').length+' / '+D.near_miss_total],
   ['Escalated unknowns',done.filter(o=>o.mode==='escalated').length],
   ['Searches / adds so far',i+' / '+cold.length]]
  .map(([k,v])=>`<div class="card">${k}<div class="big">${v}</div></div>`).join('');
 document.getElementById('rows').innerHTML=done.map(o=>`<tr><td>${o.ticket_id}</td><td>${o.agent}</td><td>${o.kind}</td><td><span class="tag ${o.mode}">${o.mode}</span></td><td>${o.case_key||'-'}</td><td>${o.steps}</td><td>${o.search_score||''}</td></tr>`).join('');
 const ids=new Set(done.map(o=>o.ticket_id));
 document.getElementById('trace').innerHTML=D.traces.filter(t=>[...ids].some(id=>t.detail.includes(id))||t.agent==='auditor').slice(-40).map(t=>`${t.agent} &middot; ${t.event} &middot; ${t.detail}`).join('<br>');
 document.getElementById('pos').textContent=i+' / '+D.tickets+' tickets';
 if(i){const o=D.outcomes[i-1];
  document.getElementById('current').innerHTML=`<b>${o.ticket_id}</b> (${o.kind}, ${o.reporter}) &rarr; ${o.agent}<p>&ldquo;${o.text}&rdquo;</p><span class="tag ${o.mode}">${o.mode}</span> ${o.case_key||'no confident case'} &middot; ${o.steps} steps${o.fix_steps.length?'<ol>'+o.fix_steps.map(f=>'<li>'+f+'</li>').join('')+'</ol>':''}`;}
}
document.getElementById('next').onclick=()=>{if(i<D.tickets)i++;render()};
document.getElementById('all').onclick=()=>{i=D.tickets;render()};
render();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/metrics":
            body, ctype = json.dumps(app.run_evaluation()).encode(), "application/json"
        elif self.path == "/":
            body = HTML.replace("__DATA__", json.dumps(app.run_evaluation())).encode()
            ctype = "text/html; charset=utf-8"
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # keep demo terminal clean
        pass


if __name__ == "__main__":
    print("http://127.0.0.1:8765  (offline synthetic demo, Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
