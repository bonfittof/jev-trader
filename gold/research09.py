"""Micro-scalping cash take profit experiment; offline only. Normalized account
units approximate EUR using constant FX. No broker execution."""
import argparse,json
import numpy as np
import pandas as pd
from research04 import load
from research08 import bars_from,make_signals

CAP=3000.;DAY=86400000
def signals(b1,b5):
    c=b1.close
    tr=pd.concat([b1.high-b1.low,(b1.high-c.shift()).abs(),(b1.low-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    d1=np.sign(c.ewm(span=9,adjust=False,min_periods=21).mean()-c.ewm(span=21,adjust=False,min_periods=21).mean())
    c5=b5.close
    d5=np.sign(c5.ewm(span=9,adjust=False,min_periods=21).mean()-c5.ewm(span=21,adjust=False,min_periods=21).mean())
    # Higher timeframe values become available at candle close.
    d5.index=d5.index+pd.Timedelta(minutes=5)
    decision=b1.index+pd.Timedelta(minutes=1)
    v5=d5.reindex(decision,method="ffill").to_numpy()
    fresh=(b1.index.to_series()-b1.index.to_series().shift(60)==pd.Timedelta(minutes=60))&(atr>0)
    trend=np.where(fresh&(d1==v5),d1,0)
    adaptive=make_signals(b1,1).adaptive.to_numpy()
    return pd.DataFrame(dict(atr=atr,trend=trend,adaptive=adaptive),index=b1.index)

def replay(t,bid,ask,s,pol,target,stop_mult,extra,lag,state):
    eq,peak,dd=state["equity"],state["peak"],state["dd"]
    stopcash=target*stop_mult
    start=eq; n=wins=target_hits=stop_hits=0;gw=gl=0.; blocked=-1;halt=state["halt"];days={};daystart={};seconds=[]
    sessions=set(int(x.timestamp())//86400 for x in s.index if 7<=x.hour<20)
    for stamp,row in s.loc[s[pol]!=0].iterrows():
        if halt:break
        base=int(stamp.timestamp()*1000)+60000
        if not 7<=base//3600000%24<20:continue
        expiry=base+60000
        side=int(row[pol]); earliest=max(base+lag,blocked+lag)
        j=int(np.searchsorted(t,earliest))
        while j<len(t) and t[j]<expiry and not halt:
            now=int(t[j]);day=now//DAY
            daystart.setdefault(day,eq);days.setdefault(day,0.)
            if days[day]<=-.01*daystart[day] or days[day]>=40:break
            if ask[j]-bid[j]>.5:
                j=int(np.searchsorted(t,now+lag));continue
            entry=ask[j] if side==1 else bid[j]
            qty=min(eq/entry,eq*.0025/(max(1.5*row.atr,0.01)+extra))
            if qty<=0:break
            # A trade must fit the current equity risk budget. Reject if immediate
            # round-trip mark would already cross the cash stop due to costs.
            risk=min(stopcash,eq*.0025)
            if qty*(ask[j]-bid[j]+extra)>=risk:
                j=int(np.searchsorted(t,now+lag));continue
            timeout=now+300000
            last=min(int(np.searchsorted(t,timeout)),len(t)-1)
            px=(bid if side==1 else ask)[j:last+1]
            pnl_path=qty*(side*(px-entry)-extra)
            marks=eq+np.minimum(pnl_path,target)
            peaks=np.maximum.accumulate(np.r_[peak,marks])[1:]
            hit=np.flatnonzero((pnl_path>=target)|(pnl_path<=-risk)|((peaks-marks)/peaks>=.05))
            k=j+int(hit[0]) if len(hit) else last
            pnl=min(float(pnl_path[k-j]),target)
            target_hits+=int(pnl>=target);stop_hits+=int(pnl<=-risk)
            marks=marks[:k-j+1];peaks=peaks[:k-j+1]
            dd=max(dd,float(np.max((peaks-marks)/peaks)));peak=max(peak,float(np.max(marks)))
            eq+=pnl;days[day]+=pnl;n+=1;wins+=int(pnl>0);gw+=max(pnl,0);gl+=max(-pnl,0);seconds.append((int(t[k])-now)/1000)
            blocked=int(t[k]); halt=dd>=.05
            # Immediately re-enter after latency only when the last closed-bar
            # signal is still valid. No forced entries on absent signal.
            j=int(np.searchsorted(t,blocked+lag))
    amounts=[days.get(d,0.) for d in sessions]
    state.update(equity=eq,peak=peak,dd=dd,halt=halt)
    return dict(n=n,wins=wins,gw=gw,gl=gl,pnl=eq-start,equity=eq,dd=dd,halt=halt,
       days=len(sessions),positive=sum(x>0 for x in amounts),negative=sum(x<0 for x in amounts),
       goal40=sum(x>=40 for x in amounts),goal45=sum(x>=45 for x in amounts),
       best=max(amounts,default=0),worst=min(amounts,default=0),target_hits=target_hits,stop_hits=stop_hits,
       duration_sum=sum(seconds))

def main():
    a=argparse.ArgumentParser();a.add_argument("--reset",action="store_true");a.add_argument("paths",nargs="+");a=a.parse_args()
    variants=[(p,x,r,c,e,l) for p in ("trend","adaptive") for x in (.5,1.,2.) for r in (1,2) for c,e,l in (("base",.17,250),("stress",.5,1000))]
    states={f"{p}/{x}/{r}/{c}":dict(equity=CAP,peak=CAP,dd=0.,halt=False) for p,x,r,c,e,l in variants}
    out=[]
    for f in a.paths:
        if a.reset:states={key:dict(equity=CAP,peak=CAP,dd=0.,halt=False) for key in states}
        t,bid,ask,b5=load(f)
        if not np.isfinite(bid).all() or not np.isfinite(ask).all() or bid.max()/bid.min()>2:raise ValueError("invalid price scale")
        b1=bars_from(t,bid,ask,1);s=signals(b1,b5)
        k=777;cut=b1.index[k-1]+pd.Timedelta(minutes=1)
        pd.testing.assert_frame_equal(s.iloc[:k],signals(b1.iloc[:k],b5.loc[b5.index+pd.Timedelta(minutes=5)<=cut]),check_freq=False)
        row=dict(file=f,ticks=len(t),begin=str(b1.index.min()),end=str(b1.index.max()),results={})
        for p,x,r,c,e,l in variants:
            key=f"{p}/{x}/{r}/{c}";row["results"][key]=replay(t,bid,ask,s,p,x,r,e,l,states[key])
        out.append(row);print(json.dumps(row,default=lambda v:v.item()),flush=True)
    with open("data/research09_reset.json" if a.reset else "data/research09_results.json","w") as f:json.dump(out,f,indent=2,default=lambda v:v.item())
if __name__=="__main__":main()
