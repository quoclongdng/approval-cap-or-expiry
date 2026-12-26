"""Step 2. Extract the required logs and transactions of one period from the AWS Public Blockchain data set (one file per day)."""
import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import time

import params as P


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def setup():
    c = P.con(mem=os.environ.get("P17_MEM", "8GB"), threads=int(os.environ.get("P17_THREADS", "4")), s3=True)
    for n in ("bl", "v", "ben"):
        c.execute(f"CREATE TABLE {n} AS SELECT address FROM read_parquet('{P.OUT}/sets/{n}.parquet')")
    c.execute("CREATE TABLE own AS SELECT address FROM v UNION SELECT address FROM ben")
    c.execute("CREATE MACRO a20(x) AS '0x' || right(x, 40)")
    return c


def schema():
    c = P.con(s3=True)
    for t in ("logs", "transactions", "contracts", "traces"):
        print("==", t)
        for r in c.execute(f"DESCRIBE SELECT * FROM read_parquet('{P.AWS}/{t}/date=2022-06-01/*.parquet')").fetchall():
            print("  ", r[0], r[1])


def copy(c, sql, path, tries=4):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    for k in range(tries):
        try:
            c.execute(f"COPY ({sql}) TO '{tmp}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            break
        except Exception as e:
            if k == tries - 1:
                raise
            print(f"  thu lai {k + 1}: {type(e).__name__}: {str(e)[:150]}", flush=True)
            time.sleep(45 * (k + 1))
    os.replace(tmp, path)
    return c.execute(f"SELECT count(*) FROM '{path}'").fetchall()[0][0]


def run(a):
    c = setup()
    d0, d1 = dt.date.fromisoformat(a.frm), dt.date.fromisoformat(a.to)
    for i, d in enumerate(P.days(d0, d1)):
        if i % a.step != a.offset:
            continue
        ds = d.isoformat()
        pl, pt = f"{P.OUT}/raw/logs/date={ds}.parquet", f"{P.OUT}/raw/tx/date={ds}.parquet"
        if os.path.exists(pl) and os.path.exists(pt) and os.path.exists(pt + ".json"):
            continue
        t = time.time()
        tx = f"read_parquet('{P.AWS}/transactions/date={ds}/*.parquet')"
        lg = f"read_parquet('{P.AWS}/logs/date={ds}/*.parquet')"
        c.execute(f"""CREATE OR REPLACE TEMP TABLE txd AS
          SELECT hash, from_address f, to_address t, left(input, 10) sel, receipt_status st, block_number bn,
                 transaction_index ti, block_timestamp ts, CAST(value AS DOUBLE) val,
                 receipt_gas_used gas, receipt_effective_gas_price gp
          FROM {tx}""")
        c.execute("CREATE OR REPLACE TEMP TABLE txbl AS SELECT hash FROM txd WHERE f IN (SELECT address FROM bl) OR t IN (SELECT address FROM bl)")
        sql = f"""
          SELECT address, topics, data, transaction_hash, block_number, log_index, block_timestamp
          FROM {lg}
          WHERE (topics[1] IN ('{P.T_APPROVAL}', '{P.T_APPROVAL_ALL}') AND len(topics) >= 3
                 AND (a20(topics[3]) IN (SELECT address FROM bl) OR a20(topics[2]) IN (SELECT address FROM own)))
             OR (topics[1] = '{P.T_TRANSFER}' AND len(topics) >= 3
                 AND (transaction_hash IN (SELECT hash FROM txbl) OR a20(topics[2]) IN (SELECT address FROM own)
                      OR a20(topics[3]) IN (SELECT address FROM v)))
             OR (topics[1] IN ('{P.T_1155_SINGLE}', '{P.T_1155_BATCH}') AND transaction_hash IN (SELECT hash FROM txbl))
             OR address = '{P.PERMIT2}'"""
        n1 = copy(c, sql, pl)
        n2 = copy(c, f"SELECT * FROM txd WHERE hash IN (SELECT hash FROM txbl) OR hash IN (SELECT DISTINCT transaction_hash FROM '{pl}')", pt)
        sec = round(time.time() - t, 1)
        for p, n in ((pl, n1), (pt, n2)):
            json.dump({"day": ds, "rows": n, "seconds": sec, "sha256": sha(p), "bytes": os.path.getsize(p), "source": P.AWS,
                       "written": dt.datetime.now().isoformat(timespec="seconds")}, open(p + ".json", "w"), indent=1)
        print(f"{ds}: logs {n1:,} | tx {n2:,} | {sec}s", flush=True)


def contracts(a):
    c = setup()
    c.execute("CREATE TABLE want AS SELECT address FROM bl")
    out = f"{P.OUT}/sets/contracts_bl.parquet"
    rows = []

    d = dt.date(2015, 8, 1)
    os.makedirs(f"{P.OUT}/sets/contracts_m", exist_ok=True)
    while d <= P.D1:
        ym = d.strftime("%Y-%m")
        p = f"{P.OUT}/sets/contracts_m/{ym}.parquet"
        if not os.path.exists(p):
            t = time.time()
            n = copy(c, f"""SELECT address, block_timestamp, block_number FROM read_parquet('{P.AWS}/contracts/date={ym}-*/*.parquet')
                            WHERE address IN (SELECT address FROM want) AND block_timestamp < TIMESTAMP '{P.D_END}'""", p)
            print(f"{ym}: {n} | {round(time.time() - t, 1)}s", flush=True)
        d = (d.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    c.execute(f"COPY (SELECT address, min(block_timestamp) created, min(block_number) bn FROM read_parquet('{P.OUT}/sets/contracts_m/*.parquet') GROUP BY 1) TO '{out}' (FORMAT PARQUET)")
    print("contracts_bl:", c.execute(f"SELECT count(*) FROM '{out}'").fetchall()[0][0])


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["schema", "run", "contracts"])
    ap.add_argument("--from", dest="frm", default=P.D0.isoformat())
    ap.add_argument("--to", default=P.D1.isoformat())
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--offset", type=int, default=0)
    a = ap.parse_args()
    {"schema": lambda a: schema(), "run": run, "contracts": contracts}[a.cmd](a)
