"""Read-only local dashboard. No remote execution or trading routes."""
import argparse,json,sqlite3
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

HTML="""<!doctype html>
<html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>GOLD AI | Paper Monitor</title>
<style>
:root{color-scheme:dark;--bg:#101413;--panel:#1a2220;--line:#35403c;--muted:#a1ada7;--gold:#dcc18c;--green:#91d3ab;--red:#f0a3a0}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:#eaf0ec;font:15px system-ui,sans-serif}main{max-width:1180px;margin:auto;padding:24px}header{display:flex;align-items:center;justify-content:space-between;gap:12px;border-bottom:1px solid var(--line);padding-bottom:18px}h1{font-size:26px;margin:0;color:var(--gold);letter-spacing:.08em}h2{font-size:16px;margin:0 0 16px}p{margin:6px 0;color:var(--muted)}small{color:var(--muted)}.chip{border:1px solid var(--gold);color:var(--gold);border-radius:100px;padding:8px 12px;font-size:12px;white-space:nowrap}.notice{margin:16px 0;padding:12px;border-left:3px solid var(--gold);background:#22251e}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.panel{background:var(--panel);border:1px solid var(--line);padding:17px;border-radius:12px}.metric{font-size:clamp(20px,3vw,32px);font-weight:650;font-variant-numeric:tabular-nums;margin:7px 0 0}.two{margin-top:12px;display:grid;grid-template-columns:2fr 1fr;gap:12px}.green{color:var(--green)}.red{color:var(--red)}canvas{width:100%;height:230px;display:block}.row{display:flex;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid var(--line)}.row:last-child{border:0}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;min-width:470px}th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);font-size:13px}th{color:var(--muted);font-weight:500}#reason{overflow-wrap:anywhere}footer{margin-top:14px;color:var(--muted);font-size:12px}
@media(max-width:750px){main{padding:14px}.grid{grid-template-columns:repeat(2,1fr)}.two{grid-template-columns:1fr}header{align-items:flex-start}}
</style>
<main><header><div><h1>GOLD AI</h1><p>XAU/USD · M5 · registro di ricerca</p></div><div class="chip">PAPER ONLY</div></header>
<div id="notice" class="notice" role="status">Attesa del registro locale. Nessun ordine reale.</div>
<div class="grid">
<div class="panel"><small>Capitale virtuale</small><div id="equity" class="metric">—</div></div>
<div class="panel"><small>P&amp;L chiuso</small><div id="pnl" class="metric">—</div></div>
<div class="panel"><small>Operazioni chiuse</small><div id="trades" class="metric">—</div></div>
<div class="panel"><small>Drawdown massimo</small><div id="dd" class="metric">—</div></div>
</div>
<div class="two"><section class="panel"><h2>Prezzo midpoint · candele chiuse</h2><canvas id="chart" aria-label="Grafico delle ultime chiusure M5"></canvas><small id="range">Nessun dato</small></section>
<section class="panel"><h2>Motore decisionale</h2><div id="action" class="metric">HOLD</div><p id="reason">In attesa</p>
<div class="row"><small>Bid / Ask</small><span id="quote">—</span></div><div class="row"><small>Spread USD/oz</small><span id="spread">—</span></div>
<div class="row"><small>Posizione virtuale</small><span id="position">—</span></div><div class="row"><small>Equity mark-to-market</small><span id="marked">—</span></div>
<div class="row"><small>Freno giornaliero</small><span id="brake">—</span></div><div class="row"><small>Arresto rischio</small><span id="halt">—</span></div></section></div>
<section class="panel" style="margin-top:12px"><h2>Registro eventi</h2><div class="scroll"><table><thead><tr><th>Ora UTC</th><th>Evento</th><th>Dettaglio</th><th>P&amp;L USD</th></tr></thead><tbody id="events"></tbody></table></div></section>
<footer>Solo osservazione e simulazione. Prezzi e costi non equivalgono a esecuzioni del broker. Nessun collegamento per inviare ordini.</footer></main>
<script>
const $=id=>document.getElementById(id), money=x=>Number.isFinite(x)?x.toLocaleString('it-IT',{style:'currency',currency:'USD'}):'—', fmt=x=>Number.isFinite(x)?x.toFixed(2):'—';
function put(id,v){$(id).textContent=v}
function graph(bars){const el=$('chart'),rect=el.getBoundingClientRect(),D=window.devicePixelRatio||1;el.width=Math.round(rect.width*D);el.height=Math.round(rect.height*D);const c=el.getContext('2d');c.scale(D,D);const w=rect.width,h=rect.height;if(bars.length<2){c.fillStyle='#a1ada7';c.fillText('In attesa di dati',15,30);return}
let ys=bars.map(x=>x.close),min=Math.min(...ys),max=Math.max(...ys),span=max-min||1;c.strokeStyle='#35403c';c.fillStyle='#a1ada7';c.font='11px system-ui';for(let i=0;i<4;i++){let y=15+i*(h-35)/3;c.beginPath();c.moveTo(0,y);c.lineTo(w-56,y);c.stroke();c.fillText(fmt(max-i*span/3),w-54,y+4)}
c.strokeStyle='#dcc18c';c.lineWidth=2;c.beginPath();ys.forEach((v,i)=>{let x=4+i*(w-65)/(ys.length-1),y=15+(max-v)*(h-35)/span;i?c.lineTo(x,y):c.moveTo(x,y)});c.stroke();put('range',fmt(ys[ys.length-1])+' USD/oz · '+bars.length+' candele')}
async function refresh(){try{const r=await fetch('/api',{cache:'no-store'});if(!r.ok)throw Error('Registro non disponibile');const {state:s,events}=await r.json();if(!s)throw Error('Avvia il bot');const conf=s.signature.config,q=s.last,d=s.last_decision||{};let age=q?Math.round((Date.now()-q.seen)/1000):null;let live=s.signature.mode.startsWith('mt5-demo:');put('notice',(live?'MT5 demo · osservazione · osservazione':'Replay storico · non quotazioni in diretta')+' | '+s.status+(live&&age!==null?' | ultima ricezione '+age+'s fa':''));
put('equity',money(s.equity));let pnl=s.equity-conf.capital;put('pnl',money(pnl));$('pnl').className='metric '+(pnl>=0?'green':'red');put('trades',s.closed+' / '+s.wins+' vinte');put('dd',(100*s.drawdown).toFixed(2)+'%');put('action',d.action||'HOLD');put('reason',d.reason||'—');put('quote',q?fmt(q.bid)+' / '+fmt(q.ask):'—');put('spread',q?fmt(q.ask-q.bid):'—');put('position',s.position?(s.position.side===1?'LONG':'SHORT')+' · '+fmt(s.position.qty)+' oz':'Nessuna');put('marked',money(s.marked_equity??s.equity));put('brake',s.daily_brake?'ATTIVO':'No');put('halt',s.halted?'ATTIVO':'No');graph(s.bars||[]);
let body=$('events');body.replaceChildren();for(const e of events){let row=document.createElement('tr');for(const v of [new Date(e.ts).toISOString().replace('T',' ').slice(0,19),e.kind,e.body.reason||e.body.action||'',money(e.body.pnl)]){let cell=document.createElement('td');cell.textContent=v;row.append(cell)}body.append(row)}
}catch(e){put('notice','Registro non disponibile: '+e.message);}}
refresh();setInterval(refresh,2000);
</script></html>"""
def snapshot(path):
    uri=Path(path).resolve().as_uri()+"?mode=ro"
    with sqlite3.connect(uri,uri=True,timeout=5) as db:
        row=db.execute("SELECT body FROM state WHERE id=1").fetchone()
        state=json.loads(row[0]) if row else None
        if state:state["bars"]=state["bars"][-100:]
        ev=[{"ts":t,"kind":k,"body":json.loads(b)} for t,k,b in db.execute("SELECT ts,kind,body FROM events ORDER BY id DESC LIMIT 100")]
    return {"state":state,"events":ev}
def serve(path,port=8765):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path=="/":
                content=HTML.encode();typ="text/html; charset=utf-8"
            elif self.path=="/api":
                try:content=json.dumps(snapshot(path),allow_nan=False).encode();typ="application/json"
                except (sqlite3.Error,OSError,ValueError):self.send_error(503);return
            else:self.send_error(404);return
            self.send_response(200);self.send_header("Content-Type",typ);self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(content)));self.send_header("X-Content-Type-Options","nosniff");self.end_headers();self.wfile.write(content)
    ThreadingHTTPServer(("127.0.0.1",port),Handler).serve_forever()
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--db",default="gold_paper.db");p.add_argument("--port",type=int,default=8765)
    a=p.parse_args();print("http://127.0.0.1:"+str(a.port),flush=True);serve(a.db,a.port)
