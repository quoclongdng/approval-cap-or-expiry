"""Check by eth_call that USDT rejects a change between two non-zero allowances and that it has no permit function."""
import json,urllib.request,pandas as pd,params as P
URL='https://eth-mainnet.public.blastapi.io'
def rpc(m,p):
    r=urllib.request.Request(URL,json.dumps({'jsonrpc':'2.0','id':1,'method':m,'params':p}).encode(),{'content-type':'application/json','user-agent':'curl/8'})
    return json.load(urllib.request.urlopen(r,timeout=30))
w=lambda a:a[2:].rjust(64,'0'); T={v[0]:k for k,v in P.TOKENS.items()}
sp='0x000000000022d473030f116ddee9f6b43ac78ba3'; X=pd.read_parquet(f'{P.ROOT17}/m3/work/p6_dung.parquet')
for s in('USDT','USDC','DAI'):
    n=0
    for o in X[X.token==T[s]].o.unique():
        a=rpc('eth_call',[{'to':T[s],'data':'0xdd62ed3e'+w(o)+w(sp)},'latest']).get('result')
        if a and int(a,16)>0:
            f=lambda v:rpc('eth_call',[{'from':o,'to':T[s],'data':'0x095ea7b3'+w(sp)+hex(v)[2:].rjust(64,'0')},'latest'])
            r5,r0=f(5),f(0); print(s,'open allowance; approve(5):','REVERTS '+r5['error']['message'][:60] if 'error' in r5 else 'accepted','| approve(0):','REVERTS' if 'error' in r0 else 'accepted'); n+=1
            if n==3: break
    r=rpc('eth_call',[{'to':T[s],'data':'0x7ecebe00'+w(sp)},'latest']); print(s,'nonces() (needed for permit):','missing' if 'error' in r or r.get('result') in('0x',None) else 'present')
