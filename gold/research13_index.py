"""Diversified daily index-price proxies + gold. Screening only, not executable broker data.
FRED price indices omit dividends, actual index/CFD fills and expenses not modeled.
"""
import json,numpy as np,pandas as pd
CAP=3000.
def load(path="data/index_fred.csv",end="2025-12-31"):
    f=pd.read_csv(path,parse_dates=["observation_date"]).set_index("observation_date").dropna()
    g=pd.read_parquet("data/xau.parquet",columns=["time_utc","close"]).set_index("time_utc").close
    g.index=g.index.tz_localize(None);g=g.resample("1D").last().dropna().rename("XAUUSD")
    p=f.join(g,how="inner").loc["2018-09-14":end]
    if not p.index.is_unique or (p<=0).any().any():raise ValueError("invalid input")
    return p
def weights(p):
    vol=np.log(p/p.shift(1)).rolling(30).std()*np.sqrt(252)
    out={}
    flags={"sma50":p>p.rolling(50).mean(),"ema20_80":p.ewm(span=20,adjust=False,min_periods=80).mean()>p.ewm(span=80,adjust=False,min_periods=80).mean(),"mom60":p/p.shift(60)>1,"risk_benchmark":p>0}
    for k,f in flags.items():
        for v in (.05,.10):
            # Limit correlated equity-index group to half risk budget; gold other half.
            w=(v/vol.clip(lower=.06))*np.array([.25,.25,.5]);w=w.where(f&vol.notna(),0).clip(upper=.4).fillna(0)
            w=w.div(w.sum(axis=1).clip(lower=1),axis=0)
            out[f"{k}/{v:.2f}"]=w.shift(1).fillna(0)
    out["buyhold"]=pd.DataFrame(1/3,index=p.index,columns=p.columns)
    return out
def run(p,w,start,end,fee,hold=False):
    p=p.loc[start:end];w=w.loc[p.index];cash=CAP;q=np.zeros(3);peak=CAP;dd=0;halt=False;eqs=[];fees=0.;events=0
    for i,(_,r) in enumerate(p.iterrows()):
        px=r.to_numpy();eq=cash+q@px;peak=max(peak,eq);dd=max(dd,(peak-eq)/peak)
        if not hold and dd>=.05:halt=True
        final=i==len(p)-1
        if not hold or i==0 or final:
            desired=np.zeros(3) if halt or final else w.iloc[i].to_numpy()
            current=q*px/eq
            desired=np.where((abs(desired-current)<.02)&(desired!=0),current,desired)
            # If no actual weight change, don't churn due to fee scaling.
            target=q*px if np.allclose(current,desired,atol=1e-10,rtol=0) else desired*eq/(1+fee)
            notion=np.abs(target-q*px).sum();cost=notion*fee;fees+=cost;events+=int(notion>1e-8)
            cash=eq-target.sum()-cost;q=target/px
        eq=cash+q@px;peak=max(peak,eq);dd=max(dd,(peak-eq)/peak);eqs.append(eq)
    a=np.diff(np.r_[CAP,eqs])
    return dict(pnl=eqs[-1]-CAP,ret=(eqs[-1]/CAP-1)*100,dd=dd*100,days=len(a),goal40=int((a>=40).sum()),best=float(a.max()),worst=float(a.min()),mean=float(a.mean()),fees=fees,events=events,halt=halt)
def main():
    p=load();w=weights(p);out={}
    periods={"dev":("2019","2023"),"holdout":("2024","2025"),"2024":("2024","2024"),"2025":("2025","2025")}
    for label,(s,e) in periods.items():
        out[label]={}
        for k,v in w.items():
            for fee,c in ((.001,"base"),(.002,"stress")):out[label][k+"/"+c]=run(p,v,s,e,fee,k=="buyhold")
    print("observations",len(p),p.index[0],p.index[-1],flush=True)
    with open("data/research13_results.json","w") as f:json.dump(out,f,indent=2,default=lambda v:v.item())
if __name__=="__main__":main()
