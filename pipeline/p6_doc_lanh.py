"""Step 7. Legitimate uses with the balance before each use and at each approval."""
import json,textwrap,sys
sys.argv=['x','benign']; s=textwrap.dedent(open('p1_10_cap.py',encoding='utf-8').read().split('\nelse:\n')[1].split('    cache = {}')[0]).replace('exec(src)','exec(src,globals())'); exec(s)
import pandas as pd, rpc_lo
ss=set(smp); R=[]; gi=0
for o,v in act.items():
    for tk,g in v:
        gi+=1
        for i,(bn,am,txh,ts,slf) in enumerate(g['uses']): R.append((o,o in ss,tk,gi,g['ts'],g['bn'],i,bn,ts,slf,tot[(txh,tk,o)]))
R=pd.DataFrame(R,columns=['o','mau400','token','g','a','abn','i','bn','ts','slf','am'])
K=[(t,o,int(b)) for t,o,b in zip(R.token,R.o,R.bn-1)]
Z=R[R.i==0]; K+=[(t,o,int(b)+d) for t,o,b in zip(Z.token,Z.o,Z.abn) for d in(-1,0)]
print(P.KY,'so lan dung',len(R),'so doc',len(set(K)),flush=True)
C=rpc_lo.doc(K,f'{W}/p6_sodu.parquet'); f=lambda t,o,b:C.get((t,o,int(b)),float('nan'))
R['b_truoc']=[f(t,o,b-1) for t,o,b in zip(R.token,R.o,R.bn)]
R['b_cap']=[np.fmax(f(t,o,b-1),f(t,o,b)) if i==0 else np.nan for t,o,b,i in zip(R.token,R.o,R.abn,R.i)]
R.to_parquet(f'{W}/p6_dung.parquet'); print('xong',R.b_truoc.isna().sum(),R[R.i==0].b_cap.isna().sum())
