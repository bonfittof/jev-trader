"""Fixed XAU/USD research candidates; screening only, no orders.
Usage: python research02.py normalized.csv
Source OHLC treated as proxy midpoint, not verified IC Markets quote data.
"""
import argparse
import json
import math
from collections import deque
from datetime import timedelta
from statistics import mean, pstdev
from backtest import load_csv, exit_price, backtest

STEP=timedelta(minutes=5)
NAMES=("breakout","pullback","mean_reversion")

class Higher:
    """EMA of completed, contiguous UTC-aligned candles only."""
    def __init__(self, minutes, fast, slow):
        self.minutes=minutes
        self.fast_n=fast
        self.slow_n=slow
        self.fast=self.slow=None
        self.count=0
        self.bucket=None
        self.parts=[]
        self.closed=None

    def add(self,t,c):
        bucket=t.replace(minute=(t.minute//self.minutes)*self.minutes,second=0,microsecond=0)
        if bucket!=self.bucket:
            self.bucket=bucket
            self.parts=[]
        self.parts.append((t,c))
        end=t+STEP
        if end==bucket+timedelta(minutes=self.minutes):
            if len(self.parts)!=self.minutes//5 or any(q[0]!=bucket+j*STEP for j,q in enumerate(self.parts)):
                return
            self.fast=c if self.fast is None else self.fast+2/(self.fast_n+1)*(c-self.fast)
            self.slow=c if self.slow is None else self.slow+2/(self.slow_n+1)*(c-self.slow)
            self.count+=1
            self.closed=end

    def ready(self,end):
        return self.count>=self.slow_n and self.closed is not None and end-self.closed<timedelta(minutes=self.minutes)

def signals(rows):
    states=[Higher(15,20,50),Higher(60,10,30)]
    hist=deque(maxlen=24)
    atr=ema=prev_close=prev_z=None
    previous_time=None
    output=[]
    for i,(t,o,h,l,c) in enumerate(rows):
        if previous_time is not None and t-previous_time!=STEP:
            hist.clear()
            prev_z=None
        for st in states: st.add(t,c)
        tr=h-l if prev_close is None else max(h-l,abs(h-prev_close),abs(l-prev_close))
        atr=tr if atr is None else (13*atr+tr)/14
        old_ema=ema
        ema=c if ema is None else ema+2/21*(c-ema)
        s={name:None for name in NAMES}
        end=t+STEP
        if len(hist)==24 and atr>0 and all(st.ready(end) for st in states):
            m15,h1=states
            trend=1 if all(st.fast>st.slow for st in states) else -1 if all(st.fast<st.slow for st in states) else 0
            high=max(x[2] for x in hist)
            low=min(x[3] for x in hist)
            if trend==1 and c>high: s["breakout"]=(1,1.5*atr)
            if trend==-1 and c<low: s["breakout"]=(-1,1.5*atr)
            if trend==1 and prev_close<=old_ema and c>ema: s["pullback"]=(1,1.5*atr)
            if trend==-1 and prev_close>=old_ema and c<ema: s["pullback"]=(-1,1.5*atr)
            cs=[x[4] for x in list(hist)[-20:]]
            sd=pstdev(cs)
            z=(c-mean(cs))/sd if sd else 0
            if prev_z is not None and abs(m15.fast-m15.slow)<=2*atr:
                if prev_z<=-2<z: s["mean_reversion"]=(1,1.5*atr)
                if prev_z>=2>z: s["mean_reversion"]=(-1,1.5*atr)
            prev_z=z
        else: prev_z=None
        output.append(s)
        hist.append((t,o,h,l,c))
        prev_close=c
        previous_time=t
    return output

def simulate(rows,sigs,name,cost,capital=10000.,risk=.0025):
    eq=peak=capital
    dd=0.
    pos=None
    day=None
    day_start=eq
    brake=False
    trades=[]
    def close(price,reason):
        nonlocal eq,peak,dd,pos
        pnl=pos["qty"]*(pos["side"]*(price-pos["entry"])-cost)
        eq+=pnl
        peak=max(peak,eq)
        dd=max(dd,(peak-eq)/peak)
        trades.append(pnl)
        pos=None
    for i,(t,o,h,l,c) in enumerate(rows):
        if t.date()!=day: day,day_start,brake=t.date(),eq,False
        if eq<=day_start*.99: brake=True
        # Max duration 2h, exit at first available open. Stop gap takes precedence.
        if pos and t-pos["time"]>=timedelta(hours=2):
            side=pos["side"]
            if side*(o-pos["stop"])<=0: close(o,"stop_gap")
            elif side*(o-pos["target"])>=0: close(pos["target"],"target_gap")
            else: close(o,"time")
            if eq<=day_start*.99: brake=True
        if i and pos is None and not brake and eq>0 and rows[i-1][0]+STEP==t and 7<=t.hour<20:
            signal=sigs[i-1][name]
            if signal:
                side,d=signal
                qty=min(eq*risk/(d+cost),eq/o)
                pos={"side":side,"entry":o,"qty":qty,"time":t,"stop":o-side*d,"target":o+side*d*1.5}
        if pos:
            result=exit_price(pos["side"],o,h,l,pos["stop"],pos["target"])
            if result: close(*result)
            else:
                mark=eq+pos["qty"]*(pos["side"]*(c-pos["entry"])-cost)
                peak=max(peak,mark)
                dd=max(dd,(peak-mark)/peak)
    if pos: close(rows[-1][4],"end")
    wins=[p for p in trades if p>0]
    losses=[-p for p in trades if p<0]
    assert math.isclose(eq,capital+sum(trades),rel_tol=1e-10)
    return dict(strategy=name,cost=cost,n=len(trades),ret=100*(eq/capital-1),dd=100*dd,
                win=100*len(wins)/len(trades) if trades else None,
                pf=sum(wins)/sum(losses) if losses else None)

def main(path):
    rows=load_csv(path)
    cut=int(len(rows)*.7)
    full=signals(rows)
    assert signals(rows[:cut])==full[:cut], "future data changed past signals"
    print("PASS causal prefix invariance")
    for label,subset in [("first70",rows[:cut]),("last30",rows[cut:])]:
        ss=signals(subset)
        for name in NAMES:
            for cost in (.5,1.,2.):
                print(label,json.dumps(simulate(subset,ss,name,cost)))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("csv")
    main(p.parse_args().csv)
