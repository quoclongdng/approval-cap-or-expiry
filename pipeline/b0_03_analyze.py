"""Step 3. Link approvals to withdrawals, classify the approval channel, and value the withdrawals. Run with: python b0_03_analyze.py run"""
import datetime as dt
import glob
import json
import os
import sys

import params as P

W = f"{P.OUT}/work"
os.makedirs(W, exist_ok=True)
os.makedirs(P.RES, exist_ok=True)
CENS = "DATE '2023-12-02'"


def q(c, s):
    return c.execute(s).fetchall()


def prep():
    c = P.con(mem="12GB", threads=6)
    fl = P.files12(P.APPR12)
    flp = [f"{P.APPR12}/date={(dt.date(2022, 6, 1) + dt.timedelta(i)).isoformat()}.parquet" for i in range((P.D_END - dt.date(2022, 6, 1)).days)]

    c.execute(f"""CREATE TABLE fo AS SELECT lower(spender) spender, lower(owner) owner, min(block_timestamp) ts
                  FROM read_parquet({fl}) GROUP BY 1, 2""")
    c.execute(f"""COPY (SELECT spender, count(*) n_granters_period, min(ts) t_first,
                         max(CASE WHEN rk = 100 THEN ts END) t100
                  FROM (SELECT *, row_number() OVER (PARTITION BY spender ORDER BY ts) rk FROM fo) GROUP BY 1)
                  TO '{W}/spender_t100.parquet' (FORMAT PARQUET)""")
    print("spender_t100:", q(c, f"SELECT count(*), count(t100) FROM '{W}/spender_t100.parquet'"))

    c.execute(f"""COPY (SELECT fo.* FROM fo JOIN read_parquet('{P.OUT}/sets/bl.parquet') b ON fo.spender = b.address)
                  TO '{W}/bl_first_owner.parquet' (FORMAT PARQUET)""")

    c.execute(f"""COPY (SELECT token_address token, lower(owner) owner, min(block_timestamp) ts
                  FROM read_parquet({flp}) WHERE lower(spender) = '{P.PERMIT2}' AND topic0 = '{P.T_APPROVAL}' GROUP BY 1, 2)
                  TO '{W}/permit2_first_approval.parquet' (FORMAT PARQUET)""")

    fa = P.files12(P.ACT12)
    c.execute(f"""COPY (SELECT a.address, min(a.t_min) t_first FROM read_parquet({fa}) a
                  JOIN read_parquet('{P.OUT}/sets/bl.parquet') b ON a.address = b.address GROUP BY 1)
                  TO '{W}/bl_first_activity.parquet' (FORMAT PARQUET)""")
    print("prep xong")


def load(c):
    lf = sorted(glob.glob(f"{P.OUT}/raw/logs/date=*.parquet"))
    tf = sorted(glob.glob(f"{P.OUT}/raw/tx/date=*.parquet"))
    last = max(os.path.basename(x)[5:15] for x in lf)
    assert last <= P.D1.isoformat(), "co file sau ky kham pha"
    c.execute(f"CREATE TABLE bl AS SELECT * FROM read_parquet('{P.OUT}/sets/bl.parquet')")
    c.execute(f"CREATE TABLE ben AS SELECT * FROM read_parquet('{P.OUT}/sets/ben.parquet')")
    c.execute(f"CREATE TABLE vset AS SELECT * FROM read_parquet('{P.OUT}/sets/v.parquet')")
    c.execute("CREATE MACRO a20(x) AS '0x' || right(x, 40)")
    c.execute("CREATE MACRO pos(d) AS replace(substr(d, 3), '0', '') <> ''")
    c.execute("""CREATE MACRO amt(d) AS CASE WHEN length(d) = 66 AND replace(substr(d, 3, 32), '0', '') = ''
                 THEN ('0x' || substr(d, 35, 16))::UBIGINT::DOUBLE * 18446744073709551616.0 + ('0x' || substr(d, 51, 16))::UBIGINT::DOUBLE END""")
    c.execute(f"""CREATE TABLE tx AS SELECT DISTINCT ON (hash) hash, f, t, sel, st, bn, ti, ts FROM read_parquet({tf})""")
    c.execute(f"""CREATE TABLE ev AS SELECT DISTINCT ON (transaction_hash, log_index)
                    address token, topics[1] t0, len(topics) ntop, a20(topics[2]) a, a20(topics[3]) b, data,
                    transaction_hash txh, block_number bn, log_index li, block_timestamp ts,
                    block_number * 100000 + log_index ord
                  FROM read_parquet({lf})""")
    return len(lf), last


def run():
    c = P.con(mem="14GB", threads=6)
    nday, last = load(c)
    R = {"so_ngay_da_trich": nday, "ngay_cuoi": last, "chay_luc": dt.datetime.now().isoformat(timespec="seconds")}
    tok = ", ".join(f"('{k}', '{v[0]}', {v[1]})" for k, v in P.TOKENS.items())
    c.execute(f"CREATE TABLE tk AS SELECT * FROM (VALUES {tok}) t(token, sym, dec)")
    px = json.load(open(P.PRICE))
    c.execute("CREATE TABLE px(day DATE, eth DOUBLE)")
    c.executemany("INSERT INTO px VALUES (?, ?)", [(dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).date(), float(k[4])) for k in px
                                                    if dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).date() <= P.D1])


    c.execute(f"""CREATE TABLE ap AS
      SELECT e.token, e.a owner, e.b spender, e.txh, e.bn, e.li, e.ord, e.ts,
             CASE WHEN e.t0 = '{P.T_APPROVAL}' AND e.ntop = 3 THEN 'erc20'
                  WHEN e.t0 = '{P.T_APPROVAL}' AND e.ntop = 4 THEN 'erc721_id' ELSE 'all' END kind,
             CASE WHEN e.t0 = '{P.T_APPROVAL}' AND e.ntop = 4 THEN e.b <> '0x0000000000000000000000000000000000000000'
                  ELSE pos(e.data) END is_pos,
             x.f = e.a self_sent, x.f txf, x.t txt, x.sel
      FROM ev e LEFT JOIN tx x ON x.hash = e.txh
      WHERE e.t0 IN ('{P.T_APPROVAL}', '{P.T_APPROVAL_ALL}') AND e.token <> '{P.PERMIT2}'""")

    c.execute("""CREATE TABLE apx AS
      SELECT *, sum(CASE WHEN is_pos AND NOT coalesce(prev_pos, false) THEN 1 ELSE 0 END)
                  OVER (PARTITION BY token, owner, spender, kind ORDER BY ord) ep
      FROM (SELECT *, lag(is_pos) OVER (PARTITION BY token, owner, spender, kind ORDER BY ord) prev_pos FROM ap WHERE kind <> 'erc721_id')""")
    c.execute("""CREATE TABLE eps AS
      SELECT token, owner, spender, kind, ep, min(ord) ep_ord, min(ts) ep_ts, arg_min(self_sent, ord) ep_self, arg_min(txh, ord) ep_txh
      FROM apx WHERE is_pos GROUP BY ALL""")


    c.execute("CREATE TABLE gbl AS SELECT a.* FROM ap a JOIN bl ON a.spender = bl.address WHERE a.is_pos")
    c.execute(f"CREATE TABLE ctr AS SELECT * FROM read_parquet('{P.OUT}/sets/contracts_bl.parquet')") if os.path.exists(
        f"{P.OUT}/sets/contracts_bl.parquet") else c.execute("CREATE TABLE ctr(address VARCHAR, created TIMESTAMP, bn BIGINT)")
    R["contracts_bl_co_san"] = os.path.exists(f"{P.OUT}/sets/contracts_bl.parquet")
    R["B1"] = {
        "tong": q(c, "SELECT count(DISTINCT spender), count(*), count(DISTINCT owner) FROM gbl")[0],
        "theo_loai_su_kien": q(c, "SELECT kind, count(DISTINCT spender), count(*), count(DISTINCT owner) FROM gbl GROUP BY 1 ORDER BY 1"),
        "theo_eoa_hopdong": q(c, """SELECT CASE WHEN k.address IS NULL THEN 'EOA' ELSE 'hop_dong' END, count(DISTINCT spender), count(*), count(DISTINCT owner)
                                    FROM gbl LEFT JOIN ctr k ON k.address = gbl.spender GROUP BY 1 ORDER BY 1"""),
        "theo_kenh": q(c, "SELECT kind, self_sent, count(*), count(DISTINCT owner) FROM gbl GROUP BY 1, 2 ORDER BY 1, 2"),
        "bl_co_mat_ca_thu_hoi": q(c, "SELECT count(DISTINCT a.spender) FROM ap a JOIN bl ON a.spender = bl.address")[0][0],
        "top20": q(c, """SELECT spender, count(*), count(DISTINCT owner), (SELECT first_seen FROM bl WHERE address = spender)::VARCHAR
                         FROM gbl GROUP BY 1 ORDER BY 3 DESC LIMIT 20"""),
    }


    c.execute(f"""CREATE TABLE tr AS
      SELECT e.token, e.a src, e.b dst, e.txh, e.bn, e.li, e.ord, e.ts,
             CASE WHEN e.ntop = 3 THEN 'erc20' ELSE 'erc721' END kind, CASE WHEN e.ntop = 3 THEN amt(e.data) END amount,
             x.f txf, x.t txt, x.sel, x.st
      FROM ev e JOIN tx x ON x.hash = e.txh
      WHERE e.t0 = '{P.T_TRANSFER}' AND e.ntop IN (3, 4)""")
    c.execute("""CREATE TABLE cand AS
      SELECT t.*, s.address S, CASE WHEN s.address = t.txf THEN 'tx_from' ELSE 'tx_to' END s_role
      FROM tr t JOIN bl s ON s.address = t.txf OR s.address = t.txt
      WHERE t.st = 1 AND t.src NOT IN (SELECT address FROM bl) AND t.src <> '0x0000000000000000000000000000000000000000'""")
    R["B2"] = {"ung_vien_chuyen_roi_vi_trong_gd_BL": q(c, "SELECT count(*), count(DISTINCT txh), count(DISTINCT src) FROM cand")[0],
               "nan_nhan_tu_goi_hop_dong_BL": q(c, "SELECT count(*), count(DISTINCT src) FROM cand WHERE txf = src")[0]}
    c.execute("CREATE TABLE cand2 AS SELECT * FROM cand WHERE txf <> src")

    c.execute("""CREATE TABLE lk AS
      SELECT d.*, a.is_pos a_pos, a.ord a_ord, a.ts a_ts, a.bn a_bn, a.txh a_txh, a.self_sent a_self, a.ep
      FROM cand2 d ASOF LEFT JOIN apx a
        ON a.token = d.token AND a.owner = d.src AND a.spender = d.S
       AND a.kind = CASE WHEN d.kind = 'erc20' THEN 'erc20' ELSE 'all' END AND d.ord > a.ord""")

    c.execute("""CREATE TABLE lk1 AS SELECT * FROM (
        SELECT *, row_number() OVER (PARTITION BY txh, li ORDER BY coalesce(a_pos, false) DESC, s_role) rk FROM lk) WHERE rk = 1""")
    c.execute(f"CREATE TABLE p2old AS SELECT * FROM read_parquet('{W}/permit2_first_approval.parquet')")
    c.execute(f"""CREATE TABLE p2tx AS SELECT DISTINCT txh, a owner FROM ev WHERE token = '{P.PERMIT2}'""")
    c.execute(f"""CREATE TABLE dr AS
      SELECT l.*, e.ep_ts, e.ep_ord, e.ep_self,
        CASE WHEN coalesce(l.a_pos, false) THEN 'truc_tiep'
             WHEN l.txt = '{P.PERMIT2}' OR EXISTS (SELECT 1 FROM p2tx p WHERE p.txh = l.txh AND p.owner = l.src)
               OR EXISTS (SELECT 1 FROM p2old o WHERE o.token = l.token AND o.owner = l.src AND o.ts <= l.ts) THEN 'permit2'
             ELSE 'khong_ro' END loai
      FROM lk1 l LEFT JOIN eps e ON e.token = l.token AND e.owner = l.src AND e.spender = l.S AND e.ep = l.ep
                                 AND e.kind = CASE WHEN l.kind = 'erc20' THEN 'erc20' ELSE 'all' END""")
    c.execute("""CREATE TABLE drn AS
      SELECT d.*, CASE WHEN loai = 'permit2' THEN 'c'
                       WHEN loai = 'truc_tiep' AND a_txh = txh THEN 'b1'
                       WHEN loai = 'truc_tiep' AND a_bn = bn THEN 'b2'
                       WHEN loai = 'truc_tiep' AND a_self THEN 'a1'
                       WHEN loai = 'truc_tiep' THEN 'a2' END duong,
             CASE WHEN loai = 'permit2' THEN 0 ELSE epoch(ts) - epoch(ep_ts) END delay_s,
             CASE WHEN loai = 'permit2' THEN 0 ELSE epoch(ts) - epoch(a_ts) END delay_last_s,
             CASE WHEN k.sym = 'WETH' THEN amount / 1e18 * p.eth WHEN k.sym IS NOT NULL THEN amount / pow(10, k.dec) END usd,
             CASE WHEN loai = 'permit2' THEN ts ELSE ep_ts END g_ts
      FROM dr d LEFT JOIN tk k ON k.token = d.token AND d.kind = 'erc20' LEFT JOIN px p ON p.day = d.ts::DATE
      WHERE loai <> 'khong_ro'""")
    c.execute(f"COPY drn TO '{W}/drains.parquet' (FORMAT PARQUET)")
    c.execute(f"COPY (SELECT * FROM dr WHERE loai = 'khong_ro') TO '{W}/unknown_allowance.parquet' (FORMAT PARQUET)")
    R["B2"].update({
        "theo_loai": q(c, "SELECT loai, kind, count(*), count(DISTINCT src), count(DISTINCT S) FROM dr GROUP BY 1, 2 ORDER BY 1, 2"),
        "lan_rut_da_noi": q(c, "SELECT count(*), count(DISTINCT src), count(DISTINCT S), count(DISTINCT txh) FROM drn")[0],
        "spender_BL_co_lan_rut_noi_duoc": q(c, "SELECT count(DISTINCT S) FROM drn")[0][0],
        "spender_BL_co_lan_rut_truc_tiep": q(c, "SELECT count(DISTINCT S) FROM drn WHERE loai = 'truc_tiep'")[0][0],
        "theo_vai_tro_S": q(c, "SELECT s_role, loai, count(*) FROM drn GROUP BY 1, 2 ORDER BY 1, 2"),
        "top20_spender_theo_nan_nhan": q(c, "SELECT S, count(*), count(DISTINCT src), round(sum(usd)) FROM drn GROUP BY 1 ORDER BY 3 DESC LIMIT 20"),
    })

    c.execute("""CREATE TABLE miss AS
      SELECT t.*, a.spender S, a.is_pos FROM (SELECT * FROM tr WHERE st = 1 AND txf <> src AND kind = 'erc20'
               AND txf NOT IN (SELECT address FROM bl) AND (txt IS NULL OR txt NOT IN (SELECT address FROM bl))) t
      ASOF JOIN (SELECT * FROM apx WHERE kind = 'erc20' AND spender IN (SELECT address FROM bl)) a
        ON a.token = t.token AND a.owner = t.src AND t.ord > a.ord
      WHERE a.is_pos""")
    c.execute(f"COPY miss TO '{W}/missed_candidates.parquet' (FORMAT PARQUET)")
    R["B2"]["ung_vien_bi_sot"] = q(c, "SELECT count(*), count(DISTINCT src), count(DISTINCT S), count(*) FILTER (WHERE dst = S) FROM miss")[0]

    main = f"g_ts::DATE <= DATE '{P.D_MAIN}'"

    def share(where, by="duong"):
        return q(c, f"""SELECT {by}, count(*), count(DISTINCT src), round(sum(usd), 0), round(100 * sum(usd) / sum(sum(usd)) OVER (), 2)
                        FROM drn WHERE usd IS NOT NULL AND {where} GROUP BY 1 ORDER BY 1""")
    R["B3"] = {
        "do_phu": q(c, "SELECT count(*), count(usd), count(DISTINCT src), count(DISTINCT src) FILTER (WHERE usd IS NOT NULL), count(*) FILTER (WHERE kind = 'erc721') FROM drn")[0],
        "erc1155_trong_gd_BL": q(c, f"SELECT count(*) FROM ev WHERE t0 IN ('{P.T_1155_SINGLE}', '{P.T_1155_BATCH}')")[0][0],
        "theo_duong_mau_chinh": share(main), "theo_duong_ca_ky": share("true"),
        "theo_token_mau_chinh": q(c, f"SELECT k.sym, count(*), round(sum(usd)) FROM drn d JOIN tk k USING (token) WHERE usd IS NOT NULL AND {main} GROUP BY 1 ORDER BY 3 DESC"),
        "so_lan_theo_duong_moi_token": q(c, f"SELECT duong, kind, count(*), count(DISTINCT src) FROM drn WHERE {main} GROUP BY 1, 2 ORDER BY 1, 2"),
        "top10_lan_rut_usd": q(c, f"SELECT txh, S, duong, round(usd), round(delay_s) FROM drn WHERE usd IS NOT NULL AND {main} ORDER BY usd DESC LIMIT 10"),
    }
    tot = q(c, f"SELECT sum(usd) FROM drn WHERE usd IS NOT NULL AND {main}")[0][0] or 0
    R["B3"]["tong_usd_mau_chinh"] = tot
    R["B3"]["phan_a2_b_c_pct"] = q(c, f"SELECT round(100 * sum(usd) FILTER (WHERE duong IN ('a2', 'b1', 'b2', 'c')) / sum(usd), 2) FROM drn WHERE usd IS NOT NULL AND {main}")[0][0]


    def delay(where, col="delay_s"):
        return {
            "phan_vi_lan_rut_dau_moi_dot_s": q(c, f"""SELECT count(*), quantile_cont(d, [0.1, 0.25, 0.5, 0.75, 0.9, 0.99]) FROM (
                SELECT min({col}) d FROM drn WHERE {where} GROUP BY token, src, S, coalesce(ep, -1))""")[0],
            "gia_tri_sau_1h_24h_pct": q(c, f"""SELECT round(100 * sum(usd) FILTER (WHERE {col} > 3600) / sum(usd), 2),
                round(100 * sum(usd) FILTER (WHERE {col} > 86400) / sum(usd), 2), round(100 * sum(usd) FILTER (WHERE {col} > 7 * 86400) / sum(usd), 2), round(sum(usd))
                FROM drn WHERE usd IS NOT NULL AND {where}""")[0],
            "so_lan_sau_1h_24h_pct": q(c, f"""SELECT round(100 * avg(({col} > 3600)::INT), 2), round(100 * avg(({col} > 86400)::INT), 2), count(*) FROM drn WHERE {where}""")[0],
        }
    R["B4"] = {"mau_chinh": delay(main), "ca_ky": delay("true"), "do_nhay_lan_cap_gan_nhat": delay(main, "delay_last_s"),
               "chi_truc_tiep_a1": delay(main + " AND duong = 'a1'"),
               "bo_top1_lan_rut": None}

    R["B4"]["bo_top1_lan_rut"] = q(c, f"""SELECT round(100 * sum(usd) FILTER (WHERE delay_s > 86400) / sum(usd), 2), round(sum(usd)) FROM (
        SELECT *, row_number() OVER (ORDER BY usd DESC) rk FROM drn WHERE usd IS NOT NULL AND {main}) WHERE rk > 1""")[0]

    c.execute(f"""CREATE TABLE epd AS SELECT token, src, S, ep, min(ep_ord) ep_ord, max(ord) last_ord, sum(usd) usd, sum(amount) amount
                  FROM drn WHERE loai = 'truc_tiep' AND usd IS NOT NULL AND {main} GROUP BY ALL""")
    c.execute("""CREATE TABLE epin AS SELECT e.token, e.src, e.S, e.ep, any_value(e.usd) usd, any_value(e.amount) amount, coalesce(sum(t.amount), 0) inflow
                 FROM epd e LEFT JOIN tr t ON t.token = e.token AND t.dst = e.src AND t.kind = 'erc20' AND t.st = 1 AND t.ord > e.ep_ord AND t.ord < e.last_ord
                 GROUP BY ALL""")
    R["B4"]["nap_them"] = q(c, """SELECT count(*), count(*) FILTER (WHERE inflow > 0), round(sum(usd)), round(100 * sum(usd) FILTER (WHERE inflow > 0) / sum(usd), 2),
                                  round(100 * sum(usd * least(1, inflow / amount)) / sum(usd), 2),
                                  count(*) FILTER (WHERE src IN (SELECT address FROM vset)) FROM epin""")[0]


    c.execute("CREATE TABLE drb AS SELECT d.*, b.first_seen FROM drn d JOIN bl b ON b.address = d.S")
    R["B5"] = {
        "lan_cap_quyen_BL": q(c, f"""SELECT CASE WHEN b.first_seen = {CENS} THEN 'khong_ro_ngay' WHEN g.ts::DATE < b.first_seen THEN 'truoc' ELSE 'tu_ngay_len_ds' END, count(*), count(DISTINCT g.owner)
                                    FROM gbl g JOIN bl b ON b.address = g.spender WHERE g.kind <> 'erc721_id' GROUP BY 1 ORDER BY 1"""),
        "gia_tri_theo_ngay_cap_quyen": q(c, f"""SELECT CASE WHEN first_seen = {CENS} THEN 'khong_ro_ngay' WHEN g_ts::DATE < first_seen THEN 'truoc' ELSE 'tu_ngay_len_ds' END, count(*), round(sum(usd)), round(100 * sum(usd) / sum(sum(usd)) OVER (), 2)
                                    FROM drb WHERE usd IS NOT NULL AND {main} GROUP BY 1 ORDER BY 1"""),
        "gia_tri_theo_ngay_rut": q(c, f"""SELECT CASE WHEN first_seen = {CENS} THEN 'khong_ro_ngay' WHEN ts::DATE < first_seen THEN 'truoc' ELSE 'tu_ngay_len_ds' END, count(*), round(sum(usd)), round(100 * sum(usd) / sum(sum(usd)) OVER (), 2)
                                    FROM drb WHERE usd IS NOT NULL AND {main} GROUP BY 1 ORDER BY 1"""),
        "spender_co_lan_rut_theo_ngay": q(c, f"SELECT first_seen = {CENS}, count(DISTINCT S) FROM drb GROUP BY 1"),
    }


    c.execute(f"CREATE TABLE bfo AS SELECT * FROM read_parquet('{W}/bl_first_owner.parquet')")
    c.execute(f"CREATE TABLE bfa AS SELECT * FROM read_parquet('{W}/bl_first_activity.parquet')")
    c.execute("""CREATE TABLE g6 AS SELECT DISTINCT S, g_ts FROM drn""")
    c.execute("""CREATE TABLE g6n AS SELECT g.S, g.g_ts, count(f.owner) n_prior FROM g6 g LEFT JOIN bfo f ON f.spender = g.S AND f.ts < g.g_ts GROUP BY ALL""")
    c.execute("""CREATE TABLE d6 AS SELECT d.*, n.n_prior, k.created, a.t_first,
                   epoch(d.g_ts) - epoch(coalesce(k.created, a.t_first)) age_s, k.address IS NOT NULL is_contract
                 FROM drn d JOIN g6n n ON n.S = d.S AND n.g_ts = d.g_ts LEFT JOIN ctr k ON k.address = d.S LEFT JOIN bfa a ON a.address = d.S""")
    burn = f"{main} AND g_ts::DATE >= DATE '{P.D_BURN}'"
    def b6(where):
        return q(c, f"""SELECT round(sum(usd)), count(*),
            round(100 * sum(usd) FILTER (WHERE n_prior < 100) / sum(usd), 2), round(100 * sum(usd) FILTER (WHERE n_prior < 10) / sum(usd), 2),
            round(100 * sum(usd) FILTER (WHERE age_s < 86400) / sum(usd), 2), round(100 * sum(usd) FILTER (WHERE age_s < 7 * 86400) / sum(usd), 2),
            round(100 * sum(usd) FILTER (WHERE age_s IS NULL) / sum(usd), 2),
            round(100 * avg((n_prior < 100)::INT), 2), round(100 * sum(usd) FILTER (WHERE is_contract) / sum(usd), 2)
            FROM d6 WHERE usd IS NOT NULL AND {where}""")[0]
    R["B6"] = {"cot": "usd, n, %usd n_prior<100, %usd n_prior<10, %usd tuoi<1d, %usd tuoi<7d, %usd khong ro tuoi, %lan n_prior<100, %usd spender la hop dong",
               "tu_01_09_2022": b6(burn), "ca_ky_mau_chinh": b6(main), "chi_a1_tu_01_09": b6(burn + " AND duong = 'a1'"),
               "n_prior_phan_vi_theo_lan_rut": q(c, f"SELECT quantile_cont(n_prior, [0.1, 0.5, 0.9, 0.99]) FROM d6 WHERE {burn}")[0]}


    c.execute(f"CREATE TABLE t100 AS SELECT * FROM read_parquet('{W}/spender_t100.parquet')")
    c.execute("""CREATE TABLE bg AS
      SELECT a.*, lead(a.ord) OVER (PARTITION BY a.token, a.owner, a.spender ORDER BY a.ord) next_ord
      FROM ap a WHERE a.kind = 'erc20' AND a.owner IN (SELECT address FROM ben)""")
    c.execute("""CREATE TABLE bgp AS SELECT * FROM bg WHERE is_pos AND self_sent AND spender NOT IN (SELECT address FROM bl)""")
    R["B7"] = {"mau": q(c, "SELECT count(*), count(DISTINCT owner), count(DISTINCT spender) FROM bgp")[0],
               "BEN_n": q(c, "SELECT count(*) FROM ben")[0][0],
               "cap_quyen_kenh_chu_ky_bi_loai": q(c, "SELECT count(*) FROM bg WHERE is_pos AND NOT coalesce(self_sent, false)")[0][0]}
    c.execute("""CREATE TABLE bt AS SELECT * FROM tr WHERE kind = 'erc20' AND st = 1 AND src IN (SELECT address FROM ben)""")
    c.execute("""CREATE TABLE buse AS
      SELECT g.token, g.owner, g.spender, g.ord, min(t.ord) use_ord, min(t.ts) use_ts
      FROM bgp g JOIN bt t ON t.token = g.token AND t.src = g.owner AND t.ord > g.ord AND (g.next_ord IS NULL OR t.ord < g.next_ord)
       AND (t.txt = g.spender OR t.txf = g.spender OR t.dst = g.spender)
      GROUP BY ALL""")

    c.execute("""CREATE TABLE bamb AS
      SELECT g.token, g.owner, g.spender, g.ord, count(*) n_amb, min(t.txh) ex_txh
      FROM bgp g LEFT JOIN buse u USING (token, owner, spender, ord)
      JOIN bt t ON t.token = g.token AND t.src = g.owner AND t.ord > g.ord AND (g.next_ord IS NULL OR t.ord < g.next_ord)
       AND (u.use_ord IS NULL OR t.ord < u.use_ord)
       AND NOT (t.txt = g.spender OR t.txf = g.spender OR t.dst = g.spender)
       AND t.txt IS DISTINCT FROM t.token
       AND NOT EXISTS (SELECT 1 FROM bg o WHERE o.token = t.token AND o.owner = t.src AND o.spender = t.txt AND o.is_pos AND o.ord < t.ord)
      GROUP BY ALL""")
    c.execute("""CREATE TABLE b7 AS
      SELECT g.token, g.owner, g.spender, g.ord, g.ts, g.txh, u.use_ts, epoch(u.use_ts) - epoch(g.ts) d_s, a.n_amb, a.ex_txh,
             CASE WHEN a.n_amb IS NOT NULL THEN 'mo_ho' WHEN u.use_ord IS NOT NULL THEN 'dung' ELSE 'chua_dung' END lop,
             (h.t100 IS NULL OR g.ts <= h.t100) spender_moi
      FROM bgp g LEFT JOIN buse u USING (token, owner, spender, ord) LEFT JOIN bamb a USING (token, owner, spender, ord)
      LEFT JOIN t100 h ON h.spender = g.spender""")
    c.execute(f"COPY b7 TO '{W}/benign_grants.parquet' (FORMAT PARQUET)")
    bm = f"ts::DATE <= DATE '{P.D_MAIN}'"
    bb = f"{bm} AND ts::DATE >= DATE '{P.D_BURN}'"
    def b7(where):
        return {
            "lop": q(c, f"SELECT lop, count(*), round(100 * count(*) / sum(count(*)) OVER (), 2) FROM b7 WHERE {where} GROUP BY 1 ORDER BY 1"),
            "ti_le_gan_duoc_pct": q(c, f"SELECT round(100 * avg((lop <> 'mo_ho')::INT), 2) FROM b7 WHERE {where}")[0][0],
            "dung_trong_5p_1h_24h_pct_tren_gan_duoc": q(c, f"""SELECT round(100 * avg((lop = 'dung' AND d_s <= 300)::INT), 2), round(100 * avg((lop = 'dung' AND d_s <= 3600)::INT), 2),
                round(100 * avg((lop = 'dung' AND d_s <= 86400)::INT), 2), round(100 * avg((lop = 'dung')::INT), 2), count(*) FROM b7 WHERE {where} AND lop <> 'mo_ho'""")[0],
            "phan_vi_do_tre_s": q(c, f"SELECT quantile_cont(d_s, [0.1, 0.25, 0.5, 0.75, 0.9]) FROM b7 WHERE {where} AND lop = 'dung'")[0][0],
            "spender_moi_pct": q(c, f"SELECT round(100 * avg(spender_moi::INT), 2) FROM b7 WHERE {where} AND lop <> 'mo_ho'")[0][0],
            "muc_can_giu_cham_spender_moi_5p_1h_24h_pct": q(c, f"""SELECT round(100 * avg((spender_moi AND lop = 'dung' AND d_s <= 300)::INT), 2),
                round(100 * avg((spender_moi AND lop = 'dung' AND d_s <= 3600)::INT), 2), round(100 * avg((spender_moi AND lop = 'dung' AND d_s <= 86400)::INT), 2)
                FROM b7 WHERE {where} AND lop <> 'mo_ho'""")[0],
            "muc_can_can_tren_coi_mo_ho_la_bi_can_24h_pct": q(c, f"SELECT round(100 * avg((spender_moi AND (lop = 'mo_ho' OR (lop = 'dung' AND d_s <= 86400)))::INT), 2) FROM b7 WHERE {where}")[0][0],
        }
    R["B7"].update({"tu_01_09_2022": b7(bb), "ca_ky_mau_chinh": b7(bm)})

    out = f"{P.RES}/b0_03_ket_qua{'' if nday >= (P.D_END - P.D0).days else '_tam_%dngay' % nday}.json"
    json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print(json.dumps(R, ensure_ascii=False, indent=1, default=str))
    print("->", out)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    {"prep": prep, "run": run}[sys.argv[1]]()
