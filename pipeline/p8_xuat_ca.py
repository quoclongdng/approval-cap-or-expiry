"""Step 8. Write the event sequence of every case, with log positions, for the parallel replay."""
import pickle
s=open('p6_tan_cong.py',encoding='utf-8').read().split('def sim2(')[0]; exec(s)
mo={}
for t,o,s_,ts,od,pos,req,slf in G2.itertuples(index=False): mo.setdefault((t,o),[]).append((ts,s_,bool(pos),INF if req is None or req!=req else req,int(od)))
sg=dict(((t,s),x) for t,s,x in q("SELECT token,src,sum(usd) FILTER(WHERE NOT a_self)/sum(usd) FROM dd GROUP BY 1,2"))
L=[]
for i,((t,o),g) in enumerate(E.groupby(['token','src'],sort=False)):
    dr=g[g.kind=='drain']
    if dr.empty: continue
    u=(dr.amt*dr.px).groupby(dr.S).sum()
    L.append(dict(i=i,token=P.TOKENS[t][0],src=o,S=u.idxmax(),SS=sorted(u.index),obs=float(u.sum()),signed=float(sg.get((t,o)) or 0),end=END,
      ev=[(r.ts,r.kind,r.amt,r.px,int(r.ord),r.S) for r in g.itertuples(index=False)],mk=mo.get((t,o),[])))
pd.DataFrame({'SS':['|'.join(x['SS']) for x in L]}).to_parquet(f'{W}/p8_ca_spender.parquet'); pickle.dump(L,open(f'{W}/p8_ca.pkl','wb')); print(P.KY,len(L))
