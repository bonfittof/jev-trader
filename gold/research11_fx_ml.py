"""Exploratory pooled FX cost-aware ML, frozen settings, 2024 train / 2025 evaluation.
2025 samples have been used for earlier rule research: not pristine holdout.
"""
import glob,json,os
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from research10 import load,signals,replay,ASSETS
W=(3,7,11,15,19,23,27,31,35,39,43,47)
def features(d,asset):
    m=(d.BidClose+d.AskClose)/2
    c=m.resample("5min").last().dropna()
    s=signals(d)
    f=pd.DataFrame(index=c.index)
    for n in (1,3,6,12,24,48):f["r"+str(n)]=np.log(c/c.shift(n))*1e4
    f["atr"]=s.atr/c*1e4
    f["z"]=(c-c.rolling(24).mean())/c.rolling(24).std()
    f["trend"]=(c.ewm(span=9,adjust=False).mean()-c.ewm(span=21,adjust=False).mean())/c*1e4
    f["spread"]=((d.AskClose-d.BidClose)/m*1e4).resample("5min").last().reindex(c.index)
    f["hour_sin"]=np.sin(2*np.pi*c.index.hour/24);f["hour_cos"]=np.cos(2*np.pi*c.index.hour/24)
    for a in ASSETS:f[a]=float(asset==a)
    ready=(c.index.to_series()-c.index.to_series().shift(60)==pd.Timedelta(minutes=300))&np.isfinite(f).all(axis=1)
    return f,s,ready

def labels(d,s,ready):
    t=d.index.as_unit("ms").asi8
    bo,ao,bl,ah=[d[k].to_numpy() for k in ("BidOpen","AskOpen","BidLow","AskHigh")]
    a=np.full((len(s),2),np.nan)
    for i,stamp in enumerate(s.index):
        if not ready.iloc[i]:continue
        base=int(stamp.timestamp()*1000)+360000
        if not 7<=base//3600000%24<20:continue
        j=np.searchsorted(t,base)
        if j>=len(t) or t[j]-base>60000:continue
        deadline=min(int(t[j])+3600000,int(t[j])//86400000*86400000+21*3600000)
        k=np.searchsorted(t,deadline)
        if k>=len(t) or t[k]-deadline>120000:continue
        for ix,side in enumerate((1,-1)):
            entry=ao[j] if side==1 else bo[j];stop=entry-side*1.5*s.atr.iloc[i]
            adv=(bl if side==1 else ah)[j:k+1].copy();opens=(bo if side==1 else ao)[j:k+1];adv[-1]=opens[-1]
            hit=np.flatnonzero(side*(adv-stop)<=0)
            if len(hit):
                price=opens[hit[0]]
                close=stop if side*(price-stop)>0 else price
            else:close=opens[-1]
            a[i,ix]=side*(close-entry)/entry*10000-.7
    return a
def main():
    files=[]
    for p in sorted(glob.glob("data/fx/*_20??_??.csv.gz")):
        asset,y,w=os.path.basename(p)[:-7].split("_");y,w=int(y),int(w)
        if asset not in ASSETS or y not in (2024,2025) or w not in W:continue
        try:d=load(p)
        except ValueError:continue
        f,s,ready=features(d,asset);files.append((asset,y,w,d,f,s,ready))
    X=[];Y=[]
    for asset,y,w,d,f,s,ready in files:
        if y!=2024:continue
        label=labels(d,s,ready);ok=np.isfinite(label).all(axis=1)
        X.append(f.to_numpy()[ok]);Y.append(label[ok])
    x=np.concatenate(X);yy=np.concatenate(Y)
    models=[HistGradientBoostingRegressor(max_iter=80,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=2,learning_rate=.05,random_state=42,early_stopping=False).fit(x,yy[:,i]) for i in range(2)]
    print("TRAIN",len(x),flush=True);out=[]
    for asset,y,w,d,f,s,ready in files:
        if y!=2025:continue
        pred=np.column_stack([m.predict(f.to_numpy()) for m in models])
        side=np.where(pred[:,0]>pred[:,1],1,-1)
        s["ml"]=np.where(ready&(pred.max(axis=1)>=1.5),side,0)
        row=dict(asset=asset,year=y,week=w,results={})
        for c,bps in (("base",.7),("stress",1.5)):row["results"][c]=replay(d,s,"ml",60,"all",bps)
        out.append(row)
    with open("data/research11_results.json","w") as f:json.dump(out,f,default=lambda v:v.item())
    for asset in ASSETS:
      for c in ("base","stress"):
        q=[r["results"][c] for r in out if r["asset"]==asset];s=lambda k:sum(r[k] for r in q)
        print(asset,c,"n",s("n"),"pnl",round(s("pnl"),2),"pf",round(s("gw")/s("gl"),2) if s("gl") else None,"positive",sum(r["pnl"]>0 for r in q),"goal40",s("goal40"),flush=True)
if __name__=="__main__":main()
