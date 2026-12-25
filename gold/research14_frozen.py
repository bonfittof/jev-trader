"""Fresh 2026 diagnostic of development-selected policies (not optimized on 2026)."""
import json
from research12_crypto import ASSETS,load_asset,targets,run
import research13_index as ix
def main():
 data={a:load_asset(a,"2026-12-01") for a in ASSETS};common=data[ASSETS[0]].index.intersection(data[ASSETS[1]].index)
 data={a:d.loc[common] for a,d in data.items()};w=targets(data)["sma50/0.05"]
 out={"crypto":{}}
 for fee,k in ((.0015,"base"),(.003,"stress")):out["crypto"][k]=run(data,w,"2026-01-01","2026-11-30 23:00",fee)
 try:
  p=ix.load("data/index_fred_2026.csv","2026-11-16")
  if str(p.index.max().date())<"2026-11-01":raise ValueError("2026 index coverage missing")
  w=ix.weights(p)["mom60/0.05"];out["indices_gold"]={}
  for cost,k in ((.001,"base"),(.002,"stress")):out["indices_gold"][k]=ix.run(p,w,"2026","2026",cost)
 except (FileNotFoundError,ValueError) as e:print("index 2026 unavailable",e,flush=True)
 with open("data/research14_results.json","w") as f:json.dump(out,f,indent=2,default=lambda v:v.item())
 print(json.dumps(out,default=lambda v:v.item()),flush=True)
if __name__=="__main__":main()
