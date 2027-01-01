"""Offline XAU/USD long-only first-passage study. Run from repository root."""
import numpy as np,pandas as pd,json
from pathlib import Path
from research15_exit_compare import roll_ema,FRAMES
FX=.92
TP=[.5,1.,1.5,1.8]; SL=[.5,.75,1.]
FILES=['jan24','2024_04','2024_10','2025_03','2025_08','2026_02','2026_05','2026_07','2026_08','2026_09']
def setup(bars,hist):
    full=pd.concat([hist.loc[hist.index<bars.index[0]].tail(90000),bars.close])
    ok=np.ones(len(bars),bool)
    for f in FRAMES:
        h=full.resample(f,label='right',closed='left').last().dropna()
        d=roll_ema(h.to_numpy(),150,36)-roll_ema(h.to_numpy(),150,120)
        ok&=pd.Series(d,index=h.index).reindex(bars.index,method='ffill').to_numpy()>0
    return ok
def run(f,hist):
    d=pd.read_parquet('data/'+f+'.parquet',columns=['timestamp','bid','ask']).sort_values('timestamp',kind='stable')
    t=d.timestamp.astype('datetime64[ms, UTC]').astype('int64').to_numpy()
    b=d.bid.to_numpy(float);a=d.ask.to_numpy(float)
    assert np.isfinite(b).all() and np.isfinite(a).all() and (a>=b).all() and (b>0).all()
    ser=pd.Series(b,index=d.timestamp)
    m5=ser.resample('5min').ohlc().dropna();m1=ser.resample('1min').ohlc().dropna()
    assert .8<np.median(b)/hist.loc[m5.index[0]:m5.index[-1]].median()<1.2
    ok=setup(m5,hist)
    cut=len(m5)//2
    assert np.array_equal(ok[:cut],setup(m5.iloc[:cut],hist))
    sess=(m5.index.hour>=7)&(m5.index.hour<20)
    eligible=m5.index[sess&ok]
    pull=(m5.close<m5.open).shift(1,fill_value=False)&(m5.index.to_series().diff()==pd.Timedelta('5min'))
    rev=(m1.close>m1.open)&(m1.close.shift(1)<m1.open.shift(1))&(m1.index.to_series().diff()==pd.Timedelta('1min'))
    times=m1.index[rev]+pd.Timedelta('1min')
    times=times[times.floor('5min').isin(eligible.intersection(m5.index[pull]))]
    stats=dict(file=f,ticks=len(t),days=len(set(m5.index[sess].date)),session=int(sess.sum()),aligned=len(eligible),m1signals=len(times))
    out=[]; diag=[]
    for rule,dates in [('open',eligible),('pullback',times)]:
        for dt in dates:
            ms=int(dt.timestamp())*1000;bar=ms//300000*300000
            j=t.searchsorted(ms+250)
            if j>=len(t) or t[j]>ms+5000 or a[j]<=b[j] or a[j]-b[j]>.5:continue
            end=bar+300000 if rule=='open' else ms+120000
            k=t.searchsorted(end,side='left')
            if k>=len(t) or t[k]-end>5000:continue
            # Price on bid, spread already in entry ask. Commission round trip and slippage on each side.
            pnl=(b[j:k+1]-a[j]-.04)*FX-.20
            if rule=='open':
                raw=(b[j:k+1]-b[j])*FX
                diag.append([float(-pnl[0]),float(raw.max()),float(pnl.max()),float(pnl.min())])
            hi=np.maximum.accumulate(pnl).searchsorted(TP)
            lo=np.maximum.accumulate(-pnl).searchsorted(SL)
            limits=[300] if rule=='open' else [30,60,120]
            for horizon in limits:
                last=t.searchsorted(ms+horizon*1000)-j
                if t[j+last]-ms-horizon*1000>5000:continue
                for stop,il in zip(SL,lo):
                    if pnl[0]<=-stop:continue
                    for target,ih in zip(TP,hi):
                        idx=min(ih,il,last)
                        res='tp' if ih==idx else 'sl' if il==idx else 'time'
                        # Cap favorable overshoot, retain adverse stop overshoot.
                        out.append((rule,ms,bar,int(t[j+idx]),horizon,stop,target,res,min(target,float(pnl[idx])),(t[j+idx]-t[j])/1000))
    stats['diagnostics']=diag
    print(f,len(diag),flush=True)
    return stats,pd.DataFrame(out,columns=['rule','ms','bar','end','horizon','sl','tp','reason','pnl','seconds'])
if __name__=='__main__':
    hist=pd.read_parquet('data/xau.parquet',columns=['time_utc','close']).set_index('time_utc').sort_index().close
    frames=[];stats=[]
    for f in FILES:
        s,r=run(f,hist);frames.append(r);stats.append(s)
    df=pd.concat([x for x in frames if len(x)],ignore_index=True);df.to_parquet('data/micro16.parquet')
    Path('data/micro16_stats.json').write_text(json.dumps(stats,indent=2))
