"""Step 5. Legitimate wallets: approvals, uses and the cost of expiries."""
import datetime as dt, json, os, sys
import numpy as np
import params as P
sys.stdout.reconfigure(encoding="utf-8")
W = f"{P.OUT}/work"; H, D = 3600.0, 86400.0
c = P.con(mem="12GB", threads=6); q = lambda s: c.execute(s).fetchall()
u = lambda y, m, d: dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp()
_m = P.D_MAIN + dt.timedelta(days=1)
G0, G1 = u(P.D_BURN.year, P.D_BURN.month, P.D_BURN.day), u(_m.year, _m.month, _m.day)
c.execute("CREATE MACRO a20(x) AS '0x' || right(x, 40)")
c.execute(f"CREATE TABLE ben AS SELECT address FROM read_parquet('{P.OUT}/sets/ben.parquet')")
c.execute(f"CREATE TABLE bl AS SELECT address FROM read_parquet('{P.OUT}/sets/bl.parquet')")
c.execute(f"""CREATE TABLE e AS SELECT DISTINCT ON (transaction_hash, log_index) address token, topics[1] t0, a20(topics[2]) o, a20(topics[3]) y,
   replace(substr(data, 3), '0', '') <> '' pos, transaction_hash txh, log_index li, block_number * 100000 + log_index ord, epoch(block_timestamp) ts
   FROM read_parquet('{P.OUT}/raw/logs/*.parquet') WHERE len(topics) = 3 AND topics[1] IN ('{P.T_APPROVAL}', '{P.T_TRANSFER}')
   AND address <> '{P.PERMIT2}' AND a20(topics[2]) IN (SELECT address FROM ben)""")
c.execute(f"CREATE TABLE tx AS SELECT DISTINCT ON (hash) hash, f, t, sel, st, gas, gp FROM read_parquet('{P.OUT}/raw/tx/*.parquet') WHERE hash IN (SELECT txh FROM e)")
BL = {r[0] for r in q("SELECT address FROM bl")}
A = c.execute(f"""SELECT e.token, e.o, e.ord, e.ts, e.y, e.pos, (x.f = e.o AND x.t = e.token AND x.sel IN ('0x095ea7b3', '0x39509351')) that, x.f, x.t, e.txh,
   e.t0 = '{P.T_TRANSFER}' tr FROM e JOIN tx x ON x.hash = e.txh AND x.st = 1 WHERE e.o <> e.y ORDER BY e.token, e.o, e.ord""")
TAU = {"1h": H, "24h": D, "7d": 7 * D, "30d": 30 * D, "90d": 90 * D}
KEY = [(m, v, n) for m in ("co_dinh", "idle") for v in ("chinh", "xau") for n in TAU]
cnt = {k: 0 for k in KEY}; hit = {k: set() for k in KEY}
st_ = dict(truc_tiep=0, mot_quyen=0, mo_ho=0, khong_thay_quyen=0); relay = 0
grants, ext, own_use = [], [], {}
def flush(evs):
    global relay
    op, clk = {}, {}
    seen_tx = set()
    for token, o, od, ts, y, pos, that, f, t, txh, tr in evs:
        if not tr:
            if pos:
                if that:
                    g = None
                    if G0 <= ts < G1 and y not in BL:
                        g = [token, o, y, ts, None, None, txh]; grants.append(g)
                    op[y] = g
                    for k in KEY: clk[(y, k)] = ts
            else:
                op.pop(y, None)
            continue
        if t == token or (txh, token) in seen_tx:
            continue
        d = [s for s in op if s in (t, f, y)]
        cand = [s for s in op if s != P.PERMIT2]
        if d: S, how = d[:1], "truc_tiep"
        elif len(cand) == 1: S, how = cand, "mot_quyen"
        elif len(cand) > 1: S, how = cand, "mo_ho"
        else: S, how = [], "khong_thay_quyen"
        inw = [s for s in S if op[s] is not None]
        if S and not inw: continue
        seen_tx.add((txh, token)); st_[how] += 1
        if not S: continue
        if how == "mot_quyen": ext.append((token, o, S[0], txh, od, ts))
        g = op[inw[0]]
        if how == "mot_quyen" and g[5] is None: g[5] = ts
        if how == "truc_tiep":
            own_use[o] = own_use.get(o, 0) + 1
            relay += f != o
            if g[4] is None: g[4] = ts
            if g[5] is None: g[5] = ts
        for k in KEY:
            m, v, n = k
            if how != "truc_tiep" and v == "chinh": continue
            if how == "mo_ho":
                s = min(inw, key=lambda z: clk[(z, k)])
            else: s = S[0]
            if ts - clk[(s, k)] > TAU[n]:
                cnt[k] += 1; hit[k].add(o); clk[(s, k)] = ts
            elif m == "idle" and f == o: clk[(s, k)] = ts
cur, buf = None, []
while True:
    rows = A.fetchmany(200000)
    if not rows: break
    for r in rows:
        if r[:2] != cur:
            if buf: flush(buf)
            cur, buf = r[:2], []
        buf.append(r)
if buf: flush(buf)
nu = st_["truc_tiep"]; nuw = nu + st_["mot_quyen"] + st_["mo_ho"]; no = len(own_use)
R = {"lan_dung": st_, "vi_co_dung": no, "lan_dung_khong_do_chu_vi_gui_pct": round(100 * relay / nu, 2),
     "cap_lai_them_tren_100_lan_dung": {f"{m}_{v}_{n}": round(100 * cnt[(m, v, n)] / (nu if v == "chinh" else nuw), 2) for m, v, n in KEY},
     "vi_bi_gian_doan_pct": {f"{m}_{v}_{n}": round(100 * len(hit[(m, v, n)]) / no, 2) for m, v, n in KEY}}
import pandas as pd
g = pd.DataFrame(grants, columns=["token", "owner", "spender", "ts", "use", "use2", "txh"]); c.register("gdf", g)
pd.DataFrame(ext, columns=["token", "owner", "spender", "txh", "ord", "ts"]).to_parquet(f"{W}/p1_ben_uses.parquet")
R["lan_cap_that"] = [len(g), int(g.owner.nunique()), int(g.spender.nunique())]
dl = g.use - g.ts; dl2 = g.use2 - g.ts
R["dung_trong_pct_can_tren"] = {n: round(100 * float((dl2 <= s).mean()), 2) for n, s in {"1h": H, "24h": D}.items()}
R["dung_trong_pct_moi_lan_cap"] = {n: round(100 * float((dl <= s).mean()), 2) for n, s in {"5p": 300, "1h": H, "24h": D, "72h": 3 * D}.items()} | {"co_dung": round(100 * float(dl.notna().mean()), 2)}
c.execute(f"CREATE TABLE t100 AS SELECT spender, epoch(t100) t100 FROM read_parquet('{W}/spender_t100.parquet')")
pc = f"{P.OUT}/sets/contracts_ben.parquet"
if os.path.exists(pc):
    c.execute(f"CREATE TABLE ct AS SELECT address, epoch(created) cr FROM read_parquet('{pc}')")
    c.execute("""CREATE TABLE ga AS SELECT g.*, (ct.cr IS NULL OR ct.cr > g.ts) r2, (h.t100 IS NULL OR g.ts <= h.t100) r3 FROM gdf g LEFT JOIN ct ON ct.address = g.spender LEFT JOIN t100 h ON h.spender = g.spender""")
    R["canh_bao_nham_pct_[lan cap, vi]"] = {n: q(f"SELECT round(100 * avg(({x})::INT), 3), round(100.0 * count(DISTINCT owner) FILTER (WHERE {x}) / count(DISTINCT owner), 3) FROM ga")[0]
        for n, x in {"R2": "r2", "R3": "r3", "R2|R3": "r2 OR r3"}.items()}
    R["R2_top_spender"] = q("SELECT spender, count(*), count(DISTINCT owner), count(use) FROM ga WHERE r2 GROUP BY 1 ORDER BY 2 DESC LIMIT 15")
    R["giu_cham_chi_R2|R3_dung_trong_pct"] = {n: q(f"SELECT round(100 * avg((coalesce(use - ts <= {s}, false) AND (r2 OR r3))::INT), 3) FROM ga")[0][0] for n, s in {"1h": H, "24h": D}.items()}
    c.execute(f"COPY ga TO '{W}/p1_ben_grants.parquet' (FORMAT PARQUET)")
px = [float(k[4]) for k in json.load(open(P.PRICE)) if G0 <= k[0] / 1000 < G1]
R["gas_cap_lai_usd_[trung vi, p90]_gia_ETH_trung_binh"] = q(f"SELECT round(median(gas * gp / 1e18) * {np.mean(px)}, 2), round(quantile_cont(gas * gp / 1e18, .9) * {np.mean(px)}, 2) FROM tx JOIN gdf ON gdf.txh = tx.hash")[0]
json.dump(R, open(f"{P.RES}/p1_03_benign.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
print(json.dumps(R, ensure_ascii=False, indent=1, default=float))
