"""Step 6. Replay every case under each control against the same attacker (immediate, delayed) and in fixed observation windows."""
import heapq, json, sys
exec(open('p1_09_continuous.py',encoding='utf-8').read().split('tot = {n: 0.0')[0])
INF=1e18; NDRAW=5
G2=c.execute(f"""SELECT e.token,e.x src,e.y S,e.ts,e.ord,replace(substr(e.data,3),'0','')<>'' pos,amt(e.data)/pow(10,tk.dec) req,t.f=e.x slf
  FROM ev e JOIN tk USING(token) JOIN (SELECT DISTINCT token,src,S FROM dd) k ON k.token=e.token AND k.src=e.x AND k.S=e.y
  JOIN (SELECT DISTINCT ON (hash) hash,f FROM read_parquet('{P.OUT}/raw/tx/*.parquet')) t ON t.hash=e.txh
  WHERE e.t0='{P.T_APPROVAL}' ORDER BY e.token,e.x,e.ord""").df()
mk={}
for t,o,s,ts,od,pos,req,slf in G2.itertuples(index=False):
    mk.setdefault((t,o),[]).append((ts,s,bool(pos),INF if req is None or req!=req else req))
def sim2(ev,marks,cap,tau,dly,honour=False,knows=False,tmax=INF):
    cf=sim.b0_min(ev); loss=0.0; st={}; h=[]; n=0; px=ev[0][3]
    seq=sorted([(a,0,i,('m',s,pos,req)) for i,(a,s,pos,req) in enumerate(marks) if a<=tmax]+[(e[0],1,i,('e',)+tuple(e[1:4])) for i,e in enumerate(ev) if e[0]<=tmax],key=lambda z:z[:3])
    def sweep(t):
        nonlocal cf,loss
        for v in st.values():
            if v[0]>0 and t-v[1]<=tau and cf>0:
                x=min(cf,v[0]); loss+=x*px; cf-=x; v[0]-=x
    def plan(t,usd):
        nonlocal n
        d=dly(usd); n+=1
        w=t+d
        if knows:
            ex=[v[1]+tau for v in st.values() if v[0]>0 and t-v[1]<=tau]
            if ex: w=min(w,max(ex))
        if w<=min(tmax,END): heapq.heappush(h,(w,n))
    for t,_,_,x in seq:
        while h and h[0][0]<t: sweep(heapq.heappop(h)[0])
        if x[0]=='m':
            _,s,pos,req=x
            if pos:
                r=INF if not cap else cf
                if honour: r=min(r,req)
                st[s]=[r,t]; plan(t,cf*px)
            else: st.pop(s,None)
        else:
            _,k,a,px=x
            if k=='in': cf+=a; plan(t,a*px)
            elif k=='out': cf-=min(cf,a)
        while h and h[0][0]<=t and dly is ZERO: sweep(heapq.heappop(h)[0])
    while h: sweep(heapq.heappop(h)[0])
    return loss
ZERO=lambda usd:0.0

BIN=[0,1000,10000,1e300]
def tre_mau():
    o=[[],[],[]]
    for (t,ow),g in E.groupby(['token','src'],sort=False):
        ev=[(r.ts,r.kind,r.amt,r.px) for r in g.itertuples(index=False)]; dr=[e[0] for e in ev if e[1]=='drain']
        if not dr: continue
        ch=gd.get((t,ow),{}); cf=sim.b0_min(ev); ar=[]; ms=[(m[0],0,m) for m in mk.get((t,ow),[]) if m[2]]
        for z in sorted(ms+[(e[0],1,e) for e in ev],key=lambda z:z[:2]):
            if z[1]==0:
                if cf>0: ar.append((z[0],cf*ev[0][3]))
            else:
                _,k,a,p=z[2]
                if k=='in':
                    if any(live(q_,INF,z[0]) for q_ in ch.values()): ar.append((z[0],a*p))
                    cf+=a
                else: cf-=min(cf,a)
        for ts,u in ar:
            nx=[d_ for d_ in dr if d_>=ts]; o[int(np.digitize(u,BIN)-1)].append(nx[0]-ts if nx else INF)
    return [np.array(x) for x in o]
F=f'{P.ROOT17}/work/p6_tre.npz'
if P.KY=='kp': DL=tre_mau(); np.savez(F,*DL)
else: z_=np.load(F); DL=[z_[k] for k in z_.files]
rows=[]; sg=dict(((t,s),x) for t,s,x in q("SELECT token,src,sum(usd) FILTER(WHERE NOT a_self)/sum(usd) FROM dd GROUP BY 1,2"))
POL={'none':(False,INF),'cap':(True,INF),'e1h':(False,H),'e24h':(False,D),'e7d':(False,7*D),'e30d':(False,30*D),'capx7d':(True,7*D)}
for i,((t,o),g) in enumerate(E.groupby(['token','src'],sort=False)):
    dr=g[g.kind=='drain']
    if dr.empty: continue
    ev=[(r.ts,r.kind,r.amt,r.px) for r in g.itertuples(index=False)]; m=mk.get((t,o),[]); a0=min([a for a,_,p_,_ in m if p_],default=None)
    r={'token':P.TOKENS[t][0],'src':o,'S':(dr.amt*dr.px).groupby(dr.S).sum().idxmax(),'obs':(dr.amt*dr.px).sum(),'signed':float(sg.get((t,o)) or 0),'a0':a0}
    for n_,(cp,ta) in POL.items():
        r[f'imm_{n_}']=sim2(ev,m,cp,ta,ZERO);
        if n_ in('none','cap','e24h','e7d'):
            r[f'hon_{n_}']=sim2(ev,m,cp,ta,ZERO,honour=True)
            if a0:
                for Hz in (30,90):
                    r[f'h{Hz}_{n_}']=sim2(ev,m,cp,ta,ZERO,tmax=a0+Hz*D) if a0+Hz*D<=END else np.nan
            for kn in ((False,True) if n_[0]=='e' else (False,)):
                v=0
                for j in range(NDRAW):
                    rg=np.random.default_rng([P.SEED,i,j]); d_=lambda u: float(rg.choice(DL[int(np.digitize(u,BIN)-1)]))
                    v+=sim2(ev,m,cp,ta,d_,knows=kn)/NDRAW
                r[f'del{"K" if kn else ""}_{n_}']=v
    r['obs30']=sum(e[2]*e[3] for e in ev if e[1]=='drain' and a0 and e[0]<=a0+30*D)
    rows.append(r)
R=pd.DataFrame(rows); R.to_parquet(f'{W}/p6_ca.parquet')
def bt(X,a,b,base):
    M=X.groupby('S')[[base,a,b]].sum().to_numpy(); rg=np.random.default_rng(P.SEED); Z=[]
    for _ in range(1000):
        s=M[rg.integers(0,len(M),len(M))].sum(0); Z.append([100*(1-s[1]/s[0]),100*(1-s[2]/s[0]),100*(s[2]-s[1])/s[0]])
    s=M.sum(0); p_=[100*(1-s[1]/s[0]),100*(1-s[2]/s[0]),100*(s[2]-s[1])/s[0]]; k=np.percentile(Z,[2.5,97.5],axis=0).T
    return [[round(x,2),*np.round(y,2).tolist()] for x,y in zip(p_,k)]
out={'TOT':TOT,'so_ca':len(R),'obs':R.obs.sum(),'tre_[n,%<=1h,%<=24h,%khong bao gio]':[[len(x),*(round(100*float(np.mean(x<=y)),1) for y in(H,D)),round(100*float(np.mean(x>=INF)),1)] for x in DL]}
for lab,X in {'tu_gui':R[R.signed==0],'tat_ca':R}.items():
    u={'n':len(X),'spender':int(X.S.nunique()),'obs':X.obs.sum(),'mat_khong_gioi_han_vet':X.imm_none.sum(),'mat_khong_gioi_han_tre':X.del_none.sum()}
    for a,b,base in [('imm_cap','imm_e7d','imm_none'),('imm_cap','imm_e24h','imm_none'),('imm_e1h','imm_e30d','imm_none'),('imm_cap','imm_e7d','obs'),('imm_capx7d','imm_cap','imm_none'),('del_cap','del_e7d','del_none'),('del_cap','delK_e7d','del_none'),('del_cap','delK_e24h','del_none'),('hon_cap','hon_e7d','hon_none'),('h30_cap','h30_e7d','h30_none'),('h30_cap','h30_e24h','h30_none')]: u[f'{a}|{b}|{base}']=bt(X,a,b,base)
    Y=X[X.h90_none.notna()]; u['h90_n']=len(Y); u['h90_cap|h90_e7d|h90_none']=bt(Y,'h90_cap','h90_e7d','h90_none')
    for pc in (1,5):
        Y=X[X.obs<X.obs.quantile(1-pc/100)]; u[f'bo_{pc}%_ca_lon_[cap,7d]']=[round(100*(1-Y[k].sum()/Y.imm_none.sum()),2) for k in('imm_cap','imm_e7d')]
    tp=X.groupby('S').obs.sum().nlargest(10).index; Y=X[~X.S.isin(tp)]; u['bo_top10_[cap,7d]']=[round(100*(1-Y[k].sum()/Y.imm_none.sum()),2) for k in('imm_cap','imm_e7d')]
    Y=X[X.imm_none>0]; sh=lambda k:(1-Y[k]/Y.imm_none)*100; u['moi_ca_[cap,7d]']=[round(sh('imm_cap').mean(),2),round(sh('imm_e7d').mean(),2)]
    u['theo_muc_[n,%usd,cap,7d]']={str(k):[len(z),round(100*z.obs.sum()/X.obs.sum(),2),round((100*(1-z.imm_cap/z.imm_none)).mean(),2),round((100*(1-z.imm_e7d/z.imm_none)).mean(),2)] for k,z in Y.groupby(pd.cut(Y.obs,[0,100,1000,10000,1e12]),observed=True)}
    u['theo_token_%usd']=(100*X.groupby('token').obs.sum()/X.obs.sum()).round(2).to_dict(); u['bo_WETH_[cap,7d]']=[round(100*(1-X[X.token!='WETH'][k].sum()/X[X.token!='WETH'].imm_none.sum()),2) for k in('imm_cap','imm_e7d')]
    out[lab]=u
fin=G2[G2.pos]; out['quyen_doc_hai_huu_han_%']=round(100*float((~fin.req.isna()).mean()),2)
out['usd_USDC_DAI_10-13/03/2023']=q("SELECT coalesce(sum(usd),0) FROM d JOIN tk USING(token) WHERE sym IN('USDC','DAI') AND ts BETWEEN epoch(TIMESTAMP '2023-03-10') AND epoch(TIMESTAMP '2023-03-14')")[0][0]
json.dump(out,open(f'{P.RES}/p6_tan_cong.json','w',encoding='utf-8'),ensure_ascii=False,indent=1,default=float); print(json.dumps(out,ensure_ascii=False,indent=1,default=float))
