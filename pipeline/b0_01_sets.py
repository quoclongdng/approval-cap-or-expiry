"""Step 1. Build the address sets: blacklisted spenders, candidate victims, and the hash-based sample of legitimate owners."""
import json
import os

import params as P

c = P.con()
os.makedirs(f"{P.OUT}/sets", exist_ok=True)
os.makedirs(P.RES, exist_ok=True)
fl = P.files12(P.APPR12)


c.execute(f"CREATE TABLE bl_all AS SELECT lower(address) address, first_seen, in_current FROM read_parquet('{P.LABELS}') WHERE source='scamsniffer'")
c.execute("CREATE TABLE bl AS SELECT address, first_seen FROM bl_all WHERE in_current")
c.execute(f"COPY (SELECT address, first_seen FROM bl_all WHERE NOT in_current) TO '{P.OUT}/sets/bl_retracted.parquet' (FORMAT PARQUET)")
c.execute(f"CREATE TABLE ap AS SELECT token_address token, topic0, lower(owner) owner, lower(spender) spender, block_timestamp ts FROM read_parquet({fl})")
r = {"days": len(fl), "day_first": str(P.D0), "day_last": str(P.D1)}
q = lambda s: c.execute(s).fetchall()
r["bl_n"] = q("SELECT count(*) FROM bl")[0][0]
r["bl_listed_by_D1"] = q(f"SELECT count(*) FROM bl WHERE first_seen <= DATE '{P.D1}'")[0][0]
r["bl_retracted_n"] = q("SELECT count(*) FROM bl_all WHERE NOT in_current")[0][0]
r["bl_first_seen_censored_20231202"] = q("SELECT count(*) FROM bl WHERE first_seen = DATE '2023-12-02'")[0][0]
r["bl_first_seen_by_month"] = q("SELECT strftime(first_seen, '%Y-%m') m, count(*) FROM bl GROUP BY 1 ORDER BY 1")
r["retracted_present_as_spender"] = q(
    "SELECT spender, count(*), count(DISTINCT owner) FROM ap WHERE spender IN (SELECT address FROM bl_all WHERE NOT in_current) GROUP BY 1 ORDER BY 3 DESC LIMIT 15")
r["approval_events"] = q("SELECT count(*) FROM ap")[0][0]
r["owners_distinct"] = q("SELECT count(DISTINCT owner) FROM ap")[0][0]
c.execute("CREATE TABLE apbl AS SELECT ap.* FROM ap JOIN bl ON ap.spender = bl.address")
r["so_bo_events_spender_in_bl"] = q("SELECT count(*) FROM apbl")[0][0]
r["so_bo_bl_spenders_present"] = q("SELECT count(DISTINCT spender) FROM apbl")[0][0]
r["so_bo_owners_to_bl"] = q("SELECT count(DISTINCT owner) FROM apbl")[0][0]
r["so_bo_by_topic"] = {k[-6:]: (a, b, d) for k, a, b, d in q(
    "SELECT topic0, count(*), count(DISTINCT spender), count(DISTINCT owner) FROM apbl GROUP BY 1")}
r["so_bo_top20_spender"] = q(
    "SELECT spender, count(*) n, count(DISTINCT owner) owners, min(ts)::VARCHAR, max(ts)::VARCHAR FROM apbl GROUP BY 1 ORDER BY owners DESC LIMIT 20")
r["so_bo_spenders_by_owner_count"] = q(
    """SELECT CASE WHEN o < 5 THEN '1-4' WHEN o < 20 THEN '5-19' WHEN o < 100 THEN '20-99' ELSE '100+' END b, count(*)
       FROM (SELECT spender, count(DISTINCT owner) o FROM apbl GROUP BY 1) GROUP BY 1 ORDER BY 1""")

c.execute(f"COPY bl TO '{P.OUT}/sets/bl.parquet' (FORMAT PARQUET)")
c.execute("CREATE TABLE v AS SELECT DISTINCT owner address FROM apbl WHERE owner NOT IN (SELECT address FROM bl)")
c.execute(f"COPY v TO '{P.OUT}/sets/v.parquet' (FORMAT PARQUET)")
r["V_n"] = q("SELECT count(*) FROM v")[0][0]

c.execute(f"""CREATE TABLE ben AS
  SELECT owner address FROM (SELECT DISTINCT owner FROM ap WHERE topic0 = '{P.T_APPROVAL}')
  WHERE owner NOT IN (SELECT address FROM v) AND owner NOT IN (SELECT address FROM bl)
    AND (('0x' || left(md5(owner), 8))::UBIGINT % 10) < 5
    AND ((('0x' || left(md5(owner), 8))::UBIGINT // 10) % 100) = 0""")
c.execute(f"COPY ben TO '{P.OUT}/sets/ben.parquet' (FORMAT PARQUET)")
r["BEN_n"] = q("SELECT count(*) FROM ben")[0][0]
json.dump(r, open(f"{P.RES}/b0_01_sets.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print(json.dumps(r, ensure_ascii=False, indent=1, default=str))
