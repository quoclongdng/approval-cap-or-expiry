"""Check. Reconstructed balance at the approval against balanceOf at an archive node."""
import sys
exec(open('p1_09_continuous.py',encoding='utf-8').read().split('tot = {n: 0.0')[0])
import rpc_lo
c.execute("CREATE TABLE f0 AS SELECT token,src,arg_min(S,g) S,min(a) a FROM dd GROUP BY 1,2")
A=c.execute(f"SELECT f.token,f.src,min(e.ord) od,sum(0) z,(SELECT sum(usd) FROM dd WHERE dd.token=f.token AND dd.src=f.src) usd,md5(f.token||f.src||'p6') h FROM f0 f JOIN ev e ON e.token=f.token AND e.x=f.src AND e.t0='{P.T_APPROVAL}' AND e.y=f.S AND replace(substr(e.data,3),'0','')<>'' GROUP BY 1,2").df()
wt='0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2'; grp={'ngau_nhien':A.sort_values('h').head(100),'lon_nhat':A.sort_values('usd',ascending=False).head(100),'WETH':A[A.token==wt].sort_values('h').head(100)}
al=pd.concat(grp.values()).drop_duplicates(['token','src']); C=rpc_lo.doc([(t,o,int(b)//100000-1) for t,o,b in zip(al.token,al.src,al.od)],f'{W}/p6_kiem.parquet',3); O={}
for k,X in grp.items():
    z=[]
    for t,o,od in zip(X.token,X.src,X.od):
        g=E[(E.token==t)&(E.src==o)]; ev=[(r.ts,'in' if r.kind=='in' else 'out',r.amt) for r in g.itertuples(index=False)]; b=int(od)//100000
        est=sim.b0_min(ev)+sum((r.amt if r.kind=='in' else -r.amt) for r in g.itertuples(index=False) if r.ord//100000<b)
        v=C.get((t,o,b-1));
        if v is not None: z.append((est,v/10**P.TOKENS[t][1],float(g[g.ord//100000<=b].px.iloc[-1]) if len(g[g.ord//100000<=b]) else float(g.px.iloc[0])))
    z=np.array(z); d=(z[:,0]-z[:,1])*z[:,2]; O[k]={'n':len(z),'khop_1usd':int((abs(d)<=1).sum()),'thap_hon':int((d<-1).sum()),'cao_hon':int((d>1).sum()),'tong_dung_lai_usd':round((z[:,0]*z[:,2]).sum()),'tong_that_usd':round((z[:,1]*z[:,2]).sum()),'lech_lon_nhat':[round(x) for x in sorted(d,key=abs)[-5:]]}
json.dump(O,open(f'{P.RES}/p6_kiem_sodu.json','w'),indent=1,default=float); print(P.KY,json.dumps(O,default=float))
