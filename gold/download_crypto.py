"""Public Binance spot klines, offline research only. No account/authentication."""
import concurrent.futures as cf, pathlib,subprocess,zipfile,io
def get(x):
 a,y,m=x; n=f"{a}-1h-{y}-{m:02}.zip"; p=pathlib.Path("data/crypto")/n
 if p.exists():return n,"cached"
 try:
  r=subprocess.check_output(["curl","-fLsS","--max-time","20",f"https://data.binance.vision/data/spot/monthly/klines/{a}/1h/{n}"],stderr=subprocess.STDOUT)
  with zipfile.ZipFile(io.BytesIO(r)) as z:
   assert z.testzip() is None
  p.write_bytes(r);return n,len(r)
 except Exception as e:return n,str(e)[:120]
if __name__=="__main__":
 pathlib.Path("data/crypto").mkdir(parents=True,exist_ok=True)
 with cf.ThreadPoolExecutor(max_workers=16) as ex:
  for r in ex.map(get,[(a,y,m) for y in (2022,2023,2024,2025) for a in ('BTCUSDT','ETHUSDT') for m in range(1,13)]):print(*r,flush=True)
