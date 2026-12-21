"""Research 03 - fixed ML experiment, offline only.
python research03.py XAUUSD_M5.parquet
Requires pandas, numpy, pyarrow, scikit-learn.
"""
import argparse,json
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

H=6
STEP=pd.Timedelta(minutes=5)
CAPITAL=10000.
RISK=.0025
GATE=1.0  # forecast gross USD/oz must exceed this fixed threshold
FEATURES=["r1","r3","r6","r12","r48","atr_rel","body","range","ema_gap","ema_long","z20","hour_sin","hour_cos","volume_rel"]

def prepare(path):
    d=pd.read_parquet(path)
    d=d.set_index("time_utc").sort_index()
    if not d.index.is_unique or d.index.tz is None or d[["open","high","low","close"]].isna().any().any():
        raise ValueError("invalid timestamps or OHLC")
    o,h,l,c=[d[k] for k in ("open","high","low","close")]
    if not ((l>0)&(l<=o)&(l<=c)&(h>=o)&(h>=c)).all():
        raise ValueError("invalid OHLC")
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    d["atr"]=atr
    for n in (1,3,6,12,48):
        d[f"r{n}"]=(c-c.shift(n))/atr
    d["atr_rel"]=atr/c
    d["body"]=(c-o)/atr
    d["range"]=(h-l)/atr
    d["ema_gap"]=(c.ewm(span=12,adjust=False).mean()-c.ewm(span=48,adjust=False).mean())/atr
    d["ema_long"]=(c.ewm(span=48,adjust=False).mean()-c.ewm(span=144,adjust=False).mean())/atr
    d["z20"]=(c-c.rolling(20).mean())/c.rolling(20).std()
    hour=d.index.hour+d.index.minute/60
    d["hour_sin"]=np.sin(2*np.pi*hour/24)
    d["hour_cos"]=np.cos(2*np.pi*hour/24)
    v=d.tick_volume.astype(float)
    d["volume_rel"]=np.log1p(v)-np.log1p(v.rolling(48).mean())
    # Require trailing 48 intervals consecutive. No future-derived fields in X.
    t=d.index.to_series()
    d["ready"]=(t-t.shift(48)==48*STEP)&np.isfinite(d[FEATURES]).all(axis=1)&(atr>0)
    return d

def labels(d):
    # Entry next open, stop 1.5 ATR, scheduled exit open after 6 bars.
    # Training labels require complete regular horizon; inference does not.
    a=d.atr.to_numpy()
    target={}
    for side in (1,-1):
        entry=d.open.shift(-1).to_numpy()
        exit=d.open.shift(-(H+1)).to_numpy().copy()
        stop=entry-side*1.5*a
        active=np.ones(len(d),dtype=bool)
        for k in range(1,H+1):
            oo=d.open.shift(-k).to_numpy()
            extreme=(d.low if side==1 else d.high).shift(-k).to_numpy()
            gap=active&(side*(oo-stop)<=0)
            touch=active&~gap&(side*(extreme-stop)<=0)
            exit[gap]=oo[gap]
            exit[touch]=stop[touch]
            active&=~(gap|touch)
        target[side]=side*(exit-entry)/a
    t=d.index.to_series()
    good=(t.shift(-(H+1))-t==(H+1)*STEP)&d.ready
    return target,good.to_numpy()

def simulate(d,pred,cost):
    o,h,l,c,a=[d[k].to_numpy() for k in ("open","high","low","close","atr")]
    t=d.index
    eq=peak=CAPITAL
    dd=0.
    trades=[]
    i=1
    day=None
    day_start=eq
    while i<len(d):
        if t[i].date()!=day: day,day_start=t[i].date(),eq
        # only known at entry: contiguous preceding interval and UTC session
        if eq<=day_start*.99 or eq<=0 or t[i]-t[i-1]!=STEP or not 7<=t[i].hour<20:
            i+=1; continue
        p=pred[i-1]
        if not np.isfinite(p).all() or p.max()<GATE:
            i+=1; continue
        side=1 if p[0]>=p[1] else -1
        distance=1.5*a[i-1]
        entry=o[i]
        qty=min(eq*RISK/(distance+cost),eq/entry)
        stop=entry-side*distance
        j=i
        while j<len(d):
            if side*(o[j]-stop)<=0:
                price=o[j]; break
            if t[j]-t[i]>=H*STEP:
                price=o[j]; break
            if side*((l[j] if side==1 else h[j])-stop)<=0:
                price=stop; break
            mark=eq+qty*(side*(c[j]-entry)-cost)
            peak=max(peak,mark); dd=max(dd,(peak-mark)/peak)
            if j==len(d)-1:
                price=c[j]; break
            j+=1
        pnl=qty*(side*(price-entry)-cost)
        eq+=pnl; peak=max(peak,eq); dd=max(dd,(peak-eq)/peak)
        trades.append(pnl)
        # Disallow same-bar reentry: conservative
        if t[j].date()!=day: day,day_start=t[j].date(),eq-pnl
        i=j+1
    w=sum(x for x in trades if x>0)
    loss=-sum(x for x in trades if x<0)
    assert np.isclose(eq,CAPITAL+sum(trades))
    return dict(n=len(trades),ret=100*(eq/CAPITAL-1),dd=100*dd,pf=w/loss if loss else None,
                win=100*sum(x>0 for x in trades)/len(trades) if trades else None)

def main(path):
    d=prepare(path); y,good=labels(d)
    cut=pd.Timestamp("2024-01-01",tz="UTC")
    train=good&(d.index>=pd.Timestamp("2019-01-01",tz="UTC"))&(d.index<cut-(H+1)*STEP)
    x=d[FEATURES].to_numpy()
    # Features depend only on current and prior bars; exact prefix check.
    assert np.allclose(x[:10000],prepare_prefix(d,10000),equal_nan=True)
    models=[]
    for side in (1,-1):
        model=HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=15,min_samples_leaf=200,l2_regularization=1.0,learning_rate=.05,random_state=42,early_stopping=False)
        model.fit(x[train],y[side][train]); models.append(model)
    print("TRAIN",int(train.sum()),flush=True)
    for name,start,end in [("2024","2024-01-01","2025-01-01"),("2025","2025-01-01","2026-01-01"),("2026_OctNov","2026-10-01","2026-11-18")]:
        mask=(d.index>=pd.Timestamp(start,tz="UTC"))&(d.index<pd.Timestamp(end,tz="UTC"))
        sub=d.loc[mask]
        pred=np.stack([m.predict(x[mask])*sub.atr.to_numpy() for m in models],axis=1)
        pred[~sub.ready.to_numpy()]=np.nan
        # Simple non-trained comparator: 12-bar trend implies gross move of 1 ATR.
        mom=sub.r12.to_numpy()
        a=sub.atr.to_numpy()
        base=np.stack([np.where(mom>0,a,-a),np.where(mom<0,a,-a)],axis=1)
        base[~sub.ready.to_numpy()]=np.nan
        print("WINDOW",name,len(sub),"eligible predictions",int(np.sum(np.isfinite(pred).all(axis=1)&(np.nan_to_num(pred,nan=-1e9).max(axis=1)>=GATE))),flush=True)
        for method,p in (("ML",pred),("momentum",base)):
            for cost in (.5,1.,2.):
                print(name,method,cost,json.dumps(simulate(sub,p,cost)),flush=True)

def prepare_prefix(d,n):
    # Recompute feature columns from raw truncated prefix via same equations.
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/"prefix.parquet"
        d.iloc[:n][["open","high","low","close","tick_volume"]].reset_index().to_parquet(p)
        return prepare(p)[FEATURES].to_numpy()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("parquet")
    main(p.parse_args().parquet)
