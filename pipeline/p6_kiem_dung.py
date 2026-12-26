"""Check. 100 random legitimate uses per period against their execution traces."""
import json,textwrap,sys
sys.argv=['x','benign']; s=textwrap.dedent(open('p1_10_cap.py',encoding='utf-8').read().split('\nelse:\n')[1].split('    cache = {}')[0]).replace('exec(src)','exec(src,globals())')
a='if op[S[0]]["ok"]: op[S[0]]["uses"].append((bn, am, txh, ts, f == o))'; assert s.count(a)==1; s=s.replace(a,a+'; UL.append((txh,token,o,S[0]))'); UL=[]; exec(s)
import hashlib,time
from collections import Counter
UL=sorted(set(UL),key=lambda x:hashlib.md5(''.join(x).encode()).hexdigest())[:100]
src=open('p1_05_trace_uses.py',encoding='utf-8').read(); exec(src[src.index('U = ['):src.index('c = P.con')]); exec(src[src.index('def walk'):src.index('with ThreadPool')])
with ThreadPoolExecutor(3) as ex: Z=list(ex.map(one,[(*u,0) for u in UL]))
C=Counter(v for _,v in Z); print(P.KY,C); json.dump({'n':len(Z),'dem':C,'ca':Z,'mau':UL},open(f'{P.RES}/p6_kiem_dung.json','w'),indent=1)
