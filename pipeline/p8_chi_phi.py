"""Step 10. Re-approvals of the legitimate wallets per token, with floors and USDT resets."""
import json,numpy as np,pandas as pd,params as P
T4=P.TOKENS; KS=(1,1.25,1.5,1.75,2,2.5,3,4); D=86400.
R=pd.read_parquet(f'{P.OUT}/work/p6_dung.parquet').sort_values(['g','i']); eth=np.mean([float(k[4]) for k in json.load(open(P.PRICE))])
bad=R[R.b_truoc.isna()|((R.i==0)&R.b_cap.isna())].g.unique(); X=R[~R.g.isin(bad)]
o={}
for g,z in X.groupby('g',sort=False):
    tk=z.token.iat[0]; sym,dec=T4.get(tk,('khac',0)); u=10**dec/(eth if sym=='WETH' else 1) if tk in T4 else None
    r=o.setdefault((z.o.iat[0],sym),{}); a=z.a.iat[0]
    def add(k,v): r[k]=r.get(k,0)+v
    Z=list(zip(z.am,z.b_truoc,z.b_cap)); tot=sum(x[0] for x in Z); add('n',len(Z)); add('quyen',1); add('b0_quyen',Z[0][2]==0)
    for k in KS:
        for F in (0,100,250) if u else (0,):
            f=lambda b:max(k*b,min(F*u,tot) if u else 0)
            c=f(Z[0][2]); n=res=dau=0
            for i,(am,bt,_) in enumerate(Z):
                if am>c*(1+1e-9): n+=1; res+=c>0; dau+=i==0; c=max(f(bt),am)
                c-=am
            add(f'k{k}_F{F}',n); add(f'res_k{k}_F{F}',res); add(f'dau_k{k}_F{F}',dau)
    for n,t in {'e1h':3600.,'e24h':D,'e7d':7*D,'e30d':30*D}.items():
        clk=a; k=0
        for ts in z.ts:
            if ts-clk>t: k+=1; clk=ts
        add(n,k)
V=pd.DataFrame.from_dict(o,orient='index').fillna(0); V.index=pd.MultiIndex.from_tuples(V.index,names=['o','sym']); V.reset_index().to_parquet(f'{P.OUT}/work/p8_vi.parquet')
