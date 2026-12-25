"""Research 12: spot crypto long/cash trend portfolio, no leverage.
Binance hourly traded-price candles, not broker bid/ask. Offline simulation only.
Frozen rules: 2022-23 development; 2024-25 chronological holdout.
"""
import glob,json,os,zipfile
import numpy as np
import pandas as pd
CAP=3000.
ASSETS=("BTCUSDT","ETHUSDT")
METHODS=("sma50","ema20_80","mom30","channel20_10")
def load_asset(a,end="2026-01-01"):
    rows=[]
    for f in sorted(glob.glob(f"data/crypto/{a}-1h-*.zip")):
        y=int(os.path.basename(f).split("-")[2])
        if y<2022 or y>int(end[:4]):continue
        with zipfile.ZipFile(f) as z:
            csv=[x for x in z.namelist() if x.endswith(".csv")][0]
            d=pd.read_csv(z.open(csv),header=None,usecols=[0,1,2,3,4],names=["ts","open","high","low","close"])
        factor="us" if d.ts.iloc[0]>10**14 else "ms"
        d["ts"]=pd.to_datetime(d.ts,unit=factor,utc=True)
        rows.append(d)
    d=pd.concat(rows).set_index("ts").sort_index(); d=d.loc[d.index<pd.Timestamp(end,tz="UTC")]
    expected=pd.date_range("2022-01-01",end,freq="1h",inclusive="left",tz="UTC")
    missing=expected.difference(d.index)
    if not d.index.is_unique or len(missing)>24 or len(d.index.difference(expected)):raise ValueError(f"{a} invalid time coverage")
    if len(missing):print(a,"missing hours; not filled",list(map(str,missing)),flush=True)
    if not ((d.low>0)&(d.high>=d.open)&(d.high>=d.close)&(d.low<=d.open)&(d.low<=d.close)).all():raise ValueError("invalid OHLC")
    return d

def targets(data):
    # Hourly bars labeled at open; daily close known after final hourly close.
    daily={a:data[a].close.resample("1D").last() for a in ASSETS}
    c=pd.DataFrame(daily)
    vol=np.log(c/c.shift(1)).rolling(30).std()*np.sqrt(365)
    flags={}
    flags["sma50"]=c>c.rolling(50).mean()
    flags["ema20_80"]=c.ewm(span=20,adjust=False,min_periods=80).mean()>c.ewm(span=80,adjust=False,min_periods=80).mean()
    flags["mom30"]=c/c.shift(30)>1
    prev_hi=c.shift().rolling(20).max();prev_lo=c.shift().rolling(10).min()
    channel=pd.DataFrame(False,index=c.index,columns=c.columns)
    st=np.array([False,False])
    for i in range(len(c)):
        st=np.where(c.iloc[i].to_numpy()>prev_hi.iloc[i].to_numpy(),True,np.where(c.iloc[i].to_numpy()<prev_lo.iloc[i].to_numpy(),False,st))
        channel.iloc[i]=st
    flags["channel20_10"]=channel
    out={}
    for method in METHODS+("risk_benchmark",):
        valid=(flags[method] if method in flags else pd.DataFrame(True,index=c.index,columns=c.columns)) & vol.notna()
        for v in (.05,.10):
            # Conservative risk budget: 1/2 per asset, no redistribution; no leverage.
            w=(v/2/vol.clip(lower=.15)).where(valid,0).clip(upper=.25).fillna(0)
            out[f"{method}/{v:.2f}"]=w.shift(1).fillna(0)
    out["buyhold"]=pd.DataFrame(.5,index=c.index,columns=c.columns)
    return out

def run(data,w,start,end,fee,halt_on=True,buyhold=False):
    p=pd.DataFrame({a:data[a].open for a in ASSETS}).loc[start:end]
    w=w.reindex(p.index.normalize()).to_numpy(); prices=p.to_numpy()
    cash=CAP;qty=np.zeros(2);peak=CAP;dd=0.;held=0;turn=0.;fees=0.;events=0;halt=False
    eqs=[];daily=[];last_day=None;day0=CAP
    for i,stamp in enumerate(p.index):
        px=prices[i];eq=cash+qty@px
        if last_day is not None and stamp.date()!=last_day:
            daily.append(eq-day0);day0=eq
        last_day=stamp.date()
        peak=max(peak,eq);dd=max(dd,(peak-eq)/peak)
        if halt_on and dd>=.05:halt=True
        # The prior completed day is known at 00:00; execute at 01:00 UTC.
        rebalance=(stamp.hour==1 or (i==0 and buyhold))
        close=i==len(p)-1 or halt
        if close or (rebalance and not buyhold) or (buyhold and i==0):
            desired=np.zeros(2) if close else w[i]
            current=qty*px/eq
            # 2 percentage point no-trade band except complete cash exits / buyhold.
            delta=desired-current
            desired=np.where((abs(delta)<.02)&(desired!=0)&(not close),current,desired)
            # Deduct explicit fee from resulting holdings, avoid negative cash.
            target=qty*px if np.allclose(desired,current,rtol=0,atol=1e-10) else desired*eq/(1+fee)
            notion=np.abs(target-qty*px).sum()
            if notion>1e-8:
                cost=notion*fee;cash=eq-target.sum()-cost;qty=target/px;fees+=cost;turn+=notion;events+=1
                if cash < -1e-6:raise AssertionError(cash)
        eq=cash+qty@px
        peak=max(peak,eq);dd=max(dd,(peak-eq)/peak)
        held+=int((qty>0).any());eqs.append(eq)
    daily.append(eqs[-1]-day0)
    a=np.asarray(daily);days=len(a)
    return dict(pnl=eqs[-1]-CAP,equity=eqs[-1],ret=(eqs[-1]/CAP-1)*100,dd=dd*100,
      days=days,goal40=int((a>=40).sum()),goal45=int((a>=45).sum()),best=float(a.max()),worst=float(a.min()),
      mean=float(a.mean()),positive=int((a>0).sum()),events=events,fees=fees,turnover=turn,halt=halt,exposure_hours=held)

def main():
    data={a:load_asset(a) for a in ASSETS};common=data[ASSETS[0]].index.intersection(data[ASSETS[1]].index)
    data={a:d.loc[common] for a,d in data.items()};print("common hours",len(common),flush=True)
    t=targets(data)
    # Check signal/weight causality through a past cutoff.
    cut="2023-08-15 23:00:00"
    tt=targets({a:d.loc[:cut] for a,d in data.items()})
    for k in t:pd.testing.assert_frame_equal(t[k].loc[tt[k].index],tt[k],check_freq=False)
    periods={"dev":("2022-01-01","2023-12-31 23:00"),"holdout":("2024-01-01","2025-12-31 23:00")}
    periods.update({str(y):(f"{y}-01-01",f"{y}-12-31 23:00") for y in range(2022,2026)})
    out={}
    for name,(start,end) in periods.items():
        out[name]={}
        for k,w in t.items():
            for fee,label in ((.0015,"base"),(.003,"stress")):
                out[name][k+"/"+label]=run(data,w,start,end,fee,halt_on=k!="buyhold",buyhold=k=="buyhold")
        print(name,flush=True)
    with open("data/research12_results.json","w") as f:json.dump(out,f,indent=2,default=lambda v:v.item())
if __name__=="__main__":main()
