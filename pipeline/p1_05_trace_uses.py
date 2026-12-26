"""Helpers that read execution traces (used by p6_kiem_dung.py)."""
import json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import params as P
sys.stdout.reconfigure(encoding="utf-8")
U = ["https://eth.drpc.org", "https://eth-mainnet.public.blastapi.io"]
def rpc(u, m, p):
    b = json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(u, b, {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}), timeout=25))
c = P.con(mem="2GB", threads=2)
S = c.execute(f"""SELECT txh, token, owner, spender, ts FROM read_parquet('{P.OUT}/work/p1_ben_uses.parquet')
  WHERE txh NOT IN (SELECT ex_txh FROM read_parquet('{P.OUT}/work/benign_grants.parquet') WHERE ex_txh IS NOT NULL) ORDER BY md5(txh || 'p1') LIMIT 50""").fetchall()
def walk(n, out):
    out.append((n.get("from", ""), n.get("to", ""), n.get("input", ""))); [walk(k, out) for k in n.get("calls", [])]
def one(r):
    h, tok, o, s, ts = r; err = ""
    for k in range(8):
        u = U[k % 2]
        try:
            if k % 4 < 2:
                z = rpc(u, "trace_transaction", [h]); L = [(a["action"].get("from", ""), a["action"].get("to", ""), a["action"].get("input", "")) for a in z["result"]]
            else:
                z = rpc(u, "debug_traceTransaction", [h, {"tracer": "callTracer"}]); L = []; walk(z["result"], L)
            hit = [f for f, t, i in L if t == tok and i[:10] == "0x23b872dd" and i[34:74] == o[2:]]
            v = "dung" if s in hit else ("permit2" if P.PERMIT2 in hit else ("spender_khac" if hit else "khong_transferFrom"))
            return h, v
        except Exception as e: err = str(z.get("error", e))[:100] if "z" in dir() else str(e)[:100]; time.sleep(1 + k / 2)
    return h, "loi:" + err
with ThreadPoolExecutor(3) as ex: Z = list(ex.map(one, S))
from collections import Counter
C = Counter(v for _, v in Z); print(C)
json.dump({"n": 50, "dem": C, "ca": Z}, open(f"{P.RES}/p1_05_trace_uses.json", "w"), indent=1)
