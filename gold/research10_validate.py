"""Frozen GBPUSD diagnostic candidate on additional non-overlapping weeks."""
import glob,json,os
import numpy as np
from research10 import load,signals,replay
W=(1,5,9,13,17,21,25,29,33,37,41,45,49)
def main():
    out=[]
    for f in sorted(glob.glob("data/fx/GBPUSD_*.csv.gz")):
        _,y,w=os.path.basename(f)[:-7].split("_");y,w=int(y),int(w)
        if y not in (2023,2025) or w not in W:continue
        try:d=load(f)
        except Exception as e:print("SKIP",f,e);continue
        s=signals(d)
        row=dict(year=y,week=w,rows=len(d),file=f,results={})
        for c,bps in (("base",.7),("stress",1.5)):
            row["results"][c]=replay(d,s,"reversion",240,"overlap",bps)
        out.append(row)
    with open("data/research10_extra.json","w") as f:json.dump(out,f,default=lambda v:v.item())
    for y in (2023,2025):
        a=[x for x in out if x["year"]==y]
        for c in ("base","stress"):
            q=[x["results"][c] for x in a];p=np.array([x["pnl"] for x in q]);s=lambda k:sum(x[k] for x in q)
            boot=np.random.default_rng(42).choice(p,(20000,len(p)),replace=True).mean(axis=1)
            print(y,c,len(q),"trades",s("n"),"pnl",round(p.sum(),2),"pf",round(s("gw")/s("gl"),2),"positive",sum(p>0),"CI(mean/wk)",np.quantile(boot,[.025,.975]).round(2),"target40",s("goal40"))
if __name__=="__main__":main()
