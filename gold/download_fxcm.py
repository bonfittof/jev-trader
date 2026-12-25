"""Public FXCM indicative bid/ask M1 candles. Research only; not IC Markets quotes."""
import concurrent.futures as cf, pathlib, subprocess, gzip
WEEKS=(3,7,11,15,19,23,27,31,35,39,43,47)
def get(args):
    asset,y,w=args;p=pathlib.Path(f"data/fx/{asset}_{y}_{w:02}.csv.gz")
    try:
        if p.exists():return (str(p),"cached")
        u=f"https://candledata.fxcorporate.com/m1/{asset}/{y}/{w}.csv.gz"
        r=subprocess.check_output(["curl","-fLsS","--max-time","15",u],stderr=subprocess.STDOUT)
        assert gzip.decompress(r).startswith(b"DateTime,BidOpen")
        p.write_bytes(r);return (str(p),len(r))
    except Exception as e:return (str(p),str(e)[:150])
if __name__=="__main__":
    with cf.ThreadPoolExecutor(max_workers=12) as ex:
        for r in ex.map(get,[(a,y,w) for y in (2024,2025) for a in ('EURUSD','GBPUSD','USDJPY') for w in WEEKS]):print(*r,flush=True)
