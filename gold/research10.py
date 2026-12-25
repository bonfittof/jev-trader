"""Cross-market research using FXCM indicative bid/ask M1 bars.
2024 development; 2025 validation. Fixed policy family; not tick-accurate.
No broker execution or leverage. Currency-normalized account, no exact FX settlement.
"""
import glob,json,os
import numpy as np
import pandas as pd
CAP=3000.
ASSETS=("EURUSD","GBPUSD","USDJPY")
POLICIES=[(kind,h,session) for kind in ("ema","breakout","reversion","momentum") for h in (15,60,240) for session in ("all","overlap")]
def load(f):
    d=pd.read_csv(f)
    d["DateTime"]=pd.to_datetime(d.DateTime,format="%m/%d/%Y %H:%M:%S.%f",utc=True)
    d=d.set_index("DateTime").sort_index()
    if not d.index.is_unique or len(d)<3000 or not np.isfinite(d.to_numpy()).all():raise ValueError(f"bad data {f}")
    if not ((d.BidOpen>0)&(d.AskOpen>=d.BidOpen)&(d.AskClose>=d.BidClose)).all():raise ValueError(f"bad prices {f}")
    if d.BidOpen.max()/d.BidOpen.min()>1.2:raise ValueError("mixed scale")
    return d

def signals(d):
    mid=pd.DataFrame({p.lower():(d["Bid"+p]+d["Ask"+p])/2 for p in ("Open","High","Low","Close")})
    b=mid.resample("5min").agg(dict(open="first",high="max",low="min",close="last")).dropna()
    c=b.close;pc=c.shift()
    atr=pd.concat([b.high-b.low,(b.high-pc).abs(),(b.low-pc).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    diff=c.ewm(span=9,adjust=False).mean()-c.ewm(span=21,adjust=False).mean()
    ema=np.where((diff>0)&(diff.shift()<=0),1,np.where((diff<0)&(diff.shift()>=0),-1,0))
    hi=b.high.shift().rolling(12).max();lo=b.low.shift().rolling(12).min()
    breako=np.where((c>hi)&(pc<=hi.shift()),1,np.where((c<lo)&(pc>=lo.shift()),-1,0))
    z=(c-c.rolling(24).mean())/c.rolling(24).std()
    rev=np.where((z.shift()<=-2)&(z>-2),1,np.where((z.shift()>=2)&(z<2),-1,0))
    r=(c-c.shift(12))/atr
    mom=np.where((r>=2)&(r.shift()<2),1,np.where((r<=-2)&(r.shift()>-2),-1,0))
    valid=(b.index.to_series()-b.index.to_series().shift(60)==pd.Timedelta(minutes=300))&(atr>0)
    return pd.DataFrame(dict(atr=atr,ema=np.where(valid,ema,0),breakout=np.where(valid,breako,0),reversion=np.where(valid,rev,0),momentum=np.where(valid,mom,0)),index=b.index)
def replay(d,s,kind,h,session,bps):
    t=d.index.as_unit("ms").asi8
    bo,ao,bl,ah,bh,al=[d[k].to_numpy() for k in ("BidOpen","AskOpen","BidLow","AskHigh","BidHigh","AskLow")]
    eq=peak=CAP;dd=0.;last=-1;pnls=[];day_pnl={};day_start={};halt=False
    for stamp,row in s.loc[s[kind]!=0].iterrows():
        if halt:break
        # Signal closes after 5 minutes. An additional minute is charged for latency.
        base=int(stamp.timestamp()*1000)+360000
        hour=base//3600000%24
        if session=="all":
            if not 7<=hour<20:continue
        elif not 13<=hour<16:continue
        if base<=last:continue
        j=int(np.searchsorted(t,base))
        if j>=len(t) or t[j]-base>60000:continue
        day=int(t[j]//86400000);day_start.setdefault(day,eq);day_pnl.setdefault(day,0.)
        if day_pnl[day]<=-.01*day_start[day] or day_pnl[day]>=40:continue
        # No overnight exposure; require exit by 21 UTC.
        deadline=min(int(t[j])+h*60000,day*86400000+21*3600000)
        kmax=int(np.searchsorted(t,deadline))
        if kmax>=len(t) or t[kmax]-deadline>120000:continue
        side=int(row[kind]);entry=ao[j] if side==1 else bo[j]
        stopdist=1.5*row.atr
        cost=entry*bps/10000
        # qty in quote-normalized units, gross notional <= equity
        qty=min(eq/entry,eq*.0025/(stopdist+cost))
        stop=entry-side*stopdist
        opens=(bo if side==1 else ao)[j:kmax+1]
        adv=(bl if side==1 else ah)[j:kmax+1]
        fav=(bh if side==1 else al)[j:kmax+1]
        # At time-exit bar only the opening price is known/used.
        adv=adv.copy();fav=fav.copy();adv[-1]=opens[-1];fav[-1]=opens[-1]
        # No optimistic interpolation: if stop touched, stop or worse observed opening.
        stop_hit=np.flatnonzero(side*(adv-stop)<=0)
        k=j+int(stop_hit[0]) if len(stop_hit) else kmax
        close=(bo if side==1 else ao)[k]
        if len(stop_hit):close=stop if side*(close-stop)>0 else close
        pnl=qty*(side*(close-entry)-cost)
        # Conservative within-bar peak-to-adverse drawdown; stop limits intra-bar mark.
        fav=fav[:k-j+1];adv=adv[:k-j+1]
        fav[-1]=close;adv[-1]=close
        marks=eq+qty*(side*(adv-entry)-cost)
        peaks=np.maximum.accumulate(np.r_[peak,eq+qty*(side*(fav-entry)-cost)])[1:]
        dd=max(dd,float(np.max((peaks-marks)/peaks)));peak=max(peak,float(max(peaks)))
        eq+=pnl;pnls.append(pnl);day_pnl[day]+=pnl;last=int(t[k])
        if dd>=.05:halt=True
    return dict(n=len(pnls),pnl=eq-CAP,wins=sum(x>0 for x in pnls),gw=sum(max(x,0) for x in pnls),gl=sum(max(-x,0) for x in pnls),dd=dd,goal40=sum(x>=40 for x in day_pnl.values()),best=max(day_pnl.values(),default=0))
def main():
    out=[]
    for f in sorted(glob.glob("data/fx/*_20??_??.csv.gz")):
        name=os.path.basename(f);asset,year,week=name[:-7].split("_")
        if asset not in ASSETS or int(year) not in (2024,2025) or int(week) not in (3,7,11,15,19,23,27,31,35,39,43,47):continue
        try:d=load(f)
        except Exception as e:print("SKIP",f,e,flush=True);continue
        s=signals(d)
        # Only completed data by decision, verify a prefix.
        cut=s.index[300]+pd.Timedelta(minutes=5)
        pd.testing.assert_frame_equal(s.iloc[:301],signals(d.loc[d.index<cut]),check_freq=False)
        row=dict(asset=asset,year=int(year),week=int(week),rows=len(d),start=str(d.index.min()),end=str(d.index.max()),spread_bps=float(np.median((d.AskOpen-d.BidOpen)/d.BidOpen*10000)),results={})
        for kind,h,session in POLICIES:
            for c,bps in (("base",.7),("stress",1.5)):
                k=f"{kind}/{h}/{session}/{c}";row["results"][k]=replay(d,s,kind,h,session,bps)
        out.append(row);print(name,len(d),flush=True)
    with open("data/research10_results.json","w") as f:json.dump(out,f,default=lambda v:v.item())
if __name__=="__main__":main()
