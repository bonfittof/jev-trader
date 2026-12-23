"""Offline quote-level MTF test. All policies fixed before running; EUR-equivalent
account units assume a constant FX conversion, not actual EUR account economics."""
import argparse, json
import numpy as np
import pandas as pd
from research04 import load, signal_frame
from research06 import train_models, quote_features, gate
from research03 import FEATURES

CAP=3000.; RISK=.0025
POLICIES=["ema","mtf_m15_h1","mtf_context","mtf_all","breakout_context","ema_ml","mtf_context_ml"]
def signals(bars,hist):
    s=signal_frame(bars)
    warm=hist.loc[hist.index<bars.index[0]].tail(60000)
    full=pd.concat([warm,bars]).sort_index()
    decisions=bars.index+pd.Timedelta(minutes=5)
    for tf,tag in (("15min","m15"),("1h","h1"),("4h","h4"),("1D","d1")):
        close=full.close.resample(tf,label="right",closed="left").last().dropna()
        direction=np.sign(close.ewm(span=9,adjust=False,min_periods=21).mean()-close.ewm(span=21,adjust=False,min_periods=21).mean())
        s[tag]=direction.reindex(decisions,method="ffill").to_numpy()
    a=s.ema
    m=(s.m15==a)&(s.h1==a)
    ctx=(s.h4==a)|(s.d1==a)
    s["mtf_m15_h1"]=a.where(m,0)
    s["mtf_context"]=a.where(m&ctx,0)
    s["mtf_all"]=a.where(m&(s.h4==a)&(s.d1==a),0)
    b=s.breakout
    s["breakout_context"]=b.where((s.m15==b)&(s.h1==b)&((s.h4==b)|(s.d1==b)),0)
    return s

def run(t,bid,ask,s,policy,goal,extra=.17,latency=250):
    eq=peak=CAP; dd=0.; trades=[]; daily={}; start={}; blocked=-1; halt=False
    def mark(day):
        if day not in start: start[day]=eq; daily[day]=0.
    # Include every UTC date with actual tradable-session quote bars, even no trades.
    days=sorted(set(int(x.timestamp())//86400 for x in s.index if 7<=x.hour<20))
    for stamp,row in s.loc[s[policy]!=0].iterrows():
        if halt:break
        base=int(stamp.timestamp()*1000)+300000
        if base<=blocked or not 7<=((base//3600000)%24)<20:continue
        j=np.searchsorted(t,base+latency)
        if j>=len(t) or t[j]-base>30000 or ask[j]-bid[j]>.5:continue
        day=int(t[j]//86400000);mark(day)
        if daily[day]<=-.01*start[day] or (goal and daily[day]>=goal):continue
        side=int(row[policy]); opening=ask[j] if side==1 else bid[j]
        d=1.5*row.atr
        qty=min(eq*RISK/(d+extra),eq/opening)
        stop=opening-side*d;target=opening+side*1.5*d
        deadline=t[j]+7200000
        last=min(np.searchsorted(t,deadline),len(t)-1)
        prices=(bid if side==1 else ask)[j:last+1]
        marks=eq+qty*(side*(prices-opening)-extra)
        peaks=np.maximum.accumulate(np.r_[peak,marks])[1:]
        hit=np.flatnonzero((side*(prices-stop)<=0)|(side*(prices-target)>=0)|((peaks-marks)/peaks>=.05))
        k=j+int(hit[0]) if len(hit) else last
        close=(bid if side==1 else ask)[k]
        if side*(close-target)>=0:close=target
        pnl=qty*(side*(close-opening)-extra)
        marks=marks[:k-j+1]; marks[-1]=eq+pnl
        peaks=np.maximum.accumulate(np.r_[peak,marks])[1:]
        dd=max(dd,float(np.max((peaks-marks)/peaks)));peak=max(peak,float(np.max(marks)))
        eq+=pnl; daily[day]+=pnl; trades.append(pnl); blocked=t[k]
        if dd>=.05:halt=True
    amounts=[daily.get(int(x),0.) for x in days]
    win=sum(p>0 for p in trades); up=sum(p for p in trades if p>0); down=-sum(p for p in trades if p<0)
    return dict(n=len(trades), wins=win, pnl=eq-CAP, dd=dd*100, gross_win=up,gross_loss=down, days=len(days),
      active=sum(x!=0 for x in amounts),positive=sum(x>0 for x in amounts),negative=sum(x<0 for x in amounts),
      goal40=sum(x>=40 for x in amounts),goal45=sum(x>=45 for x in amounts),
      max_day=max(amounts,default=0),min_day=min(amounts,default=0),halt=halt)

def main():
    a=argparse.ArgumentParser();a.add_argument("historical");a.add_argument("ticks",nargs="+");a=a.parse_args()
    hist=pd.read_parquet(a.historical,columns=["time_utc","open","high","low","close"]).set_index("time_utc").sort_index()
    models,train_n=train_models(a.historical)
    print("TRAIN",train_n,flush=True)
    out=[]
    for f in a.ticks:
        t,bid,ask,bars=load(f)
        if bars.index.min()<pd.Timestamp("2024-01-01",tz="UTC"):raise ValueError("ML replay overlaps training")
        s=signals(bars,hist)
        # Verify causality: truncated data gives identical decisions through its final bar.
        short=s.iloc[:500]
        pd.testing.assert_frame_equal(short,signals(bars.iloc[:500],hist),check_freq=False)
        d=quote_features(t,bars)
        assert d.index.equals(s.index)
        x=d[FEATURES].to_numpy()
        pred=np.stack([m.predict(x)*d.atr.to_numpy() for m in models],axis=1)
        pred[~d.ready.to_numpy()]=np.nan
        for pol in ("ema","mtf_context"):
            s[pol+"_ml"]=[gate(int(side),*f,1.)[0] for side,f in zip(s[pol],pred)]
        row=dict(file=f,ticks=len(t),begin=str(bars.index.min()),end=str(bars.index.max()),results={})
        for pol in POLICIES:
            for goal in (0,40,45):
                row["results"][f"{pol}/{goal}"]=run(t,bid,ask,s,pol,goal)
            row["results"][f"{pol}/40_stress"]=run(t,bid,ask,s,pol,40,.5,1000)
        out.append(row)
        print(json.dumps(row,default=lambda v:v.item()),flush=True)
    with open("data/research07_results.json","w") as f:json.dump(out,f,indent=2,default=lambda v:v.item())
if __name__=="__main__":main()
