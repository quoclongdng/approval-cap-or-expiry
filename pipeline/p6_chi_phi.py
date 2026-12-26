"""Step 8. Re-approvals under each control for all legitimate wallets."""
import json,numpy as np,pandas as pd,params as P
H,D=3600.,86400.; TA={'1h':H,'24h':D,'7d':7*D,'30d':30*D}; T4=P.TOKENS
R=pd.read_parquet(f'{P.OUT}/work/p6_dung.parquet').sort_values(['g','i']); eth=np.mean([float(k[4]) for k in json.load(open(P.PRICE))])
bad=R[R.b_truoc.isna()|((R.i==0)&R.b_cap.isna())].g.unique(); X=R[~R.g.isin(bad)]
def chay(X):
    o={}
    for g,z in X.groupby('g',sort=False):
        z=list(zip(z.i,z.ts,z.slf,z.am,z.b_truoc,z.b_cap)); a=X_a[g]; tk=X_t[g]; u=1/((eth if T4[tk][0]=='WETH' else 1)/10**T4[tk][1]) if tk in T4 else None; r=o.setdefault(X_o[g],{})
        def add(k,v): r[k]=r.get(k,0)+v
        add('n',len(z)); add('n4',len(z) if u else 0); add('n30',sum(x[1]-a<=30*D for x in z))
        for n,t in TA.items():
            for che in('cd','idle'):
                clk=a; k=k4=k30=0
                for _,ts,slf,*_x in z:
                    if ts-clk>t: k+=1; k30+=ts-a<=30*D; clk=ts
                    elif che=='idle' and slf: clk=ts
                add(f'{che}_{n}',k); add(f'{che}4_{n}',k if u else 0); add(f'{che}30_{n}',k30)
        def cap(f,ten,b4=False):
            c_=f(z[0][5]); k=k1=k30=0
            for i,ts,_,am,bt,_c in z:
                if am>c_*(1+1e-9): k+=1; k1+=i==0; k30+=ts-a<=30*D; c_=max(f(bt),am)
                c_-=am
            add(ten,k)
            if ten=='cap': add('cap_dau',k1); add('cap4',k if u else 0); add('cap30',k30)
        cap(lambda b:b,'cap')
        for m in(1.5,2): cap(lambda b:m*b,f'cap_x{m}')
        if u:
            for F in(100,1000): cap(lambda b:max(b,F*u),f'cap4_san{F}')
    return pd.DataFrame.from_dict(o,orient='index').fillna(0)
fr=X.drop_duplicates('g').set_index('g'); X_a,X_t,X_o=fr.a.to_dict(),fr.token.to_dict(),fr.o.to_dict()
V=chay(X); V.to_parquet(f'{P.OUT}/work/p6_vi.parquet'); m4=set(R[R.mau400].o); V4=V[V.index.isin(m4)]
def bt(V,a,b,n):
    M=V[[n,a,b]].to_numpy(float); rg=np.random.default_rng(P.SEED); Z=[]
    for _ in range(1000):
        s=M[rg.integers(0,len(M),len(M))].sum(0); Z.append([100*s[1]/s[0],100*s[2]/s[0],100*(s[1]-s[2])/s[0]])
    s=M.sum(0); k=np.percentile(Z,[2.5,97.5],axis=0).T; return [[round(x,2),*np.round(y,2).tolist()] for x,y in zip([100*s[1]/s[0],100*s[2]/s[0],100*(s[1]-s[2])/s[0]],k)]
r={'vi':len(V),'lan_dung':int(V.n.sum()),'bo_vi_loi_doc_[quyen,lan dung]':[len(bad),int(R.g.isin(bad).sum())],'mau400_[cap,idle7d]':[round(100*V4[k].sum()/V4.n.sum(),2) for k in('cap','idle_7d')]}
for a,b,n in [('cap','cd_7d','n'),('cap','cd_24h','n'),('cd_1h','cd_30d','n'),('cap','idle_7d','n'),('cap','idle_24h','n'),('idle_1h','idle_30d','n'),('cap_x1.5','cap_x2','n'),('cap4','cd4_7d','n4'),('cap4','cd4_24h','n4'),('cap4_san100','cap4_san1000','n4'),('cap30','cd30_7d','n30'),('cap30','cd30_24h','n30')]: r[f'{a}|{b}|{n}']=bt(V,a,b,n)
r['cap_lan_dau']=round(100*V.cap_dau.sum()/V.n.sum(),2); r['vi_bi_gian_doan_%[cap,cd7d,cd24h]']=[round(100*float((V[k]>0).mean()),2) for k in('cap','cd_7d','cd_24h')]
q=V.n.quantile(.99); r['bo_1%_vi_dung_nhieu_[nguong,cap,cd7d,cd24h]']=[q,*(round(100*V[V.n<=q][k].sum()/V[V.n<=q].n.sum(),2) for k in('cap','cd_7d','cd_24h'))]
r['vi_<=5_lan_[vi,cap,cd7d]']=[int((V.n<=5).sum()),*(round(100*V[V.n<=5][k].sum()/V[V.n<=5].n.sum(),2) for k in('cap','cd_7d'))]; r['n4']=int(V.n4.sum())
json.dump(r,open(f'{P.RES}/p6_chi_phi.json','w'),indent=1,default=float); print(P.KY); [print('  ',k,v) for k,v in r.items()]
