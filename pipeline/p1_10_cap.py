"""Design fixed before Period 2: balance cap against expiry. Also provides helpers for the later steps. Run with the argument attack or benign (benign queries historical balances)."""
import json, sys, os
import params as P
out = f"{P.RES}/p1_10_cap_{sys.argv[1]}.json"
if sys.argv[1] == "attack":
    exec(open("p1_09_continuous.py", encoding="utf-8").read().split("tot = {n: 0.0")[0])
    def capsim(ev, chains, tau, greedy):
        marks = sorted((a, s, pos) for s, gs in chains.items() for a, pos, _ in gs)
        cf = sim.b0_min(ev); loss = 0.0; j = 0; px = ev[0][3]; rem = {}
        def ok(s, t): return rem[s][0] > 0 and t - rem[s][1] <= tau
        for ts, kind, amt, p, S in ev:
            while j < len(marks) and marks[j][0] <= ts:
                a, s, pos = marks[j]; j += 1
                rem[s] = [cf if pos else 0.0, a]
                if pos and greedy: loss += cf * px; rem[s][0] = 0.0; cf = 0.0
            px = p
            if kind == "in": cf += amt
            elif kind == "out": cf -= min(cf, amt)
            elif S in rem and ok(S, ts):
                x = min(cf, amt, rem[S][0]); loss += x * p; cf -= x; rem[S][0] -= x
        if greedy:
            for a, s, pos in marks[j:]:
                if pos: loss += cf * px; cf = 0.0
        return loss
    def strong2(ev, chains, tau):
        marks = sorted(a for gs in chains.values() for a, pos, _ in gs if pos); cf = sim.b0_min(ev); loss = 0.0; j = 0; px = ev[0][3]
        for ts, kind, amt, p, S in ev:
            while j < len(marks) and marks[j] <= ts: loss += cf * px; cf = 0.0; j += 1
            px = p; al = any(live(g, tau, ts) for g in chains.values())
            if kind == "in":
                cf += amt
                if al: loss += cf * p; cf = 0.0
            elif kind == "out": cf -= min(cf, amt)
            elif al: x = min(cf, amt); loss += x * p; cf -= x
        return loss + (cf * px if j < len(marks) else 0.0)
    T_ = {"A": [(0, True, True)]}
    e1 = [(0, "drain", 100, 1, "A"), (9 * D, "in", 50, 1, None), (9 * D + 1, "drain", 50, 1, "A")]
    assert capsim(e1, T_, 1e18, True) == 100 and capsim(e1, T_, 1e18, False) == 100
    assert strong2(e1, T_, 7 * D) == 100 and strong2(e1, T_, 30 * D) == 150
    assert capsim([(0, "in", 80, 1, None)], {"A": [(5, True, True)]}, 1e18, True) == 80
    rows = []
    for (t, o), g in E.groupby(["token", "src"], sort=False):
        dr = g[g.kind == "drain"]
        if dr.empty: continue
        ev = [(r.ts, r.kind, r.amt, r.px, r.S) for r in g.itertuples(index=False)]; ch = gd.get((t, o), {})
        rows.append({"S": (dr.amt * dr.px).groupby(dr.S).sum().idxmax(), "obs": (dr.amt * dr.px).sum(), "cap_vet": capsim(ev, ch, 1e18, True),
                     "cap_that": capsim(ev, ch, 1e18, False), **{f"ttl{n}_vet": strong2(ev, ch, TAU[n]) for n in ("1h", "24h", "7d", "30d")}, "cap_ttl7_that": capsim(ev, ch, TAU["7d"], False)})
    R = pd.DataFrame(rows); cols = [x for x in R if x not in ("S", "obs")]
    for x in cols: R[x] = R.obs - R[x]
    M = R.groupby("S")[["obs"] + cols].sum().to_numpy(); n = len(M); rng = np.random.default_rng(P.SEED)
    B = np.array([(lambda s: 100 * s[1:] / s[0])(M[rng.integers(0, n, n)].sum(0)) for _ in range(1000)]) * R.obs.sum() / TOT
    top = R.groupby("S").obs.sum().nlargest(10).index; y = R[~R.S.isin(top)]
    ctr = pd.read_parquet(f"{W}/p1_drains.parquet"); cs = set(ctr[~ctr.r2].S); z = R[R.S.isin(cs)]
    r = {x: {"cuu_pct_[diem,2.5,97.5]": [round(100 * R[x].sum() / TOT, 2), *np.round(np.percentile(B[:, i], [2.5, 97.5]), 2)], "bo_top10": round(100 * y[x].sum() / y.obs.sum(), 2),
         "spender_hop_dong": round(100 * z[x].sum() / z.obs.sum(), 2), "moi_nan_nhan_1_phieu": round(100 * float((R[x] / R.obs).clip(-1, 1).mean()), 2)} for i, x in enumerate(cols)}
    r["n_cap"] = len(R)
    d_ = B[:, cols.index("cap_vet")] - B[:, cols.index("ttl7d_vet")]
    r["H3_hieu_so_cap_tru_ttl7d_[diem,2.5,97.5]"] = [round(100 * (R.cap_vet.sum() - R.ttl7d_vet.sum()) / TOT, 2), *np.round(np.percentile(d_, [2.5, 97.5]), 2)]
else:
    import time, urllib.request, threading
    from concurrent.futures import ThreadPoolExecutor
    import numpy as np, params as P

    src = open("p1_03_benign.py", encoding="utf-8").read().split("A = c.execute(")[0]; exec(src)
    U = ["https://eth.drpc.org", "https://eth-mainnet.public.blastapi.io"]
    c.execute("""CREATE MACRO amt(d) AS CASE WHEN length(d) >= 66 THEN ('0x' || substr(d, 3, 16))::UBIGINT::DOUBLE * pow(2::DOUBLE, 192) + ('0x' || substr(d, 19, 16))::UBIGINT::DOUBLE * pow(2::DOUBLE, 128)
        + ('0x' || substr(d, 35, 16))::UBIGINT::DOUBLE * pow(2::DOUBLE, 64) + ('0x' || substr(d, 51, 16))::UBIGINT::DOUBLE END""")
    c.execute(f"CREATE TABLE dt AS SELECT DISTINCT ON (transaction_hash, log_index) transaction_hash txh, log_index li, amt(data) am FROM read_parquet('{P.OUT}/raw/logs/*.parquet') WHERE len(topics) = 3 AND topics[1] IN ('{P.T_APPROVAL}', '{P.T_TRANSFER}') AND transaction_hash IN (SELECT txh FROM e)")
    rows = c.execute(f"""SELECT e.token, e.o, e.ts, e.ord // 100000 bn, e.y, e.pos, (x.f = e.o AND x.t = e.token AND x.sel IN ('0x095ea7b3', '0x39509351')) that, x.f, x.t, e.txh, e.t0 = '{P.T_TRANSFER}' tr, dt.am
       FROM e JOIN tx x ON x.hash = e.txh AND x.st = 1 JOIN dt ON dt.txh = e.txh AND dt.li = e.li WHERE e.o <> e.y ORDER BY e.token, e.o, e.ord""").fetchall()
    ch = {}; own = {}
    for token, o, ts, bn, y, pos, that, f, t, txh, tr, am in rows:
        st = own.setdefault((token, o), {"op": {}, "seen": set()}); op = st["op"]
        if not tr:
            if not pos: op.pop(y, None)
            elif that:
                op[y] = {"ts": ts, "bn": bn, "app": am, "uses": [], "ok": G0 <= ts < G1 and y not in BLs} if (BLs := globals().setdefault("BLs", {r[0] for r in q("SELECT address FROM bl")})) is not None else None
                if op[y]["ok"]: ch.setdefault(o, []).append((token, op[y]))
        elif t != token and txh not in st["seen"]:
            S = [s for s in op if s in (t, f, y)]
            if S:
                st["seen"].add(txh)
                if op[S[0]]["ok"]: op[S[0]]["uses"].append((bn, am, txh, ts, f == o))

    tot = {}
    for token, o, ts, bn, y, pos, that, f, t, txh, tr, am in rows:
        if tr: tot[(txh, token, o)] = tot.get((txh, token, o), 0.0) + am
    act = {o: [(tk, g) for tk, g in v if g["uses"]] for o, v in ch.items()}; act = {o: v for o, v in act.items() if v}
    A_u = sum(len(g["uses"]) for v in act.values() for _, g in v); A_g = sum(len(v) for v in act.values())
    unl = [g["app"] for v in ch.values() for _, g in v]
    r = {"chu_vi_co_dung": len(act), "lan_dung": A_u, "quyen_co_dung": A_g,
         "han_muc_dung_bang_lan_dung_dau: cap lai them/100 lan dung": round(100 * (A_u - A_g) / A_u, 2),
         "lan_cap_vo_han_pct (>=2^95)": round(100 * float(np.mean([a >= 2.0 ** 95 for a in unl])), 2)}
    def ttl7(o):
        k = 0
        for _, g in act[o]:
            clk = g["ts"]
            for *_x, ts, slf in g["uses"]:
                if ts - clk > 7 * D: k += 1; clk = ts
                elif slf: clk = ts
        return k
    r["het_han_7_ngay_idle_toan_mau: cap lai them/100 lan dung"] = round(100 * sum(map(ttl7, act)) / A_u, 2)
    rng = np.random.default_rng(P.SEED); keys = sorted(act); smp = [keys[i] for i in rng.choice(len(keys), 400, replace=False)]
    cache = {}
    def bal(tk, o, bn):
        k = (tk, o, bn)
        if k in cache: return cache[k]
        for i in range(8):
            try:
                b = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call", "params": [{"to": tk, "data": "0x70a08231" + "0" * 24 + o[2:]}, hex(bn)]}).encode()
                x = json.load(urllib.request.urlopen(urllib.request.Request(U[i % 2], b, {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}), timeout=12))["result"]
                cache[k] = float(int(x, 16)); return cache[k]
            except Exception: time.sleep(.4 + i / 2)
        return None
    def one(o):
        n = re = miss = 0; rf = 0
        for tk, g in act[o]:
            cap = None
            for i, (bn, am, txh) in enumerate(x[:3] for x in g["uses"]):
                am = tot[(txh, tk, o)]; n += 1
                if i == 0:
                    v = [bal(tk, o, g["bn"] - 1), bal(tk, o, g["bn"])]
                    if None in v: miss += len(g["uses"]); break
                    cap = max(v)
                if am > cap * (1 + 1e-9):
                    re += 1; rf += i == 0
                    v = [bal(tk, o, bn - 1), am]
                    if v[0] is None: miss += len(g["uses"]) - i; break
                    cap = max(v)
                cap -= am
        return n, re, rf, miss
    t0 = time.time()
    with ThreadPoolExecutor(14) as ex: X = np.array(list(ex.map(one, smp)), float)
    Z = np.array([[ttl7(o)] for o in smp], float); XZ = np.hstack([X, Z])
    dd_ = [(lambda s: 100 * (s[1] - s[4]) / s[0])(XZ[rng.integers(0, 400, 400)].sum(0)) for _ in range(1000)]
    r |= {"cung_mau_400_vi_het_han_7_ngay": round(100 * Z.sum() / X[:, 0].sum(), 2), "H4_hieu_so_[diem,2.5,97.5]": [round(100 * (X[:, 1].sum() - Z.sum()) / X[:, 0].sum(), 2), *np.round(np.percentile(dd_, [2.5, 97.5]), 2)]}
    B = [(lambda s: 100 * s[1] / s[0])(X[rng.integers(0, 400, 400)].sum(0)) for _ in range(1000)]
    r |= {"mau_chu_vi": 400, "mau_lan_dung": int(X[:, 0].sum()), "rpc_that_bai_lan_dung": int(X[:, 3].sum()), "han_muc_bang_so_du: cap lai them/100 lan dung [diem,2.5,97.5]": [round(100 * X[:, 1].sum() / X[:, 0].sum(), 2), *np.round(np.percentile(B, [2.5, 97.5]), 2)],
          "trong_do_ngay_lan_dung_dau": round(100 * X[:, 2].sum() / X[:, 0].sum(), 2), "vi_bi_gian_doan_pct": round(100 * float((X[:, 1] > 0).mean()), 2), "giay_rpc": round(time.time() - t0), "so_goi_rpc": len(cache)}
json.dump(r, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float); print(json.dumps(r, ensure_ascii=False, indent=1, default=float))
