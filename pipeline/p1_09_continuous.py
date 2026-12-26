"""Attacker who withdraws the balance at the approval and every later deposit on arrival."""
import json
src = open("p1_02_attack.py", encoding="utf-8").read().split("rows = []")[0]
exec(src)
def live(gs, tau, t):
    last = None
    for a, pos, _ in gs:
        if a > t: break
        last = a if pos else None
    return last is not None and t - last <= tau
def strong(ev, chains, tau):
    marks = sorted(a for gs in chains.values() for a, pos, _ in gs if pos); cf = sim.b0_min(ev); loss = 0.0; j = 0; px = ev[0][3]
    for ts, kind, amt, p, *_ in ev:
        while j < len(marks) and marks[j] < ts: loss += cf * px; cf = 0.0; j += 1
        px = p
        if kind == "in":
            cf += amt
            if any(live(g, tau, ts) for g in chains.values()): loss += cf * p; cf = 0.0
        elif kind == "out": cf -= min(cf, amt)
        elif any(live(g, tau, ts) for g in chains.values()): x = min(cf, amt); loss += x * p; cf -= x
    return loss
tot = {n: 0.0 for n in [*TAU, "khong_han"]}; obs = 0.0
for (t, o), g in E.groupby(["token", "src"], sort=False):
    dr = g[g.kind == "drain"]
    if dr.empty: continue
    ev = [(r.ts, r.kind, r.amt, r.px) for r in g.itertuples(index=False)]; obs += (dr.amt * dr.px).sum()
    for n in tot: tot[n] += strong(ev, gd.get((t, o), {}), TAU.get(n, 1e18))
R = {"mat_that_usd": round(obs), "mat_neu_vet_lien_tuc_usd": {n: round(v) for n, v in tot.items()},
     "cuu_so_voi_mat_that_pct": {n: round(100 * (1 - v / obs), 2) for n, v in tot.items()}, "cuu_so_voi_khong_han_cung_ke_tan_cong_pct": {n: round(100 * (1 - v / tot["khong_han"]), 2) for n, v in tot.items()}}
json.dump(R, open(f"{P.RES}/p1_09_continuous.json", "w"), indent=1); print(json.dumps(R, indent=1))
