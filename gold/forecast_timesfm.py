"""TimesFM 2.5 research adapter: causal 30-minute forecast test, no orders.
Install timesfm[torch]==2.0.2 with compatible PyTorch, pandas, pyarrow.
Usage: python forecast_timesfm.py tick.parquet
"""
import argparse,json,time
import numpy as np
import pandas as pd
from research04 import load

MODEL="google/timesfm-2.5-200m-pytorch"
CONTEXT=96
HORIZON=6

def load_model():
    import timesfm
    m=timesfm.TimesFM_2p5_200M_torch.from_pretrained(MODEL,torch_compile=False)
    m.compile(timesfm.ForecastConfig(max_context=128,max_horizon=32,normalize_inputs=True,
        use_continuous_quantile_head=True,force_flip_invariance=True,infer_is_positive=False,
        fix_quantile_crossing=True))
    return m

def forecast(model,series):
    p,q=model.forecast(horizon=HORIZON,inputs=[np.asarray(x,dtype=float) for x in series])
    if p.shape!=(len(series),HORIZON) or q.shape[:2]!=p.shape or not np.isfinite(p).all():
        raise ValueError("Invalid forecast shape/values")
    return p,q

def samples(bars):
    idx=bars.index
    c=bars.close.to_numpy()
    contexts=[]; current=[]; future=[]
    for i in range(CONTEXT-1,len(c)-HORIZON):
        end=idx[i]+pd.Timedelta(minutes=5)
        if end.hour not in (12,16) or end.minute!=0: continue
        if idx[i]-idx[i-CONTEXT+1]!=pd.Timedelta(minutes=5*(CONTEXT-1)): continue
        if idx[i+HORIZON]-idx[i]!=pd.Timedelta(minutes=5*HORIZON): continue
        contexts.append(c[i-CONTEXT+1:i+1].copy())
        current.append(c[i]); future.append(c[i+HORIZON])
    return contexts,np.asarray(current),np.asarray(future)

def main(path):
    _,_,_,bars=load(path)
    x,now,actual=samples(bars)
    if not x: raise SystemExit("No complete windows")
    print("SAMPLES",len(x),flush=True)
    model=load_model()
    print("MODEL_LOADED",MODEL,flush=True)
    p=[]
    started=time.perf_counter()
    for i in range(0,len(x),8):
        point,_=forecast(model,x[i:i+8]); p.extend(point[:,-1])
    p=np.asarray(p)
    move=actual-now
    predicted=p-now
    print(json.dumps({"model":MODEL,"n":len(x),"horizon_min":30,"mae_usd_per_oz":float(np.mean(np.abs(p-actual))),
      "persistence_mae":float(np.mean(np.abs(now-actual))),"direction_accuracy":float(np.mean(np.sign(predicted)==np.sign(move))),
      "always_up_accuracy":float(np.mean(move>0)),"runtime_s":time.perf_counter()-started}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("tick_parquet")
    main(p.parse_args().tick_parquet)
