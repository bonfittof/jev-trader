"""Read-only dashboard data from the dedicated demo terminal; no credentials."""
import math
import time
from datetime import datetime, timezone, timedelta

def stamp(t):
    return datetime.fromtimestamp(t,timezone.utc).isoformat()

def num(x):
    v=float(x)
    if not math.isfinite(v): raise ValueError("Non-finite broker data")
    return v

def deal_net(d):
    return sum(num(getattr(d,k,0)) for k in ("profit","commission","swap","fee"))

def summarize(deals, magic, open_ids, now, trade_types=(0,1), exit_types=(1,3), entry_type=0):
    """Only position-linked buy/sell deal costs. Unassigned account fees excluded."""
    groups={}
    for d in deals:
        if d.type in trade_types and d.position_id:
            groups.setdefault(d.position_id,[]).append(d)
    today=now.replace(hour=0,minute=0,second=0,microsecond=0)
    periods={"day":today,"week":today-timedelta(days=today.weekday()),"month":today.replace(day=1)}
    totals={k:0. for k in periods}
    closed=[]
    for pid,rows in groups.items():
        rows.sort(key=lambda d:(d.time,d.ticket))
        if not any(d.magic==magic and d.entry==entry_type for d in rows):
            continue
        for d in rows:
            for k,start in periods.items():
                if start.timestamp()<=d.time<=now.timestamp(): totals[k]+=deal_net(d)
        if pid not in open_ids and rows[-1].entry in exit_types:
            closed.append({"symbol":rows[0].symbol,"side":"BUY" if rows[0].type==trade_types[0] else "SELL",
                           "time":stamp(rows[-1].time),"volume":sum(num(d.volume) for d in rows if d.entry==entry_type),
                           "net":round(sum(deal_net(d) for d in rows),2)})
    closed.sort(key=lambda r:r["time"],reverse=True)
    daily=[r for r in closed if r["time"]>=stamp(today.timestamp())]
    return {"periods":{k:round(v,2) for k,v in totals.items()},"closed_today":len(daily),
            "wins_today":sum(r["net"]>0 for r in daily),"closed":closed[:50]}

class Telemetry:
    def __init__(self, mt5, magic):
        self.m=mt5;self.magic=magic;self.cached=None;self.last=0;self.series=[]
    def snapshot(self,a,symbol):
        now=time.time();utc=datetime.fromtimestamp(now,timezone.utc)
        pos=self.m.positions_get()
        if pos is None: return {"telemetry_error":"posizioni non disponibili"}
        actual=[p for p in pos if p.magic==self.magic]
        open_rows=[dict(symbol=p.symbol,side="BUY" if p.type==self.m.ORDER_TYPE_BUY else "SELL",
                        volume=num(p.volume),entry=num(p.price_open),sl=num(p.sl),tp=num(p.tp),
                        floating=round(num(p.profit)+num(p.swap),2),time=stamp(p.time)) for p in actual]
        if self.cached is None or now-self.last>=15:
            rows=self.m.history_deals_get(datetime(1970,1,1,tzinfo=timezone.utc),utc+timedelta(seconds=1))
            self.last=now
            self.cached=None if rows is None else summarize(rows,self.magic,{p.identifier for p in actual},utc)
        if not self.series or now-self.series[-1]["t"]>=30:
            self.series.append({"t":int(now),"equity":num(a.equity)});self.series=self.series[-1440:]
        return {"account":{"balance":num(a.balance),"equity":num(a.equity),"currency":a.currency,
                           "margin":num(a.margin),"floating":round(num(a.equity)-num(a.balance),2)},
                "asset":symbol,"positions":open_rows,"performance":self.cached,
                "history_updated_utc":stamp(self.last) if self.cached is not None else None,
                "equity_series":self.series}
