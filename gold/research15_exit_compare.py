"""Offline comparison of MT5 base vs dynamic exit. Independent monthly windows.
Bid/ask tick replay; broker contract, costs, FX and margin are explicit proxies.
"""
import argparse,json,math
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from mt5_exit_engine import policy,ACTIVATE_EUR,PROTECT_EUR,TRAIL_FRACTION
CAP=3000.;RISK=3.;DAY_LOSS=30.;DD=60.;MAX_TRADES=10
FX=.92;QTY=1.;POINT=.01
FRAMES=("15min","1h","4h","1D")

def roll_ema(x,n,span):
    a=2/(span+1);w=a*(1-a)**np.arange(n-1,-1,-1);w[0]=(1-a)**(n-1)
    out=np.full(len(x),np.nan)
    if len(x)>=n:out[n-1:]=sliding_window_view(x,n)@w
    return out

def features(bars):
    c=bars.close.to_numpy(float)
    fast=roll_ema(c,150,9)-roll_ema(c,150,21)
    # Live before value uses the first 149 of the same rolling window, not previous 150.
    before=np.r_[np.nan,roll_ema(c,149,9)[:-1]-roll_ema(c,149,21)[:-1]]
    cross=np.where((before<=0)&(fast>0),1,np.where((before>=0)&(fast<0),-1,0))
    tr=np.maximum.reduce([bars.high.to_numpy()[1:]-bars.low.to_numpy()[1:],abs(bars.high.to_numpy()[1:]-c[:-1]),abs(bars.low.to_numpy()[1:]-c[:-1])])
    atr=np.full(len(c),np.nan)
    if len(tr)>=149:
        w=(1-1/14)**np.arange(148,-1,-1)/14
        w[:14]=(1-1/14)**135/14
        atr[149:]=sliding_window_view(tr,149)@w
    start=bars.index
    end=start+pd.Timedelta(minutes=5)
    valid=(start.to_series().diff(24)==pd.Timedelta(hours=2)).to_numpy()
    for f in FRAMES:
        h=bars.close.resample(f,label="right",closed="left").last().dropna()
        d=np.sign(roll_ema(h.to_numpy(),150,36)-roll_ema(h.to_numpy(),150,120))
        align=pd.Series(d,index=h.index).reindex(end,method="ffill").to_numpy()
        cross=np.where(align==cross,cross,0)
    cross=np.where(valid & np.isfinite(atr) & (atr>0),cross,0)
    after80=roll_ema(c,80,9)-roll_ema(c,80,21)
    before80=np.r_[np.nan,roll_ema(c,79,9)[:-1]-roll_ema(c,79,21)[:-1]]
    return pd.DataFrame(dict(side=cross,atr=atr,mb=before80,ma=after80,valid=valid),index=end)

def load(path,hist):
    d=pd.read_parquet(path,columns=["timestamp","bid","ask"]).sort_values("timestamp",kind="stable")
    t=d.timestamp.astype("datetime64[ms, UTC]").astype("int64").to_numpy()
    bid=d.bid.to_numpy(float);ask=d.ask.to_numpy(float)
    if not (np.isfinite(bid).all() and np.isfinite(ask).all() and (bid>0).all() and (ask>=bid).all()):raise ValueError("invalid quotes")
    bars=pd.Series(bid,index=d.timestamp).resample("5min").ohlc().dropna()
    reference=hist.loc[bars.index[0]:bars.index[-1],"close"].median()
    ratio=float(np.median(bid)/reference)
    if not math.isfinite(ratio) or not .8<=ratio<=1.2:
        raise ValueError(f"price scale mismatch vs reference: ratio={ratio:.5f}")
    full=pd.concat([hist.loc[hist.index<bars.index[0]].tail(90000),bars]).sort_index()
    feat=features(full)
    # Verify that a prefix recomputed without future bars gives identical decisions.
    cutoff=full.index[-1]-pd.Timedelta(days=2)
    prefix=full.loc[full.index<=cutoff]
    check=features(prefix).iloc[-80:]
    pd.testing.assert_frame_equal(check,feat.loc[check.index],check_freq=False)
    return t,bid,ask,bars,feat.loc[bars.index[0]+pd.Timedelta(minutes=5):]

def simulate(t,bid,ask,bars,s,dynamic,cost,slip,leverage):
    # Quotes sampled at 2s; SL/TP checked on every tick between polls.
    fst=int(t[0]//2000*2000+2000);last=int(t[-1])
    end=s.index.astype("datetime64[ms, UTC]").astype("int64").to_numpy()
    sig=s.side.to_numpy();atrs=s.atr.to_numpy();mb=s.mb.to_numpy();ma=s.ma.to_numpy();valid=s.valid.to_numpy()
    events={}
    for i in np.flatnonzero(sig):
        stamp=int(end[i])
        if not 7<=stamp//3600000%24<20:continue
        for now in range(max(fst,((stamp+1999)//2000)*2000),min(last,stamp+30000)+1,2000):
            events[now]=i
    event_times=sorted(events);ep=0
    cash=peak=CAP;max_dd=0.;pos=[];trades=[];reasons=Counter();blocks=Counter();daily=defaultdict(float);count=defaultdict(int)
    day=None;daystart=CAP;daily_halt=False;halt=False
    session_days=set(int(x.timestamp())//86400 for x in bars.index if 7<=x.hour<20)
    used=set();prev_idx=-1;failures=defaultdict(set)
    def pnl(p,price):return (price-p["entry"])*p["side"]*FX*QTY-cost
    def close(p,price,when,reason):
        nonlocal cash
        value=pnl(p,price);cash+=value;daily[when//86400000]+=value
        trades.append(value);reasons[reason]+=1
    def risk_mark(eq,dayval):
        nonlocal peak,max_dd,halt,day,daystart,daily_halt
        if day!=dayval:day=dayval;daystart=eq;daily_halt=False
        peak=max(peak,eq);max_dd=max(max_dd,peak-eq)
        daily_halt=daily_halt or daystart-eq>=DAY_LOSS
        halt=halt or peak-eq>=DD or CAP-eq>=DD
    if not event_times:return dict(n=0,pnl=0,win=0,gross_win=0,gross_loss=0,dd=0,days=len(session_days),goal40=0,positive_days=0,negative_days=0,active_days=0,exits={},blocks={},signals=0,halt=False)
    now=event_times[0]
    while now<=last:
        j=int(np.searchsorted(t,now,side="right")-1)
        if j<0:now+=2000;continue
        # Broker protections executed in tick order, even while discretionary engine paused.
        if pos:
            for p in pos[:]:
                prices=bid[prev_idx+1:j+1] if p["side"]==1 else ask[prev_idx+1:j+1]
                if not len(prices):continue
                side=p["side"];hit=np.flatnonzero((side*(prices-p["sl"])<=0)|(side*(prices-p["tp"])>=0))
                if len(hit):
                    k=prev_idx+1+int(hit[0]);price=float(prices[hit[0]])
                    is_tp=side*(price-p["tp"])>=0
                    exit_price=p["tp"] if is_tp else price-side*slip
                    close(p,exit_price,int(t[k]),"tp" if is_tp else "trailing_sl" if p["trailed"] else "sl")
                    pos.remove(p)
        prev_idx=j
        b,a=float(bid[j]),float(ask[j]);fresh=now-int(t[j])<=5000 and b<a
        eq=cash+sum(pnl(p,b if p["side"]==1 else a) for p in pos)
        risk_mark(eq,now//86400000)
        acted=False
        if dynamic and fresh and pos:
            k=int(np.searchsorted(end,now,side="right")-1)
            trend=(float(mb[k]),float(ma[k]),int(end[k])//1000) if k>=0 and valid[k] and now-end[k]<=305000 and np.isfinite(mb[k]+ma[k]) else None
            for p in pos[:]:
                side=p["side"];price=b if side==1 else a;net=pnl(p,price)
                action,why=policy(side,net,(now-p["time"])/1000,trend,p["time"]/1000)
                if action=="CLOSE":
                    close(p,price-side*slip,now,why);pos.remove(p);acted=True;break
                if action=="TRAIL":
                    reserve=max(.1,a-b)
                    legal=min(b-.11,p["tp"]-.01) if side==1 else max(a+.11,p["tp"]+.01)
                    legal=round((math.floor if side==1 else math.ceil)(legal/POINT)*POINT,2)
                    possible=pnl(p,legal-side*reserve)
                    if possible>=PROTECT_EUR and side*(legal-p["sl"])>=POINT/2:
                        desired=min(max(PROTECT_EUR,net*TRAIL_FRACTION),possible)
                        new=p["entry"]+side*((desired+cost)/FX+reserve)
                        new=round((math.ceil if side==1 else math.floor)(new/POINT)*POINT,2)
                        new=min(new,legal) if side==1 else max(new,legal)
                        if side*(new-p["sl"])>=POINT/2 and pnl(p,new-side*reserve)>=PROTECT_EUR-1e-8:
                            p["sl"]=new;p["trailed"]=True;acted=True;break
        i=events.get(now)
        if i is not None and i not in used and not acted:
            side=int(sig[i]);atr=float(atrs[i]);dayval=now//86400000
            if halt or daily_halt or count[dayval]>=MAX_TRADES:blocks["risk_brake"]+=1
            elif len(pos)>=2 or any(p["side"]!=side for p in pos):blocks["position_limit"]+=1
            elif not fresh or a-b>min(.5,atr*.20):blocks["spread_or_stale"]+=1
            else:
                entry=a if side==1 else b
                distance=max(1.5*atr,a-b+.1+POINT)
                sl=round((math.floor if side==1 else math.ceil)((entry-side*distance)/POINT)*POINT,2)
                tp=round((math.ceil if side==1 else math.floor)((entry+side*distance*1.5)/POINT)*POINT,2)
                worst=entry+side*max(.1,a-b)
                risk=(-side*(sl-worst))*FX+cost
                reward=side*(tp-worst)*FX-cost
                existing=sum(max(0.,-min((p["sl"]-p["entry"])*p["side"]*FX,(p["sl"]-(b if p["side"]==1 else a))*p["side"]*FX))+cost for p in pos)
                cap=min(RISK,min(6.,DAY_LOSS-(daystart-eq),DD-(peak-eq),DD-(CAP-eq))-existing)
                margin=entry*FX/leverage
                fails=[]
                if risk>cap:fails.append("risk_over_cap")
                if reward<risk:fails.append("net_reward_below_risk")
                if margin+sum(p["margin"] for p in pos)>150:fails.append("margin_over_cap")
                if fails:
                    blocks["lot_risk_cost_or_margin"]+=1
                    for reason in fails:failures[reason].add(i)
                else:
                    actual=entry+side*slip
                    pos.append(dict(side=side,entry=actual,sl=sl,tp=tp,time=now,margin=margin,trailed=False))
                    used.add(i);count[dayval]+=1
        if pos:now+=2000
        else:
            ep=int(np.searchsorted(event_times,now,side="right"))
            if ep>=len(event_times):break
            now=event_times[ep]
        if halt and not pos:break
    for p in pos:
        # Final-window liquidation at executable side. No bridging missing months.
        price=float(bid[-1] if p["side"]==1 else ask[-1])-p["side"]*slip
        close(p,price,last,"window_end")
    risk_mark(cash,last//86400000)
    amounts=[daily[x] for x in session_days]
    return dict(n=len(trades),pnl=round(cash-CAP,4),win=sum(x>0 for x in trades),
        gross_win=round(sum(max(x,0) for x in trades),4),gross_loss=round(sum(max(-x,0) for x in trades),4),
        dd=round(max_dd,4),days=len(session_days),goal40=sum(x>=40 for x in amounts),positive_days=sum(x>0 for x in amounts),
        negative_days=sum(x<0 for x in amounts),active_days=sum(x!=0 for x in amounts),exits=dict(reasons),blocks=dict(blocks),
        signals=len(set(events.values())),signal_failures={k:len(v) for k,v in failures.items()},halt=halt)

def main():
    p=argparse.ArgumentParser();p.add_argument("paths",nargs="+");p.add_argument("--out",default="data/research15_results.json");a=p.parse_args()
    hist=pd.read_parquet("data/xau.parquet",columns=["time_utc","open","high","low","close"]).set_index("time_utc").sort_index()
    out=[]
    for f in a.paths:
        try:t,bid,ask,bars,s=load(f,hist)
        except ValueError as exc:
            if "price scale mismatch" not in str(exc):raise
            print(f"EXCLUDED {f}: {exc}",flush=True);continue
        row=dict(file=Path(f).name,ticks=len(t),begin=str(bars.index.min()),end=str(bars.index.max()),results={})
        for name,cost,slip,leverage in [("base",.20,.02,100),("stress",.50,.10,100),("margin20",.20,.02,20)]:
            for dynamic in (False,True):
                row["results"][name+("/dynamic" if dynamic else "/standard")]=simulate(t,bid,ask,bars,s,dynamic,cost,slip,leverage)
        out.append(row);print(json.dumps(row),flush=True)
        Path(a.out).write_text(json.dumps(out,indent=2))
if __name__=="__main__":main()
