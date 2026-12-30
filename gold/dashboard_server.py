"""Private loopback JEV dashboard. Open via Windows App on the VPS."""
import argparse
import json
import secrets
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parent
LIMITS={"capital":3000,"daily_loss":30,"max_positions":2,"max_attempts":10,"risk_per_trade":3,"drawdown":60}

def read_state(folder):
    folder=Path(folder)
    try:
        raw=json.loads((folder/"jev_demo_status.json").read_text(encoding="utf-8"))
        if not isinstance(raw,dict): raise ValueError()
        ts=datetime.fromisoformat(raw["timestamp_utc"])
        age=(datetime.now(timezone.utc)-ts).total_seconds()
        fresh=-2<=age<=15
    except (OSError,ValueError,TypeError,KeyError):
        raw={};fresh=False
    mode=raw.get("mode")
    running=fresh and mode in ("DEMO_ARMED","PREVIEW")
    return {"connected":running,"paused":(folder/"jev_pause.flag").exists(),
            "status":raw if fresh else {}, "last_timestamp":raw.get("timestamp_utc"),
            "limits":LIMITS,"stale":not fresh}

def create_server(folder,port=8765):
    folder=Path(folder).resolve()
    token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,data,mime="application/json; charset=utf-8"):
            if not isinstance(data,bytes):data=json.dumps(data,allow_nan=False).encode()
            self.send_response(status);self.send_header("Content-Type",mime)
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
        def trusted(self):
            return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}")
        def do_GET(self):
            if not self.trusted():return self.reply(403,{"error":"Local access only"})
            path=urlparse(self.path).path
            if path=="/":
                return self.reply(200,(ROOT/"dashboard.html").read_bytes(),"text/html; charset=utf-8")
            if path=="/api/status":
                state=read_state(folder);state["token"]=token
                return self.reply(200,state)
            return self.reply(404,{"error":"Not found"})
        def do_POST(self):
            origin=self.headers.get("Origin")
            if (not self.trusted() or origin!=f"http://{self.headers.get('Host')}"
                or not secrets.compare_digest(self.headers.get("X-JEV-Token",""),token)):
                return self.reply(403,{"error":"Request not authorized"})
            path=urlparse(self.path).path
            pause=folder/"jev_pause.flag"
            if path=="/api/pause":
                pause.touch(exist_ok=True)
            elif path=="/api/resume":
                if not read_state(folder)["connected"]:
                    return self.reply(409,{"error":"Bot offline: resume unavailable"})
                pause.unlink(missing_ok=True)
            else:return self.reply(404,{"error":"Not found"})
            return self.reply(200,{"paused":pause.exists()})
        def log_message(self,*args):pass
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=8765);p.add_argument("--folder",default=".")
    a=p.parse_args()
    server=create_server(a.folder,a.port)
    print(f"JEV dashboard: http://127.0.0.1:{server.server_port}",flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
