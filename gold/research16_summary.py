import pandas as pd,numpy as np,json
from pathlib import Path
df=pd.read_parquet('data/micro16.parquet').sort_values('ms')
dt=pd.to_datetime(df.ms,unit='ms',utc=True)
df['hour']=dt.dt.hour
df['year']=dt.dt.year
df['day']=df.ms//86400000
def stats(y):
    hits=y.reason=='tp'
    return dict(n=len(y),tp=int(hits.sum()),sl=int((y.reason=='sl').sum()),timeout=int((y.reason=='time').sum()),hit=round(hits.mean()*100,2),net=round(y.pnl.sum(),2),avg=round(y.pnl.mean(),4),median_sec=round(y.loc[hits,'seconds'].median(),2) if hits.any() else None)
def sequential(y):
    last=-1;ix=[];peak=eq=3000.;day=None;n=0;halt=False
    for z in y.itertuples():
        if z.day!=day:day=z.day;n=0;start=eq
        if z.ms<=last or n>=10 or start-eq>=30 or halt:continue
        ix.append(z.Index);n+=1;last=z.end;eq+=z.pnl;peak=max(peak,eq);halt=peak-eq>=60
    return y.loc[ix]
def table(x):
    out=[]
    for keys,g in x.groupby(['horizon','sl','tp']):
        h,s,t=keys
        for period,y in [('all',g),('2024-25',g[g.year<2026]),('2026',g[g.year==2026])]:
            if y.empty:continue
            r=dict(seconds=h,stop=s,target=t,period=period,**stats(y))
            if g.rule.iloc[0]=='pullback':
                sub=sequential(y)
                repeated=sub[sub.duplicated('bar')]
                r.update(executed=len(sub),executed_net=round(sub.pnl.sum(),2),reentries=len(repeated),reentry_net=round(repeated.pnl.sum(),2),max_day=round(sub.groupby('day').pnl.sum().max(),2),active_days=sub.day.nunique())
            out.append(r)
    return pd.DataFrame(out)
x=df[df.rule=='open'];y=df[df.rule=='pullback']
a=table(x);p=table(y)
print(a[a.period=='all'].to_string(index=False))
print(p[p.period=='all'].sort_values('avg',ascending=False).head(6).to_string(index=False))
for rule,g in [('open',x),('pullback',y)]:
    z=g[(g.sl==1)&(g.tp==.5)&(g.horizon==(300 if rule=='open' else 60))]
    print(rule,stats(z))
    print(pd.DataFrame([dict(hour=h,**stats(w)) for h,w in z.groupby('hour')]).to_string(index=False))
    if rule=='pullback':
        print(p[(p.stop==1)&(p.target==.5)&(p.seconds==60)].to_string(index=False))
        print('yearly',[(k,stats(v)) for k,v in z.groupby('year')])
        print('blocks',[(k,stats(v)) for k,v in z.groupby((z.hour-7)//3)])
        print('worst',z.pnl.min(),'stops mean',z[z.reason=='sl'].pnl.mean())
        print('per hour best any',max((w.pnl.mean(),key,len(w)) for key,w in g.groupby(['horizon','sl','tp','hour']) if len(w)>=30))
a.to_csv('gold/micro16_open.csv',index=False);p.to_csv('gold/micro16_pullback.csv',index=False)
s=json.load(open('data/micro16_stats.json'))
v=np.array([r for w in s for r in w['diagnostics']])
print('diagnostics',len(v),v[:,0].mean(),np.median(v[:,0]),(v[:,1]>=.5).sum(),(v[:,2]>=.5).sum(),(v[:,2]>0).sum())
assert len(v)==len(x[(x.sl==1)&(x.tp==.5)])
for tab in (a,p):assert (tab.tp+tab.sl+tab.timeout==tab.n).all()
