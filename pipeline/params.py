"""Shared settings: periods, tokens, event signatures and paths. Paths come from environment variables; P17_KY selects the period (kp = Period 1, xn = Period 2, m3 = Period 3)."""
import datetime as dt
import os

SEED = 17
D0 = dt.date(2022, 6, 1)
D1 = dt.date(2023, 4, 30)
D_MAIN = dt.date(2023, 3, 31)
D_BURN = dt.date(2022, 9, 1)

KY = os.environ.get("P17_KY", "kp")
assert KY in ("kp", "xn", "m3")
if KY == "xn":
    D0 = D_BURN = dt.date(2023, 5, 1)
    D1 = dt.date(2023, 11, 2)
    D_MAIN = dt.date(2023, 10, 3)
if KY == "m3":
    D0 = D_BURN = dt.date(2023, 11, 3)
    D1 = dt.date(2024, 2, 29)
    D_MAIN = dt.date(2024, 1, 30)
D_END = D1 + dt.timedelta(days=1)

AWS = "s3://aws-public-blockchain/v1.0/eth"
APPR12 = os.environ.get("APPROVALS_DIR", "input/approvals")
ACT12 = os.environ.get("ACTIVITY_DIR", "input/activity")
LABELS = os.environ.get("LABELS_FILE", "input/labels.parquet")
ROOT17 = os.environ.get("WORK_DIR", "work_data")
OUT = ROOT17 if KY == "kp" else ROOT17 + "/" + KY
PRICE = ROOT17 + ("/price/binance_ethusdt_1d.json" if KY == "kp" else f"/price/binance_ethusdt_1d_{KY}.json")
RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results" if KY == "kp" else "results_" + KY)

T_APPROVAL = "0x8c5be1e5ebec7d5bd14f71427d1e84f3dd0314c0f7b2291e5b200ac8c7c3b925"
T_APPROVAL_ALL = "0x17307eab39ab6107e8899845ad3d59bd9653f200f220920489ca2b5937696c31"
T_TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
T_1155_SINGLE = "0xc3d58168c5ae7397731d063d5bbf3d657854427343f4c083240f7aacaa2d0f62"
T_1155_BATCH = "0x4a39dc06d4c0dbc64b70af90fd698a233a518aa5d07e595d983b8c0526c8f7fb"
PERMIT2 = "0x000000000022d473030f116ddee9f6b43ac78ba3"

TOKENS = {
    "0xdac17f958d2ee523a2206206994597c13d831ec7": ("USDT", 6),
    "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": ("USDC", 6),
    "0x6b175474e89094c44da98b954eedeac495271d0f": ("DAI", 18),
    "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2": ("WETH", 18),
}


def days(a=D0, b=D1):
    assert D0 <= a and b <= D1, "ngoai ky dang chay"
    d = a
    while d <= b:
        yield d
        d += dt.timedelta(days=1)


def files12(root, a=D0, b=D1):
    return [f"{root}/date={d.isoformat()}.parquet" for d in days(a, b)]


def con(mem="10GB", threads=4, s3=False):
    import duckdb
    c = duckdb.connect()
    os.makedirs(f"{OUT}/_tmp", exist_ok=True)
    c.execute(f"SET threads={threads}; SET memory_limit='{mem}'; SET temp_directory='{OUT}/_tmp'; SET preserve_insertion_order=false; SET TimeZone='UTC';")
    if s3:
        c.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-east-2';")
    return c
