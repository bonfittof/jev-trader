"""Research 06 - fixed ML/technical ensemble; offline quote replay only.
Usage: python research06.py training_ohlc.parquet tick_month.parquet
No live connection, no Jev, TimesFM excluded following report 05.
"""
import argparse,json,tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from research03 import prepare,labels,FEATURES,H,STEP
from research04 import load,signal_frame,replay

def train_models(path):
    d=prepare(path); y,good=labels(d)
    cut=pd.Timestamp("2024-01-01",tz="UTC")
    mask=good&(d.index>=pd.Timestamp("2019-01-01",tz="UTC"))&(d.index<cut-(H+1)*STEP)
    x=d[FEATURES].to_numpy()
    models=[]
    for side in (1,-1):
        m=HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=15,min_samples_leaf=200,l2_regularization=1.0,learning_rate=.05,random_state=42,early_stopping=False)
        m.fit(x[mask],y[side][mask]); models.append(m)
    return models,int(mask.sum())

def quote_features(t,bars):
    # Same M5 midpoint bars used by the strategy; count actual ticks per bar.
    idx=pd.to_datetime(t,unit="ms",utc=True)
    count=pd.Series(np.ones(len(t),dtype=np.int32),index=idx).resample("5min").sum()
    data=bars.copy()
    data["tick_volume"]=count.reindex(data.index)
    data.index.name="time_utc"
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/"test.parquet"
        data.reset_index().to_parquet(p)
        return prepare(p)

def gate(side,long,short,threshold):
    if side==0:return 0,"no_technical_signal"
    if not np.isfinite([long,short]).all():return 0,"missing_features"
    expected,other=(long,short) if side==1 else (short,long)
    if expected<=other:return 0,"model_disagrees"
    if expected<threshold:return 0,"forecast_below_threshold"
    return side,"research_candidate"

def main(train,tick):
    models,n=train_models(train)
    print("TRAIN",n,flush=True)
    t,bid,ask,bars=load(tick)
    d=quote_features(t,bars)
    if bars.index.min()<pd.Timestamp("2024-01-01",tz="UTC"):
        raise ValueError("No testing in training period")
    x=d[FEATURES].to_numpy()
    p=np.stack([m.predict(x)*d.atr.to_numpy() for m in models],axis=1)
    p[~d.ready.to_numpy()]=np.nan
    s=signal_frame(bars)
    assert d.index.equals(s.index)
    print("DATA",len(t),len(bars),bars.index.min(),bars.index.max(),flush=True)
    for name in ("ema","breakout"):
        for threshold in (None,0.,1.):
            label=name if threshold is None else name+"_ml_"+str(threshold)
            z=s.copy()
            if threshold is not None:
                results=[gate(int(side),*f,threshold) for side,f in zip(s[name],p)]
                z[label]=[x[0] for x in results]
                print("GATE",label,pd.Series([x[1] for x in results]).value_counts().to_dict(),flush=True)
            else:z[label]=s[name]
            for extra,latency in ((.17,250),(.5,1000)):
                print(label,extra,latency,json.dumps(replay(t,bid,ask,bars,z,label,extra,latency)),flush=True)

if __name__=="__main__":
    assert gate(1,2.,1.,1.)==(1,"research_candidate")
    assert gate(-1,2.,1.,1.)[0]==0
    assert gate(1,np.nan,1.,1.)[0]==0
    assert gate(1,.2,-.1,1.)[0]==0
    p=argparse.ArgumentParser()
    p.add_argument("train");p.add_argument("tick")
    a=p.parse_args();main(a.train,a.tick)
