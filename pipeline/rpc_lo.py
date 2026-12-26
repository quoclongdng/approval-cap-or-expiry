"""Batched historical balanceOf reads from public archive nodes, with a local cache."""
import json,time,os,threading,queue,urllib.request
U=[("https://eth-mainnet.public.blastapi.io",20,2),("https://rpc.mevblocker.io",20,3),("https://eth.drpc.org",3,2),("https://gateway.tenderly.co/public/mainnet",3,2)]
def doc(keys,path,workers=None):
    import pandas as pd
    C={}
    if os.path.exists(path): C={(a,b,int(d)):v for a,b,d,v in pd.read_parquet(path).itertuples(index=False)}
    Q=queue.Queue(); todo=[k for k in dict.fromkeys(keys) if k not in C]; [Q.put((k,0)) for k in todo]; L=threading.Lock(); t0=time.time(); dem={u:0 for u,*_ in U}; N=len(C)+len(todo)
    def luu():
        with L: Z=[(a,b,d,v) for (a,b,d),v in C.items()]
        pd.DataFrame(Z,columns=['token','o','bn','v']).to_parquet(path)
    def tho(u,m):
        nghi=0.05
        while len(C)<N and not het.is_set():
            ks=[]
            try:
                while len(ks)<m: ks.append(Q.get_nowait())
            except queue.Empty: pass
            if not ks: time.sleep(.3); continue
            b=json.dumps([{"jsonrpc":"2.0","id":j,"method":"eth_call","params":[{"to":t,"data":"0x70a08231"+"0"*24+o[2:]},hex(n)]} for j,((t,o,n),_) in enumerate(ks)]).encode(); out={}
            try:
                for x in json.load(urllib.request.urlopen(urllib.request.Request(u,b,{"Content-Type":"application/json","User-Agent":"Mozilla/5.0"}),timeout=6)):
                    v=x.get('result')
                    if v is not None and len(v)>=3: out[x['id']]=float(int(v,16))
                    elif v=='0x' or 'revert' in str(x.get('error','')).lower(): out[x['id']]=float('nan')
            except Exception: pass
            with L:
                for j,v in out.items(): C[ks[j][0]]=v
                dem[u]+=len(out)
            for j,(k,a) in enumerate(ks):
                if j not in out:
                    if a<25: Q.put((k,a+1))
                    else: bo.append(k)
            nghi=max(.05,nghi*.8) if len(out)==len(ks) else min(4,nghi*2+.1); time.sleep(nghi)
            if len(C)+len(bo)>=N: het.set()
    bo=[]; het=threading.Event(); T=[threading.Thread(target=tho,args=(u,m),daemon=True) for u,m,w in U for _ in range(w)]; [t.start() for t in T]; k=0
    while any(t.is_alive() for t in T):
        time.sleep(1); k+=1
        if k%30==0: print(len(C),N,round(time.time()-t0),dem,flush=True)
        if k%120==0: luu()
    luu(); print('thieu',sum(x not in C for x in keys),'nan',sum(v!=v for v in C.values()),round(time.time()-t0),flush=True)
    return C
