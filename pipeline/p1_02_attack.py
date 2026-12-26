"""Step 4. Prepare the event stream of every case and replay expiries against an attacker who withdraws just before the approval ends."""
import datetime as dt, json, sys
import numpy as np
import pandas as pd
import params as P
import p1_sim as sim
sys.stdout.reconfigure(encoding="utf-8")
sim._test()
W = f"{P.OUT}/work"
c = P.con(mem="14GB", threads=6)
q = lambda s: c.execute(s).fetchall()
END = dt.datetime(P.D_END.year, P.D_END.month, P.D_END.day, tzinfo=dt.timezone.utc).timestamp()
H, D = 3600.0, 86400.0
TAU = {"1h": H, "24h": D, "7d": 7 * D, "30d": 30 * D, "90d": 90 * D}
c.execute("CREATE MACRO a20(x) AS '0x' || right(x, 40)")
c.execute("""CREATE MACRO amt(d) AS CASE WHEN length(d) = 66 AND replace(substr(d, 3, 32), '0', '') = ''
             THEN ('0x' || substr(d, 35, 16))::UBIGINT::DOUBLE * 18446744073709551616.0 + ('0x' || substr(d, 51, 16))::UBIGINT::DOUBLE END""")
c.execute("CREATE TABLE tk AS SELECT * FROM (VALUES " + ",".join(f"('{k}','{v[0]}',{v[1]})" for k, v in P.TOKENS.items()) + ") t(token,sym,dec)")
px = json.load(open(P.PRICE))
pr = pd.DataFrame([(dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).date(), float(k[4])) for k in px], columns=["day", "eth"])
pr = pr[pr.day <= P.D1]; pr["day"] = pd.to_datetime(pr.day)
c.execute("CREATE TABLE px AS SELECT day::DATE AS day, eth FROM pr")

c.execute(f"""CREATE TABLE d AS SELECT token, src, S, txh, li, ord, epoch(ts) ts, amount, usd, duong, epoch(g_ts) g, epoch(a_ts) a, a_self, ep_self, ep
              FROM read_parquet('{W}/drains.parquet') WHERE usd IS NOT NULL AND g_ts::DATE <= DATE '{P.D_MAIN}'""")
TOT, NC = q("SELECT sum(usd), sum(usd) FILTER (WHERE duong = 'c') FROM d")[0]
c.execute("CREATE TABLE dd AS SELECT * FROM d WHERE duong <> 'c'")
c.execute("CREATE TABLE pr2 AS SELECT DISTINCT token, src FROM dd")
c.execute(f"CREATE TABLE tx AS SELECT DISTINCT ON (hash) hash, st FROM read_parquet('{P.OUT}/raw/tx/*.parquet')")
c.execute(f"""CREATE TABLE ev AS SELECT DISTINCT ON (transaction_hash, log_index) address token, topics[1] t0, a20(topics[2]) x, a20(topics[3]) y, data,
              transaction_hash txh, log_index li, block_number * 100000 + log_index ord, epoch(block_timestamp) ts, block_timestamp::DATE AS dy
              FROM read_parquet('{P.OUT}/raw/logs/*.parquet') WHERE len(topics) = 3 AND address IN (SELECT token FROM tk)""")
c.execute(f"""CREATE TABLE fl AS
  SELECT e.*, p.token pt, p.src, CASE WHEN e.y = p.src THEN 'in' ELSE 'out' END dir, amt(e.data) raw
  FROM ev e JOIN pr2 p ON p.token = e.token AND (p.src = e.x OR p.src = e.y) JOIN tx ON tx.hash = e.txh AND tx.st = 1
  WHERE e.t0 = '{P.T_TRANSFER}' AND e.x <> e.y""")
E = c.execute("""SELECT f.token, f.src, f.ord, f.ts, CASE WHEN dd.txh IS NOT NULL AND f.dir = 'out' THEN 'drain' ELSE f.dir END kind,
    f.raw / pow(10, tk.dec) amt, CASE WHEN tk.sym = 'WETH' THEN px.eth ELSE 1 END px, dd.a g, coalesce(dd.a_self, false) slf, dd.S
  FROM fl f JOIN tk USING (token) LEFT JOIN px ON px.day = f.dy LEFT JOIN dd ON dd.txh = f.txh AND dd.li = f.li AND dd.src = f.src
  ORDER BY f.token, f.src, f.ord""").df()
G = c.execute(f"""SELECT e.token, e.x src, e.y S, e.ts, replace(substr(e.data, 3), '0', '') <> '' pos, t.f = e.x slf
  FROM ev e JOIN (SELECT DISTINCT token, src, S FROM dd) k ON k.token = e.token AND k.src = e.x AND k.S = e.y
  JOIN (SELECT DISTINCT ON (hash) hash, f FROM read_parquet('{P.OUT}/raw/tx/*.parquet')) t ON t.hash = e.txh
  WHERE e.t0 = '{P.T_APPROVAL}' ORDER BY e.token, e.x, e.y, e.ord""").df()
gd = {}
for t, o, s, ts, pos, slf in G.itertuples(index=False):
    gd.setdefault((t, o), {}).setdefault(s, []).append((ts, bool(pos), bool(slf)))
rows = []
for (t, o), g in E.groupby(["token", "src"], sort=False):
    ev = [(r.ts, r.kind, r.amt, r.px, r.g if r.kind == "drain" else None, r.slf) for r in g.itertuples(index=False)]
    dr = g[g.kind == "drain"]
    if dr.empty:
        continue
    r = {"token": t, "src": o, "S": (dr.amt * dr.px).groupby(dr.S).sum().idxmax(), "obs": (dr.amt * dr.px).sum(), "b0": sim.b0_min(ev)}
    for n, tau in TAU.items():
        for enf in ("token", "hook"):
            sw = [x for s, gs in gd.get((t, o), {}).items() for x in sim.sweeps([(a, b and (enf == "token" or z)) for a, b, z in gs], tau, END)]
            r[f"tinh_{enf}_{n}"] = r["obs"] - sim.run(ev, [], tau, False, enf)[1]
            r[f"tn_{enf}_{n}"] = r["obs"] - sim.run(ev, sw, tau, True, enf)[1]
    rows.append(r)
R = pd.DataFrame(rows); R.to_parquet(f"{W}/p1_pairs.parquet")
out = {"tong_usd": TOT, "permit2_usd": NC, "tong_usd_mo_phong": float(R.obs.sum()), "so_cap": len(R), "so_spender": int(R.S.nunique()), "so_cap_b0_duong_pct": float(100 * (R.b0 > 0).mean())}

rng = np.random.default_rng(P.SEED)
cols = [k for k in R if k.startswith(("tinh_", "tn_"))]
A = R.groupby("S")[["obs"] + cols].sum(); M = A.to_numpy(); n = len(M)
B = np.array([(lambda s: 100 * s[1:] / s[0])(M[rng.integers(0, n, n)].sum(0)) for _ in range(1000)])
out["ttl_cuu_duoc_pct_[diem, 2.5, 97.5]"] = {k: [round(100 * R[k].sum() / TOT, 2), *np.round(np.percentile(B[:, i], [2.5, 97.5]) * R.obs.sum() / TOT, 2)] for i, k in enumerate(cols)}
out["phan_cap_lam_mat_them_pct"] = {k: round(100 * float((R[k] < -1).mean()), 2) for k in cols if k.startswith("tn_token")}
ns = {}
for lab, drop in (("bo_10_spender_lon", R.groupby("S").obs.sum().nlargest(10).index),):
    x = R[~R.S.isin(drop)]; ns[lab] = {k: round(100 * x[k].sum() / x.obs.sum(), 2) for k in cols if "tn_token" in k}
out["do_nhay"] = ns
v = R[R.obs > 0]
out["moi_nan_nhan_1_phieu_tn_token_pct"] = {n_: round(100 * float((v[f"tn_token_{n_}"] / v.obs).clip(-1, 1).mean()), 2) for n_ in TAU}

c.execute(f"CREATE TABLE bl AS SELECT * FROM read_parquet('{P.OUT}/sets/bl.parquet')")
c.register("Gdf", G)
c.execute("CREATE TABLE rv AS SELECT token, src, S, ts FROM Gdf WHERE NOT pos")
gc = {}
for n_, s in {"5p": 300, "1h": H, "24h": D, "72h": 3 * D}.items():
    a, b, u = q(f"""SELECT sum(usd) FILTER (WHERE r), sum(usd) FILTER (WHERE b), sum(usd) FILTER (WHERE r OR b) FROM (
      SELECT d.usd, EXISTS (SELECT 1 FROM rv WHERE rv.token = d.token AND rv.src = d.src AND rv.S = d.S AND rv.ts > d.g AND rv.ts <= d.g + {s}) r,
        l.first_seen <> DATE '2023-12-02' AND l.first_seen > to_timestamp(d.g)::TIMESTAMP::DATE AND epoch(l.first_seen::TIMESTAMP) <= d.g + {s} b
      FROM dd d JOIN bl l ON l.address = d.S)""")[0]
    gc[n_] = {"chu_vi_thu_hoi_pct": round(100 * (a or 0) / TOT, 2), "len_danh_sach_pct": round(100 * (b or 0) / TOT, 2), "hop_pct": round(100 * (u or 0) / TOT, 2)}
out["giu_cham_gia_tri_co_thong_tin_moi"] = gc

c.execute(f"CREATE TABLE ctr AS SELECT * FROM read_parquet('{P.OUT}/sets/contracts_bl.parquet')")
c.execute(f"CREATE TABLE bfo AS SELECT * FROM read_parquet('{W}/bl_first_owner.parquet')")
c.execute("""CREATE TABLE gk AS SELECT k.S, k.g, count(f.owner) np FROM (SELECT DISTINCT S, g FROM d) k LEFT JOIN bfo f ON f.spender = k.S AND epoch(f.ts) < k.g GROUP BY ALL""")
c.execute("""CREATE TABLE al AS SELECT d.*, l.first_seen <> DATE '2023-12-02' AND l.first_seen < to_timestamp(d.g)::TIMESTAMP::DATE r1,
   (k.created IS NULL OR epoch(k.created) > d.g) r2, gk.np < 100 r3 FROM d JOIN bl l ON l.address = d.S LEFT JOIN ctr k ON k.address = d.S JOIN gk ON gk.S = d.S AND gk.g = d.g""")
c.execute(f"COPY al TO '{W}/p1_drains.parquet' (FORMAT PARQUET)")
RU = {"R1": "r1", "R2": "r2", "R3": "r3", "R1|R2": "(r1 OR r2)", "R2|R3": "(r2 OR r3)", "R1|R3": "(r1 OR r3)"}
burn = dt.datetime(P.D_BURN.year, P.D_BURN.month, P.D_BURN.day, tzinfo=dt.timezone.utc).timestamp()
out["canh_bao_phu_[%usd, %usd tu 01/09, %nan nhan]"] = {k: q(f"""SELECT round(100 * sum(usd) FILTER (WHERE {e}) / sum(usd), 2),
   round(100 * sum(usd) FILTER (WHERE {e} AND g >= {burn}) / sum(usd) FILTER (WHERE g >= {burn}), 2), round(100.0 * count(DISTINCT src) FILTER (WHERE {e}) / count(DISTINCT src), 2) FROM al""")[0] for k, e in RU.items()}
out["theo_thang_cap_quyen_[thang, usd, %R2, %R1, %R3]"] = q("""SELECT strftime(to_timestamp(g)::TIMESTAMP, '%Y-%m') m, round(sum(usd)), round(100 * sum(usd) FILTER (WHERE r2) / sum(usd), 1),
   round(100 * sum(usd) FILTER (WHERE r1) / sum(usd), 1), round(100 * sum(usd) FILTER (WHERE r3) / sum(usd), 1) FROM al GROUP BY 1 ORDER BY 1""")
json.dump(out, open(f"{P.RES}/p1_02_attack.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)
print(json.dumps(out, ensure_ascii=False, indent=1, default=float))
