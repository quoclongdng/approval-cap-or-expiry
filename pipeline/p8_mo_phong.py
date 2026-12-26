"""Step 9. Replay every case for the cap multiples, the floors, the requested amounts, the linked payments and the delayed attackers (100 draws)."""
import heapq,pickle,sys,time,numpy as np,pandas as pd,params as P
from multiprocessing import Pool
sys.path.insert(0,'.'); import p1_sim as sim
INF=1e18; D=86400.; BIN=[0,1000,10000,1e300]; NDRAW=100
z_=np.load(f'{P.ROOT17}/work/p6_tre.npz'); DL=[z_[k] for k in z_.files]
def chay(ev,mk,cap,tau,end,dl=None,knows=False,honour=False,tmax=INF,thu_tu=False,no=False):
    cf=sim.b0_min(ev); loss=0.; st={}; h=[]; n=0; px=ev[0][3]; debt=0.
    A=[(m[0],0,i,m) for i,m in enumerate(mk) if m[0]<=tmax]+[(e[0],1,i,e) for i,e in enumerate(ev) if e[0]<=tmax]
    A.sort(key=(lambda z:(z[3][4],z[1])) if thu_tu else (lambda z:z[:3]))
    def sweep(t):
        nonlocal cf,loss
        for v in st.values():
            if v[0]>0 and t-v[1]<=tau and cf>0: x=min(cf,v[0]); loss+=x*px; cf-=x; v[0]-=x
    def plan(t,usd):
        nonlocal n
        if dl is None: sweep(t); return
        w=t+dl(n,usd); n+=1
        if knows:
            ex=[v[1]+tau for v in st.values() if v[0]>0 and t-v[1]<=tau]
            if ex: w=min(w,max(ex))
        if w<=min(tmax,end): heapq.heappush(h,w)
    for t,k_,_,x in A:
        while h and h[0]<t: sweep(heapq.heappop(h))
        if k_==0:
            _,s,pos,req,_o=x
            if pos:
                r=INF if cap is None else cap(cf,px,req)
                if honour: r=min(r,req)
                st[s]=[r,t]; plan(t,cf*px)
            else: st.pop(s,None)
        else:
            _,k,a,px,*_r=x
            if k=='in':
                if no: b=min(a,debt); debt-=b; a-=b
                cf+=a; plan(t,a*px)
            elif k=='out': b=min(cf,a); cf-=b; debt+=a-b
    while h: sweep(heapq.heappop(h))
    return loss
def phat_lai(ev,mk,f,tau=INF):
    cf=sim.b0_min(ev); loss=0.; j=0; rem={}; M=sorted(mk,key=lambda m:m[0])
    for ts,k,a,p,_o,S in ev:
        while j<len(M) and M[j][0]<=ts: m=M[j]; j+=1; rem[m[1]]=[f(cf) if m[2] else 0.,m[0]]
        if k=='in': cf+=a
        elif k=='out': cf-=min(cf,a)
        elif S in rem and rem[S][0]>0 and ts-rem[S][1]<=tau: x=min(cf,a,rem[S][0]); loss+=x*p; cf-=x; rem[S][0]-=x
    return loss
K=lambda k,F=0:(lambda b,p,r:max(k*b,min(F/p,r)))
KS=(1,1.25,1.5,1.75,2,2.5,3,4)
TR={'none':(None,INF),'k1':(K(1),INF),'k2':(K(2),INF),'e24h':(None,D),'e7d':(None,7*D)}
def ca(x):
    ev,mk,end=x['ev'],x['mk'],x['end']; r={k:x[k] for k in('token','src','S','obs','signed')}; r['nS']=len(x['SS']); r['SS']='|'.join(x['SS'])
    c=lambda *a,**k:chay(ev,mk,*a,end,**k)
    r['none']=c(None,INF); r['e24h']=c(None,D); r['e7d']=c(None,7*D)
    for k in KS:
        for F in (0,100,250): r[f'k{k}_F{F}']=c(K(k,F),INF)
    r['k2+e7d']=c(K(2),7*D); r['k2+e24h']=c(K(2),D)
    a0=min([m[0] for m in mk if m[2]],default=None)
    for n,(f,ta) in TR.items():
        r['hon_'+n]=c(f,ta,honour=True); r['ord_'+n]=c(f,ta,thu_tu=True); r['no_'+n]=c(f,ta,no=True)
        r['tat_'+n]=c(f,ta,honour=True,thu_tu=True)
        r['h30_'+n]=c(f,ta,tmax=a0+30*D) if a0 else np.nan
    r['rec_k2']=phat_lai(ev,mk,lambda b:2*b); r['rec_k1']=phat_lai(ev,mk,lambda b:b); r['rec_e7d']=phat_lai(ev,mk,lambda b:INF,7*D)
    if x['signed']==0:
        N=sum(1 for e in ev if e[1]=='in')+sum(1 for m in mk if m[2])+1
        S={n:[] for n in('none','k1','k2','Ke24h','Ke7d','e24h','e7d','Kk2+e7d')}
        for j in range(NDRAW):
            rg=np.random.default_rng([P.SEED,x['i'],j]); U=rg.random(N); dl=lambda n,u:float((lambda A:A[int(U[n]*len(A))])(DL[int(np.digitize(u,BIN)-1)]))
            for n,(f,ta) in TR.items(): S[n].append(c(f,ta,dl=dl))
            S['Ke24h'].append(c(None,D,dl=dl,knows=True)); S['Ke7d'].append(c(None,7*D,dl=dl,knows=True)); S['Kk2+e7d'].append(c(K(2),7*D,dl=dl,knows=True))
        for n,v in S.items(): r['del_'+n]=float(np.mean(v)); r['_v_'+n]=v
    return r
if __name__=='__main__':
    L=pickle.load(open(f'{P.OUT}/work/p8_ca.pkl','rb')); L.sort(key=lambda x:-len(x['ev'])); n=int(sys.argv[1]) if len(sys.argv)>1 else 0
    if n: L=L[::len(L)//n]
    t=time.time()
    with Pool(8) as p: R=list(p.imap_unordered(ca,L,chunksize=8))
    R=pd.DataFrame(R); print(P.KY,len(R),'giay',round(time.time()-t),'su kien',sum(len(x['ev']) for x in L))
    if not n: R.to_parquet(f'{P.OUT}/work/p8_ket.parquet')
