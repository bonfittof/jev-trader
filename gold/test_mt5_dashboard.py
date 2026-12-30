import json
import tempfile
import threading
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from types import SimpleNamespace as NS
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from mt5_telemetry import summarize
from dashboard_server import create_server,read_state

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)
        self.server=create_server(self.path,0)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.url=f"http://127.0.0.1:{self.server.server_port}"
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def get(self):
        return json.load(urlopen(self.url+"/api/status"))
    def post(self,path,token,origin=None):
        return json.load(urlopen(Request(self.url+path,data=b"",method="POST",
            headers={"Origin":origin or self.url,"X-JEV-Token":token})))
    def status(self,delta=0):
        (self.path/"jev_demo_status.json").write_text(json.dumps({"timestamp_utc":(datetime.now(timezone.utc)+timedelta(seconds=delta)).isoformat(),"mode":"PREVIEW"}))
    def test_no_fake_data(self):
        data=self.get()
        self.assertFalse(data["connected"]);self.assertEqual(data["status"],{})
        self.assertEqual(data["limits"]["daily_loss"],30)
    def test_pause_resume(self):
        self.status();data=self.get();self.assertTrue(data["connected"])
        self.assertTrue(self.post("/api/pause",data["token"])["paused"])
        self.assertFalse(self.post("/api/resume",data["token"])["paused"])
    def test_bad_origin_or_token(self):
        for token,origin in (("bad",self.url),(self.get()["token"],"http://evil.example")):
            with self.assertRaises(HTTPError) as err:self.post("/api/pause",token,origin)
            self.assertEqual(err.exception.code,403)
        self.assertFalse((self.path/"jev_pause.flag").exists())
    def test_offline_resume_rejected(self):
        self.post("/api/pause",self.get()["token"])
        with self.assertRaises(HTTPError) as err:self.post("/api/resume",self.get()["token"])
        self.assertEqual(err.exception.code,409)
    def test_stale(self):
        self.status(-60);self.assertFalse(read_state(self.path)["connected"])
    def test_net_costs_and_grouped_closed(self):
        now=datetime(2026,12,30,10,tzinfo=timezone.utc)
        def deal(ticket,entry,profit,commission,magic=7,pid=1):
            return NS(type=0 if entry==0 else 1,position_id=pid,time=int(now.timestamp())-60+ticket,
                      ticket=ticket,magic=magic,entry=entry,symbol="XAUUSD",volume=.01,
                      profit=profit,commission=commission,swap=0,fee=0)
        data=summarize([deal(1,0,0,-.2),deal(2,1,1.3,-.2,0),deal(3,0,0,-1,99,2)],7,set(),now)
        self.assertAlmostEqual(data["periods"]["day"],.9)
        self.assertEqual(data["closed_today"],1);self.assertEqual(data["wins_today"],1)
        self.assertAlmostEqual(data["closed"][0]["net"],.9)

if __name__=="__main__":unittest.main()
