"""Research 04: quote-level replay of fixed strategies (offline only).
python research04.py month1.parquet month2.parquet ...
"""
import argparse,json
import numpy as np
import pandas as pd

STEP=300_000
RISK=.0025
CAPITAL=10000.
def load(path):
    d=pd.read_parquet(path,columns=["timestamp","bid","ask"]).sort_values("timestamp",kind="stable")
    if d.isna().any().any() or not ((d.bid>0)&(d.ask>=d.bid)).all():
        raise ValueError("invalid quotes")
    t=d.timestamp.astype("int64").to_numpy()  # input precisely datetime64[ms, UTC]
    if str(d.timestamp.dtype)!="datetime64[ms, UTC]":
        t=d.timestamp.astype("datetime64[ms, UTC]").astype("int64").to_numpy()
    bid=d.bid.to_numpy(); ask=d.ask.to_numpy()
    bars=pd.Series((bid+ask)/2,index=d.timestamp).resample("5min").ohlc().dropna()
    bars.columns=["open","high","low","close"]
    return t,bid,ask,bars

def signal_frame(bars):
    c=bars.close
    tr=pd.concat([bars.high-bars.low,(bars.high-c.shift()).abs(),(bars.low-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    diff=c.ewm(span=9,adjust=False).mean()-c.ewm(span=21,adjust=False).mean()
    cross=np.where((diff.shift()<=0)&(diff>0),1,np.where((diff.shift()>=0)&(diff<0),-1,0))
    trend=c.ewm(span=36,adjust=False).mean()-c.ewm(span=120,adjust=False).mean()
    breakout=np.where((c>bars.high.shift().rolling(24).max())&(trend>0),1,
                      np.where((c<bars.low.shift().rolling(24).min())&(trend<0),-1,0))
    recent=(bars.index.to_series()-bars.index.to_series().shift(24)==pd.Timedelta(hours=2))
    valid=recent&(atr>0)&(np.arange(len(bars))>=120)
    return pd.DataFrame({"atr":atr,"ema":np.where(valid,cross,0),"breakout":np.where(valid,breakout,0)},index=bars.index)

def replay(t,bid,ask,bars,signals,name,extra=0.,latency=250):
    eq=peak=CAPITAL; dd=0.; trades=[]; spreads=[]; blocked_until=-1
    day=None; day_start=eq
    for stamp,row in signals.iterrows():
        if not int(row[name]): continue
        base=int(stamp.timestamp()*1000)+STEP
        if base<=blocked_until: continue
        hour=(stamp+pd.Timedelta(minutes=5)).hour
        if not 7<=hour<20: continue
        j=np.searchsorted(t,base+latency)
        if j>=len(t) or t[j]-base>30_000: continue
        current_day=t[j]//86_400_000
        if current_day!=day: day,day_start=current_day,eq
        if eq<=day_start*.99 or eq<=0: continue
        side=int(row[name])
        opening=ask[j] if side==1 else bid[j]
        d=1.5*row.atr
        quantity=min(eq*RISK/(d+extra),eq/opening)
        stop=opening-side*d
        target=opening+side*1.5*d
        # First real executable quote at/after 2h, or first SL/TP quote before it.
        deadline=t[j]+7_200_000
        last=min(np.searchsorted(t,deadline),len(t)-1)
        close_quotes=(bid if side==1 else ask)[j:last+1]
        hit=np.flatnonzero((side*(close_quotes-stop)<=0)|(side*(close_quotes-target)>=0))
        k=j+int(hit[0]) if len(hit) else last
        # Conservative cap on favorable gap/price improvement at target.
        closing=(bid if side==1 else ask)[k]
        if side*(closing-target)>=0: closing=target
        pnl=quantity*(side*(closing-opening)-extra)
        # Exact quote-path drawdown approx incl. additional costs.
        marks=eq+quantity*(side*((bid if side==1 else ask)[j:k+1]-opening)-extra)
        peaks=np.maximum.accumulate(np.r_[peak,marks])
        dd=max(dd,float(np.max((peaks[1:]-marks)/peaks[1:])))
        peak=max(peak,float(np.max(marks)))
        eq+=pnl; peak=max(peak,eq); dd=max(dd,(peak-eq)/peak)
        trades.append(pnl); spreads.append(ask[j]-bid[j]); blocked_until=t[k]
        if t[k]//86_400_000!=day: day,day_start=t[k]//86_400_000,eq-pnl
    assert np.isclose(eq,CAPITAL+sum(trades))
    w=sum(x for x in trades if x>0); loss=-sum(x for x in trades if x<0)
    return dict(n=len(trades),ret=100*(eq/CAPITAL-1),dd=100*dd,pf=w/loss if loss else None,
                win=100*sum(x>0 for x in trades)/len(trades) if trades else None,
                median_entry_spread=float(np.median(spreads)) if spreads else None)

def main(paths):
    for p in paths:
        t,bid,ask,bars=load(p)
        print("DATA",p,len(t),len(bars),bars.index[0],bars.index[-1],np.quantile(ask-bid,[.5,.9,.99]).tolist(),flush=True)
        s=signal_frame(bars)
        assert s.iloc[:500].equals(signal_frame(bars.iloc[:500]))
        for name in ("ema","breakout"):
            for extra,latency in ((0.,250),(.17,250),(.5,1000)):
                print(name,extra,latency,json.dumps(replay(t,bid,ask,bars,s,name,extra,latency)),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("paths",nargs="+")
    main(p.parse_args().paths)
