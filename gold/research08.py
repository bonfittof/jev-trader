"""Experimental alternative gold strategies, frozen before fresh 2026 holdout.
Offline historical replay only. Account units are EUR-equivalent with constant FX.
"""
import argparse,json
import numpy as np
import pandas as pd
from research04 import load

POLICIES=["pullback_1","reversion_1","session_1","adaptive_1",
          "pullback_5","reversion_5","session_5","adaptive_5"]
CAP=3000.;RISK=.0025
DAY=86400000
def bars_from(t,bid,ask,m):
    idx=pd.to_datetime(t,unit="ms",utc=True)
    return pd.Series((bid+ask)/2,index=idx).resample(f"{m}min").ohlc().dropna()

def make_signals(b,m):
    c=b.close;prev=c.shift()
    atr=pd.concat([b.high-b.low,(b.high-prev).abs(),(b.low-prev).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    e=c.ewm(span=12,adjust=False,min_periods=12).mean()
    # H1 efficiency ratio and M15 direction use only completed bars.
    decision=b.index+pd.Timedelta(minutes=m)
    m15=c.resample("15min",closed="left",label="right").last().dropna()
    h1=c.resample("1h",closed="left",label="right").last().dropna()
    direction=np.sign(m15.ewm(span=9,adjust=False,min_periods=21).mean()-m15.ewm(span=21,adjust=False,min_periods=21).mean())
    er=(h1-h1.shift(12)).abs()/h1.diff().abs().rolling(12).sum()
    dr=direction.reindex(decision,method="ffill").to_numpy()
    eff=er.reindex(decision,method="ffill").to_numpy()
    fresh=(b.index.to_series()-b.index.to_series().shift(60)==pd.Timedelta(minutes=60*m)) & (atr>0)
    pull=np.where((dr==1)&(eff>=.35)&(prev<=e.shift())&(c>e),1,
         np.where((dr==-1)&(eff>=.35)&(prev>=e.shift())&(c<e),-1,0))
    mean=c.rolling(30).mean();sd=c.rolling(30).std()
    z=(c-mean)/sd
    rev=np.where((eff<=.25)&(z.shift()<=-2)&(z>-2)&(z<-.5),1,
        np.where((eff<=.25)&(z.shift()>=2)&(z<2)&(z>.5),-1,0))
    # Fixed UTC opening range windows, not exchange calendars/DST sessions.
    session=np.zeros(len(b),dtype=np.int8)
    for start in (7,13):
        window=b.loc[b.index.hour==start]
        rg=window.groupby(window.index.normalize()).agg(hi=("high","max"),lo=("low","min"),count=("close","size"))
        hi=rg.hi.reindex(b.index.normalize()).to_numpy()
        lo=rg.lo.reindex(b.index.normalize()).to_numpy()
        count=rg["count"].reindex(b.index.normalize()).to_numpy()
        valid=(decision.hour>=start+1)&(decision.hour<start+4)&(count>=int(60/m))
        # Range is fully known by the time the signal is eligible.
        hit=np.where(valid&(c.to_numpy()>hi)&(prev.to_numpy()<=hi)&(dr==1),1,
            np.where(valid&(c.to_numpy()<lo)&(prev.to_numpy()>=lo)&(dr==-1),-1,0))
        session=np.where(hit!=0,hit,session)
    out=pd.DataFrame({"atr":atr,"pullback":np.where(fresh,pull,0),"reversion":np.where(fresh,rev,0),"session":np.where(fresh,session,0)},index=b.index)
    out["adaptive"]=np.where(out.session!=0,out.session,np.where(out.pullback!=0,out.pullback,out.reversion))
    return out

def replay(t,bid,ask,s,pol,m,state,extra=.17,latency=250,goal=40):
    # State persists across nonconsecutive intervals; no trades inserted into missing dates.
    eq,peak,dd=state["equity"],state["peak"],state["dd"]
    daily={};day_start={};blocked=-1;halt=state["halt"];n=0;wins=0;gw=gl=0.;start=eq
    days=set(int(x.timestamp())//86400 for x in s.index if 7<=x.hour<20)
    for stamp,row in s.loc[s[pol]!=0].iterrows():
        if halt:break
        base=int(stamp.timestamp()*1000)+m*60000
        if base<=blocked or not 7<=base//3600000%24<20:continue
        j=np.searchsorted(t,base+latency)
        if j>=len(t) or t[j]-base>min(30000,m*60000) or ask[j]-bid[j]>.5:continue
        day=int(t[j]//DAY);daily.setdefault(day,0.);day_start.setdefault(day,eq)
        if daily[day]<=-.01*day_start[day] or daily[day]>=goal:continue
        side=int(row[pol]);entry=ask[j] if side==1 else bid[j]
        d=1.5*row.atr
        if not np.isfinite(d) or d<=0:continue
        qty=min(eq*RISK/(d+extra),eq/entry)
        stop=entry-side*d;target=entry+side*1.5*d
        deadline=t[j]+(30 if m==1 else 90)*60000
        # First actual executable quote at/after timeout; no synthetic fills.
        kmax=min(np.searchsorted(t,deadline),len(t)-1)
        px=(bid if side==1 else ask)[j:kmax+1]
        marks=eq+qty*(np.minimum(side*(px-entry),1.5*d)-extra)
        peaks=np.maximum.accumulate(np.r_[peak,marks])[1:]
        hit=np.flatnonzero((side*(px-stop)<=0)|(side*(px-target)>=0)|((peaks-marks)/peaks>=.05))
        k=j+int(hit[0]) if len(hit) else kmax
        close=(bid if side==1 else ask)[k]
        pnl=qty*(min(side*(close-entry),1.5*d)-extra)
        marks=marks[:k-j+1];peaks=peaks[:k-j+1]
        dd=max(dd,float(np.max((peaks-marks)/peaks)));peak=max(peak,float(np.max(marks)))
        eq+=pnl;daily[day]+=pnl;n+=1;wins+=int(pnl>0);gw+=max(pnl,0);gl+=max(-pnl,0);blocked=t[k]
        if dd>=.05:halt=True
    amounts=[daily.get(day,0.) for day in days]
    state.update(equity=eq,peak=peak,dd=dd,halt=halt)
    return dict(n=n,wins=wins,gw=gw,gl=gl,pnl=eq-start,days=len(days),positive=sum(x>0 for x in amounts),negative=sum(x<0 for x in amounts),target40=sum(x>=40 for x in amounts),target45=sum(x>=45 for x in amounts),best=max(amounts,default=0),worst=min(amounts,default=0),dd=dd,halt=halt,equity=eq)

def main():
    a=argparse.ArgumentParser();a.add_argument("phase");a.add_argument("paths",nargs="+");a=a.parse_args()
    states={f"{p}/{c}":dict(equity=CAP,peak=CAP,dd=0.,halt=False) for p in POLICIES for c in ("base","stress")}
    allrows=[]
    for f in a.paths:
        t,bid,ask,b5=load(f)
        if not np.isfinite(bid).all() or not np.isfinite(ask).all() or bid.max()/bid.min()>2:
            raise ValueError(f"Suspect mixed price scale: {f}")
        row=dict(file=f,ticks=len(t),begin=str(b5.index.min()),end=str(b5.index.max()),results={})
        for m in (1,5):
            bars=bars_from(t,bid,ask,m) if m==1 else b5
            s=make_signals(bars,m)
            # Check causal equivalence on a prefix ending with a partial session/day.
            k=min(777,len(bars))
            pd.testing.assert_frame_equal(s.iloc[:k],make_signals(bars.iloc[:k],m),check_freq=False)
            for pol in ("pullback","reversion","session","adaptive"):
                for cost,extra,lag in (("base",.17,250),("stress",.5,1000)):
                    key=f"{pol}_{m}/{cost}"
                    row["results"][key]=replay(t,bid,ask,s,pol,m,states[key],extra,lag)
        allrows.append(row);print(json.dumps(row,default=lambda v:v.item()),flush=True)
    with open(f"data/research08_{a.phase}.json","w") as out:json.dump(allrows,out,indent=2,default=lambda v:v.item())
if __name__=="__main__":main()
