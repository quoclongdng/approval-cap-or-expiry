"""Step 11. Approvals made with an empty wallet, unlimited approvals, 30-day costs, and Permit2 loss per token."""
import json,numpy as np,pandas as pd,params as P
W=f'{P.OUT}/work'; T4=P.TOKENS; r={}
D=pd.read_parquet(f'{W}/p6_dung.parquet').sort_values(['g','i']); fr=D[D.i==0].copy(); c=P.con(mem='14GB',threads=6)
c.register('fr',fr[['token','o','abn','g']])
c.execute("CREATE MACRO a20(x) AS '0x' || right(x,40)")
Q=c.execute(f"""SELECT f.g, max(CASE WHEN length(l.data)>=66 AND substr(l.data,3,40)<>repeat('0',40) THEN 1 ELSE 0 END) vh, count(*) k
  FROM fr f JOIN read_parquet('{P.OUT}/raw/logs/*.parquet') l ON l.address=f.token AND l.block_number=f.abn AND len(l.topics)=3 AND l.topics[1]='{P.T_APPROVAL}' AND a20(l.topics[2])=f.o GROUP BY 1""").df()
assert len(Q)==len(fr)
fr=fr.merge(Q,on='g'); fr['rong']=(fr.b_cap==0).astype(int); fr['sym']=[T4.get(t,('khac',))[0] for t in fr.token]
D['sym']=[T4.get(t,('khac',))[0] for t in D.token]; D=D.merge(fr[['g','vh','rong']],on='g'); fr[['o','g','sym','vh','rong','a']].to_parquet(f'{W}/p10_quyen.parquet')
def cf(z,k):
    o=np.zeros(len(z)); cap=0
    for j,(i,am,bt,bc) in enumerate(zip(z.i,z.am,z.b_truoc,z.b_cap)):
        if i==0: cap=k*bc
        if am>cap*(1+1e-9): o[j]=1; cap=max(k*bt,am)
        cap-=am
    return o
def hh(z,tau):
    o=np.zeros(len(z)); clk=0
    for j,(i,ts,a) in enumerate(zip(z.i,z.ts,z.a)):
        if i==0: clk=a
        if ts-clk>tau: o[j]=1; clk=ts
    return o
bad=D[D.b_truoc.isna()|((D.i==0)&D.b_cap.isna())].g.unique(); D=D[~D.g.isin(bad)].copy(); D['c1']=cf(D,1); D['c2']=cf(D,2); D['e7']=hh(D,7*86400); D['e24']=hh(D,86400)
f=lambda z:{'vi':z.o.nunique(),'lan':len(z),**{k:round(100*z[k].mean(),1) for k in('c1','c2','e24','e7')}}
F4=D[D.sym!='khac']; r['moi']=f(D); r['bon']=f(F4); r['usdt']=f(D[D.sym=='USDT'])
r['moi_vo_han']=f(D[D.vh==1]); r['moi_huu_han']=f(D[D.vh==0]); r['bon_vo_han']=f(F4[F4.vh==1]); r['bon_huu_han']=f(F4[F4.vh==0])
r['bon_bo_quyen_rong']=f(F4[F4.rong==0]); r['quyen_rong_tren_100_[moi,bon,usdt]']=[round(100*z.drop_duplicates('g').rong.sum()/len(z),1) for z in(D,F4,D[D.sym=='USDT'])]
if P.KY=='kp':
    m=D[(D.sym=='USDT')&(D.rong==1)&(D.a>=pd.Timestamp('2023-02-01').timestamp())&(D.a<pd.Timestamp('2023-04-01').timestamp())]; z=m[m.i==0]
    r['cum']={'vi':z.o.nunique(),'quyen':len(z),'usd_tv':z.am.median()/1e6,'cho_giay_tv':(z.ts-z.a).median()}
    v=set(z.o); r['bon_bo_cum']=f(F4[~F4.o.isin(v)]); r['usdt_bo_cum']=f(D[(D.sym=='USDT')&~D.o.isin(v)]); r['moi_bo_cum']=f(D[~D.o.isin(v)])
F4_30=F4[(F4.ts-F4.a)<=30*86400]; r['bon_30ngay']=f(F4_30); r['moi_30ngay']=f(D[(D.ts-D.a)<=30*86400])
# per-wallet table, read by p9_xuat.py
D['b4']=(D.sym!='khac').astype(int); D['dau']=((D.i==0)&(D.rong==1)).astype(int); t30=((D.ts-D.a)<=30*86400).astype(int); V={}
for ten,m in {'approvals_while_empty':D.dau,'approvals_while_empty_four_tokens':D.dau*D.b4}.items(): V[ten]=m.groupby(D.o).sum()
for duoi,m in {'unlimited_four_tokens':D.b4*D.vh,'30days_four_tokens':D.b4*t30}.items():
    V['uses_'+duoi]=m.groupby(D.o).sum()
    for n,k in {'cap':'c1','cap_double':'c2','expiry_7d':'e7'}.items(): V[f'reapprovals_{n}_{duoi}']=(m*D[k]).groupby(D.o).sum()
V=pd.DataFrame(V); V['empty_usdt_group']=[int(P.KY=='kp' and o in v) for o in V.index]; V.astype(int).to_parquet(f'{W}/p10_vi.parquet')
# loss side
X=pd.read_parquet(f'{W}/p8_ket.parquet'); X=X[X.signed==0]; b=pd.cut(X.obs,[0,100,1000,1e4,1e18])
Y=X[(X.obs>0)&(X.none>0)]; r['san_theo_co_[ca,k1,k2,k2F100,ca mat them>1usd]']={str(k):[len(z),*(round(100*(1-z[q]/z.none).mean(),1) for q in('k1_F0','k2_F0','k2_F100')),int((z.k2_F100>z.k2_F0+1).sum())] for k,z in Y.groupby(b,observed=True)}
r['gia_tri_0']={'ca':int((X.obs==0).sum()),'none_usd':round(float(X[X.obs==0].none.sum()),1),'none_ty_le_%':round(100*X[X.obs==0].none.sum()/X.none.sum(),5)}
r['nhieu_spender']=[int((X.nS>1).sum()),round(100*X[X.nS>1].obs.sum()/X.obs.sum(),2)]
ds=','.join("'"+k+"'" for k in T4)
r['mat_Permit2_theo_token']={T4[k][0]:round(v) for k,v in c.execute(f"SELECT token,sum(usd) FROM read_parquet('{W}/drains.parquet') WHERE duong='c' AND usd IS NOT NULL AND g_ts::DATE<=DATE '{P.D_MAIN}' AND token IN ({ds}) GROUP BY 1").fetchall()}
json.dump(r,open(f'{P.RES}/p10_bo_sung.json','w',encoding='utf-8'),indent=1,ensure_ascii=False,default=float); print(P.KY); [print('  ',k,v) for k,v in r.items()]
