"""GOLD AI paper-only observer. No broker order API exists in this module.
A single writer per SQLite database; read-only dashboard in a separate process.
"""
import argparse,csv,hashlib,json,math,sqlite3,time
from pathlib import Path
from datetime import datetime,timezone,timedelta

STEP=300000
VERSION="gold-paper-v1"
DEFAULT={"capital":10000.,"risk":.0025,"extra_cost":.17,"max_spread":.50,
         "daily_loss":.01,"max_drawdown":.05,"latency_ms":250,"max_hold_ms":7200000}
def iso(ms): return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat()
def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1048576),b""):h.update(chunk)
    return h.hexdigest()
def connect(path):
    db=sqlite3.connect(path,timeout=10)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS quotes(id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, seen INTEGER NOT NULL, bid REAL NOT NULL, ask REAL NOT NULL);
    """)
    return db
class Engine:
    def __init__(self,db,provider,mode,key="monitor-only",config=None):
        self.db=db;self.provider=provider
        self.cfg={**DEFAULT,**(config or {})}
        c=self.cfg
        if not (all(math.isfinite(v) and v>0 for v in c.values()) and c["risk"]<=.01 and c["daily_loss"]<=.03 and c["max_drawdown"]<=.1):
            raise ValueError("invalid paper risk settings")
        old=db.execute("SELECT body FROM state WHERE id=1").fetchone()
        signature={"version":VERSION,"mode":mode,"model":key,"config":c}
        if old:
            self.s=json.loads(old[0])
            if self.s["signature"]!=signature:raise ValueError("Database signature differs; use new database")
        else:
            self.s={"signature":signature,"equity":c["capital"],"peak":c["capital"],"drawdown":0.,
                    "last":None,"bar":None,"bars":[],"pending":None,"position":None,"day":None,
                    "day_start":c["capital"],"daily_brake":False,"halted":False,"closed":0,"wins":0,
                    "status":"waiting","last_decision":{"action":"HOLD","reason":"warmup"}}
        self.flush()
    def event(self,t,kind,**payload):
        self.db.execute("INSERT INTO events(ts,kind,body) VALUES(?,?,?)",(t,kind,json.dumps(payload,allow_nan=False)))
    def flush(self):
        self.db.execute("INSERT OR REPLACE INTO state(id,body) VALUES(1,?)",(json.dumps(self.s,allow_nan=False),))
        self.db.commit()
    def mark(self,bid,ask):
        s=self.s;p=s["position"]
        mark=s["equity"]
        if p:
            executable=bid if p["side"]==1 else ask
            mark+=p["qty"]*(p["side"]*(executable-p["entry"])-self.cfg["extra_cost"])
        s["peak"]=max(s["peak"],mark)
        s["drawdown"]=max(s["drawdown"],(s["peak"]-mark)/s["peak"])
        if s["drawdown"]>=self.cfg["max_drawdown"]:s["halted"]=True
        s["marked_equity"]=mark
        return mark
    def close(self,t,bid,ask,reason):
        s=self.s;p=s["position"];price=bid if p["side"]==1 else ask
        if reason=="target" and p["side"]*(price-p["target"])>0:price=p["target"]
        pnl=p["qty"]*(p["side"]*(price-p["entry"])-self.cfg["extra_cost"])
        s["equity"]+=pnl;s["closed"]+=1;s["wins"]+=int(pnl>0);s["position"]=None
        self.event(t,"PAPER_CLOSE",**p,exit=price,pnl=pnl,reason=reason,equity=s["equity"])
        self.mark(bid,ask)
    def tick(self,t,bid,ask,seen=None):
        t=int(t);seen=t if seen is None else int(seen)
        bid=float(bid);ask=float(ask)
        if not(math.isfinite(bid) and math.isfinite(ask) and 0<bid<=ask and t>0 and seen>=t-2000):
            return False
        s=self.s;prev=s["last"]
        # One quote per millisecond; duplicates and out-of-order quotes ignored.
        if prev and t<=prev["ts"]:return False
        s["last"]={"ts":t,"seen":seen,"bid":bid,"ask":ask}
        self.db.execute("INSERT INTO quotes(ts,seen,bid,ask) VALUES(?,?,?,?)",(t,seen,bid,ask))
        s["status"]="observing"; day=t//86400000
        if s["day"]!=day:
            s["day"]=day;s["day_start"]=s["equity"];s["daily_brake"]=False
        if prev and t-prev["ts"]>30000:
            s["pending"]=None
            self.event(t,"GAP",duration_ms=t-prev["ts"])
        stale=seen-t>30000 or t-seen>2000
        # Always handle virtual exits first; no reentry on same tick.
        closed=False;p=s["position"]
        if p:
            price=bid if p["side"]==1 else ask
            self.mark(bid,ask)
            reason="stop" if p["side"]*(price-p["stop"])<=0 else "target" if p["side"]*(price-p["target"])>=0 else "risk_halt" if s["halted"] else "timeout" if t-p["opened"]>=self.cfg["max_hold_ms"] else None
            if reason:self.close(t,bid,ask,reason);closed=True
        if s["equity"]<=s["day_start"]*(1-self.cfg["daily_loss"]):s["daily_brake"]=True
        bucket=t//STEP*STEP;mid=(bid+ask)/2
        b=s["bar"]
        if b and bucket>b["time"]:
            # Do not backfill missing intervals or trade on old signals after reconnect.
            s["bars"].append(b);s["bars"]=s["bars"][-1500:]
            s["bar"]=None
            if bucket==b["time"]+STEP and not stale and not (prev and t-prev["ts"]>30000):
                try:
                    side,atr,why=self.provider(s["bars"])
                    if side not in (-1,0,1) or not math.isfinite(atr) or atr<0 or (side and atr<=0):raise ValueError("invalid model signal")
                except Exception:
                    side,atr,why=0,0.,"model_error"
                action="LONG" if side==1 else "SHORT" if side==-1 else "HOLD"
                if s["position"] or s["halted"] or s["daily_brake"]:
                    side=0;action="HOLD";why="risk_or_position"
                s["last_decision"]={"action":action,"reason":why,"ts":t}
                self.event(t,"SIGNAL",action=action,reason=why,bar=b["time"])
                decision_seen=max(bucket,seen,int(time.time()*1000)) if s["signature"]["mode"].startswith("mt5-demo:") else max(bucket,seen)
                s["pending"]={"side":side,"atr":atr,"ready":decision_seen+self.cfg["latency_ms"],"expires":bucket+30000} if side else None
            else:
                s["pending"]=None;s["last_decision"]={"action":"HOLD","reason":"gap_or_stale","ts":t}
        if s["bar"] is None:s["bar"]={"time":bucket,"open":mid,"high":mid,"low":mid,"close":mid,"tick_volume":1}
        else:
            z=s["bar"];z["high"]=max(z["high"],mid);z["low"]=min(z["low"],mid);z["close"]=mid;z["tick_volume"]+=1
        pending=s["pending"]
        if pending and (t>pending["expires"] or seen>pending["expires"] or s["halted"] or s["daily_brake"] or stale or closed):
            s["pending"]=None;pending=None
        if pending and t>=pending["ready"] and not s["position"]:
            hour=datetime.fromtimestamp(t/1000,timezone.utc).hour
            if not 7<=hour<20 or ask-bid>self.cfg["max_spread"]:
                self.event(t,"BLOCKED",reason="session_or_spread");s["pending"]=None
            else:
                side=pending["side"];entry=ask if side==1 else bid;d=1.5*pending["atr"]
                qty=min(s["equity"]*self.cfg["risk"]/(d+self.cfg["extra_cost"]),s["equity"]/entry)
                if qty>0:
                    p={"side":side,"entry":entry,"qty":qty,"opened":t,"stop":entry-side*d,"target":entry+side*1.5*d}
                    s["position"]=p;self.event(t,"PAPER_OPEN",**p)
                s["pending"]=None
        self.mark(bid,ask)
        return True
def provider_for(training):
    if not training:
        return lambda bars:(0,0.,"monitor_only"),"monitor-only"
    import numpy as np,pandas as pd,tempfile
    from research06 import train_models,gate
    from research03 import prepare,FEATURES
    from research04 import signal_frame
    models,n=train_models(training)
    def provider(bars):
        if len(bars)<120:return 0,0.,"warmup"
        d=pd.DataFrame(bars)
        d["time_utc"]=pd.to_datetime(d.pop("time"),unit="ms",utc=True)
        d=d.set_index("time_utc")
        signal=signal_frame(d).iloc[-1]
        if not int(signal.ema):return 0,0.,"no_technical_signal"
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"bars.parquet";d.reset_index().to_parquet(p)
            f=prepare(p).iloc[-1]
        if not bool(f.ready):return 0,0.,"missing_features"
        x=f[FEATURES].to_numpy(dtype=float).reshape(1,-1)
        long,short=[float(m.predict(x)[0]*f.atr) for m in models]
        side,reason=gate(int(signal.ema),long,short,1.)
        return side,float(signal.atr),reason
    return provider,"ema-ml1:"+sha(training)
def replay_file(path):
    if str(path).lower().endswith(".parquet"):
        import pandas as pd
        d=pd.read_parquet(path,columns=["timestamp","bid","ask"]).sort_values("timestamp",kind="stable")
        for t,b,a in d.itertuples(index=False,name=None):
            yield int(t.timestamp()*1000),b,a
    else:
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                t=datetime.fromisoformat(r["timestamp"].replace("Z","+00:00"))
                if t.tzinfo is None:raise ValueError("CSV timestamp needs timezone")
                yield int(t.timestamp()*1000),float(r["bid"]),float(r["ask"])
def mt5_feed(engine,symbol,seconds):
    import MetaTrader5 as mt5
    if not mt5.initialize():raise RuntimeError("MT5 initialization failed")
    start=time.monotonic()
    try:
        info=mt5.symbol_info(symbol)
        if info is None or info.currency_base!="XAU" or info.currency_profit!="USD":
            raise RuntimeError("Exact XAU/USD symbol required")
        if not mt5.symbol_select(symbol,True):raise RuntimeError("Symbol unavailable")
        while not seconds or time.monotonic()-start<seconds:
            account=mt5.account_info()
            if account is None or account.trade_mode!=mt5.ACCOUNT_TRADE_MODE_DEMO:
                raise RuntimeError("Demo account only; observer stopped")
            now=int(time.time()*1000)
            last=engine.s["last"]
            # Never backdate a virtual entry on a stale backlog. Record only recent quotes.
            since=max(now-30000,last["ts"] if last else now-1000)
            ticks=mt5.copy_ticks_range(symbol,datetime.fromtimestamp(since/1000,timezone.utc),
                                      datetime.fromtimestamp(now/1000,timezone.utc),mt5.COPY_TICKS_INFO)
            if ticks is None:
                engine.s["status"]="feed_error";engine.s["pending"]=None
            else:
                for q in ticks:
                    engine.tick(int(q["time_msc"]),q["bid"],q["ask"],now)
                if not engine.s["last"] or now-engine.s["last"]["ts"]>30000:
                    engine.s["status"]="waiting_for_fresh_quote";engine.s["pending"]=None
            engine.flush();time.sleep(.5)
    finally:
        mt5.shutdown()
def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        db=connect(Path(td)/"test.db")
        p=lambda bars:(1,1.,"synthetic_test") if len(bars)==1 else (0,0.,"test_hold")
        e=Engine(db,p,"synthetic")
        t=int(datetime(2025,1,1,10,tzinfo=timezone.utc).timestamp()*1000)
        e.tick(t,2000,2000.2);e.tick(t+299900,2000,2000.2)
        e.tick(t+300000,2000,2000.2);assert e.s["position"] is None
        e.tick(t+300500,2000,2000.2);assert e.s["position"]
        e.flush();e=Engine(db,p,"synthetic");assert e.s["position"]
        e.tick(t+301000,1997,1997.2);assert e.s["closed"]==1 and e.s["equity"]<10000
        assert not e.tick(t+301000,1997,1997.2)
        e.flush();assert db.execute("SELECT count(*) FROM events WHERE kind='PAPER_CLOSE'").fetchone()[0]==1
        db.close()
    print("PASS: latency, simulated entry, restart, stop loss, duplicate suppression, audit log")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",default="gold_paper.db");p.add_argument("--training");p.add_argument("--symbol",default="XAUUSD")
    p.add_argument("--replay");p.add_argument("--observe",action="store_true");p.add_argument("--seconds",type=int,default=0)
    p.add_argument("--self-test",action="store_true");p.add_argument("--limit",type=int,default=0)
    a=p.parse_args()
    if a.self_test:selftest();return
    if bool(a.replay)==bool(a.observe):p.error("select either --replay or --observe")
    # Exclusive one-writer lock. On crash inspect process before removing stale lock manually.
    lock=Path(str(a.db)+".writer.lock")
    fd=lock.open("x");fd.write(str(__import__("os").getpid()));fd.close()
    try:
        provider,key=provider_for(a.training)
        mode="mt5-demo:"+a.symbol if a.observe else "historical-replay:"+sha(a.replay)
        db=connect(a.db);e=Engine(db,provider,mode,key)
        try:
            if a.observe:mt5_feed(e,a.symbol,a.seconds)
            else:
                for i,(t,b,ask) in enumerate(replay_file(a.replay),1):
                    if a.training and t<1704067200000:raise ValueError("ML replay must start on or after 2024-01-01 UTC")
                    e.tick(t,b,ask)
                    if i%1000==0:e.flush()
                    if a.limit and i>=a.limit:break
        finally:
            e.s["status"]="stopped";e.flush();db.close()
        print(json.dumps({k:e.s.get(k) for k in ("status","closed","wins","equity","drawdown","position")},indent=2))
    finally:lock.unlink(missing_ok=True)
if __name__=="__main__":main()
