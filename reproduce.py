"""Rebuild the result tables and the trade-off figure of the article from data/.

    python reproduce.py

Output: output/results.json, output/tables.txt, output/tradeoff.pdf and .png
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
MAIN = ("cap", "cap_double", "expiry_24h", "expiry_7d")
SEED, N_BOOT = 17, 1000
PERIODS = {"period1": "Period 1", "period2": "Period 2", "period3": "Period 3"}
CONTROLS = {"cap": "Balance cap", "cap_double": "Cap at 2 x balance", "expiry_1h": "Expiry, 1 hour", "expiry_24h": "Expiry, 24 hours",
            "expiry_7d": "Expiry, 7 days", "expiry_30d": "Expiry, 30 days"}


def paired_bootstrap(matrix, statistic):
    """Point value and 95% interval of statistic(column sums), resampling the rows of matrix."""
    rng = np.random.default_rng(SEED)
    n = len(matrix)
    boot = np.array([statistic(matrix[rng.integers(0, n, n)].sum(0)) for _ in range(N_BOOT)])
    low, high = np.percentile(boot, [2.5, 97.5], axis=0)
    return [list(v) for v in zip(statistic(matrix.sum(0)), low, high)]


def differences(columns):
    """Index pairs for the reported differences between controls."""
    names = [c.replace("loss_", "").replace("reapprovals_", "") for c in columns]
    find = lambda s: next((i for i, c in enumerate(names) if c.startswith(s) and (s != "cap" or not c.startswith("cap_double"))), None)
    pairs = {"cap_minus_7d": ("cap", "expiry_7d"), "cap_minus_24h": ("cap", "expiry_24h"), "double_minus_24h": ("cap_double", "expiry_24h"),
             "double_minus_7d": ("cap_double", "expiry_7d"), "cap_minus_double": ("cap", "cap_double")}
    pairs = {k: (find(a), find(b)) for k, (a, b) in pairs.items()}
    return {k: v for k, v in pairs.items() if None not in v}


def averted(cases, columns, base="loss_none", scale=1.0, unit="spender_group"):
    """Share of the base loss averted per column (%). Whole spenders (or the given unit) are resampled.

    The last entries are the differences between controls.
    """
    m = cases.groupby(unit)[[base] + columns].sum().to_numpy()
    pairs = differences(columns)

    def statistic(s):
        a = 100 * (1 - s[1:] / s[0]) * scale
        return np.concatenate([a, [a[i] - a[j] for i, j in pairs.values()]])

    return dict(zip(columns + list(pairs), paired_bootstrap(m, statistic)))


def cost(wallets, columns, uses="uses"):
    """Extra re-approvals per 100 legitimate uses. Wallets are resampled."""
    m = wallets[[uses] + columns].to_numpy(float)
    pairs = differences([c.replace("net_transactions_", "").replace("actions_", "") for c in columns])

    def statistic(s):
        a = 100 * s[1:] / s[0]
        return np.concatenate([a, [a[i] - a[j] for i, j in pairs.values()]])

    return dict(zip(columns + list(pairs), paired_bootstrap(m, statistic)))


def small_losses(cases):
    """Average share averted with and without the USD 100 floor, for small recorded losses."""
    d = cases[(cases.loss_none > 0) & (cases.loss_recorded > 0)]
    share = lambda c, m: 100 * (1 - d.loc[m, c] / d.loc[m, "loss_none"]).mean()
    masks = {"<=100": d.loss_recorded <= 100, "100-1000": (d.loss_recorded > 100) & (d.loss_recorded <= 1000)}
    return {k: {"cap_double": share("loss_cap_double", m), "cap_double_floor100": share("loss_cap_double_floor100", m)} for k, m in masks.items()}


def by_size(cases):
    d = cases[(cases.loss_none > 0) & (cases.loss_recorded > 0)]
    share = lambda c: 100 * (1 - d[c] / d.loss_none)
    d = d.assign(cap=share("loss_cap"), double=share("loss_cap_double"), day=share("loss_expiry_24h"), week=share("loss_expiry_7d"))
    bins = pd.cut(d.loss_recorded, [0, 100, 1000, 10000, np.inf], labels=["<=100", "100-1000", "1000-10000", ">10000"])
    rows = {str(k): [len(v), 100 * v.loss_recorded.sum() / d.loss_recorded.sum(), v.cap.mean(), v.double.mean(), v.day.mean(), v.week.mean()]
            for k, v in d.groupby(bins, observed=True)}
    return {"bins_[cases, share of loss, cap, cap x2, 24 hours, 7 days]": rows, "all_cases": [d.cap.mean(), d.double.mean(), d.day.mean(), d.week.mean()]}


def analyse(period, total):
    """All results of one period. total holds the loss totals of data/totals.json."""
    cases = pd.read_csv(ROOT / f"data/cases_{period}.csv")
    registered = cases  # the protocols also counted cases that moved no tokens
    cases = cases[cases.loss_recorded > 0]
    wallets = pd.read_csv(ROOT / f"data/wallets_{period}.csv")
    own = cases[cases.signed_share == 0]
    loss = [f"loss_{c}" for c in CONTROLS]
    three = lambda suffix: [f"loss_{c}{suffix}" for c in MAIN]
    top = own.groupby("spender_group").loss_recorded.sum().nlargest(10).index
    no_top = own[~own.spender_group.isin(top)]
    no_large = own[own.loss_recorded < own.loss_recorded.quantile(0.99)]
    price = lambda suffix: [f"reapprovals_{c}{suffix}" for c in MAIN]
    grid = ["cap", "cap_x1.25", "cap_x1.5", "cap_x1.75", "cap_double", "cap_x2.5", "cap_x3", "cap_x4"]
    share = lambda c, d=own, base="loss_none": 100 * (1 - d[c].sum() / d[base].sum())
    leave_out = [share("loss_cap", d) - share("loss_expiry_7d", d) for g in own.spender_group.unique() for d in [own[own.spender_group != g]]]
    usdt = wallets.uses_usdt.sum()
    light = wallets[wallets.uses <= wallets.uses.quantile(0.99)]
    if "spender_seen_before" in own:
        new = own[own.spender_seen_before == 0]
        extra = {"new_spenders": {"cases": len(new), "spenders": int(new.spender_group.nunique()), "share_of_loss": 100 * new.loss_recorded.sum() / own.loss_recorded.sum(), **averted(new, three(""))}}
    else:
        extra = {}
    recorded = cases.loss_recorded.sum()
    old = wallets[wallets.in_registered_sample == 1]
    for c in ("cap", "cap_double"):
        wallets[f"actions_{c}"] = wallets[f"reapprovals_{c}_four_tokens"] + wallets[f"resets_{c}_usdt"]
    wallets["actions_expiry_7d"] = wallets.reapprovals_expiry_7d_four_tokens
    # a postponed approval replaces the original one, so it adds no transaction
    for c in ("cap", "cap_double"):
        wallets[f"net_transactions_{c}"] = wallets[f"actions_{c}"] - wallets.approvals_while_empty_four_tokens
    wallets["net_transactions_expiry_7d"] = wallets.actions_expiry_7d
    four = wallets[wallets.uses_four_tokens > 0]
    per_100 = lambda c, base, d=wallets: 100 * d[c].sum() / d[base].sum()
    return {
        "cases": len(cases), "spenders": int(cases.spender_group.nunique()), "cases_owner_sent": len(own),
        "spenders_owner_sent": int(own.spender_group.nunique()), "loss_owner_sent_usd": own.loss_recorded.sum(),
        "wallets": len(wallets), "uses": int(wallets.uses.sum()), "uses_four_tokens": int(wallets.uses_four_tokens.sum()),
        "averted": averted(own, loss),
        "averted_all_approvals": averted(cases, three("")),
        "averted_delayed_attacker": averted(own, three("_delayed"), "loss_none_delayed"),
        "averted_unaware_attacker": averted(own, ["loss_cap_delayed", "loss_cap_double_delayed", "loss_expiry_24h_delayed_unaware", "loss_expiry_7d_delayed_unaware"], "loss_none_delayed"),
        "averted_requested_amount": averted(own, three("_requested"), "loss_none_requested"),
        "averted_linked_payments": averted(own, three("_linked"), "loss_none_linked"),
        "loss_relative_to_main_[requested, linked]": [100 * own[f"loss_none_{k}"].sum() / own.loss_none.sum() for k in ("requested", "linked")],
        "averted_wallet_bootstrap": averted(own, three(""), unit="case_id"),
        "averted_usdt": averted(own[own.token == "USDT"], three("")),
        "averted_without_weth": averted(own[own.token != "WETH"], three("")),
        "averted_floor100": averted(own, ["loss_cap_floor100", "loss_cap_double_floor100", "loss_expiry_7d"]),
        "averted_double_and_expiry_7d": share("loss_cap_double_and_expiry_7d"),
        "difference_leaving_out_one_spender_[min, max]": [min(leave_out), max(leave_out)],
        "largest_spender_share": 100 * own.groupby("spender_group").loss_recorded.sum().max() / own.loss_recorded.sum(),
        "usdt_share": 100 * own[own.token == "USDT"].loss_recorded.sum() / own.loss_recorded.sum(),
        "signed_loss_share_by_token": {t: 100 * (d.loss_recorded * d.signed_share).sum() / d.loss_recorded.sum() for t, d in cases.groupby("token")},
        "grid_averted": {c: share(f"loss_{c}") for c in grid},
        "grid_cost": {c: 100 * wallets[f"reapprovals_{c}"].sum() / wallets.uses.sum() for c in grid},
        "averted_recorded_withdrawals": averted(own, three("_recorded"), "loss_recorded"),
        "averted_30_day_window": averted(own, three("_30days"), "loss_none_30days"),
        "averted_without_top10_spenders": averted(no_top, three("")),
        "averted_without_largest_1pct": averted(no_large, three("")),
        "unlimited_over_recorded_[immediate, delayed]": [100 * own[c].sum() / own.loss_recorded.sum() for c in ("loss_none", "loss_none_delayed")],
        "cost": cost(wallets, [f"reapprovals_{c}" for c in CONTROLS]),
        "cost_four_tokens": cost(wallets, price("_four_tokens"), "uses_four_tokens"),
        "cost_four_tokens_1h": 100 * wallets.reapprovals_expiry_1h_four_tokens.sum() / wallets.uses_four_tokens.sum(),
        "cost_four_tokens_with_resets": cost(wallets, [f"actions_{c}" for c in ("cap", "cap_double", "expiry_7d")], "uses_four_tokens"),
        "cost_four_tokens_net_transactions": cost(wallets, [f"net_transactions_{c}" for c in ("cap", "cap_double", "expiry_7d")], "uses_four_tokens"),
        "wallets_four_tokens": len(four), "uses_usdt": int(usdt), "wallets_usdt": int((wallets.uses_usdt > 0).sum()),
        **{f"cost_{k}": {c: per_100(f"reapprovals_{c}_{k}", f"uses_{k}") for c in ("cap", "cap_double", "expiry_7d")} for k in ("unlimited_four_tokens", "30days_four_tokens")},
        "cost_four_tokens_without_empty_group": {c: per_100(f"reapprovals_{c}_four_tokens", "uses_four_tokens", wallets[wallets.empty_usdt_group == 0]) for c in ("cap", "cap_double", "expiry_7d")},
        "approvals_while_empty_[all, four tokens]": [per_100("approvals_while_empty", "uses"), per_100("approvals_while_empty_four_tokens", "uses_four_tokens")],
        "permit2_loss_usdt_share": 100 * total["permit2_loss_usdt_usd"] / total["permit2_loss_usd"],
        "cost_floor100_four_tokens": cost(wallets, ["reapprovals_cap_floor100_four_tokens", "reapprovals_cap_double_floor100_four_tokens", "reapprovals_expiry_7d_four_tokens"], "uses_four_tokens"),
        "cost_usdt": cost(wallets, price("_usdt"), "uses_usdt"),
        "usdt_resets_[cap, cap x2]": [100 * wallets[c].sum() / usdt for c in ("resets_cap_usdt", "resets_cap_double_usdt")],
        "cost_cap_first_use_four_tokens": 100 * wallets.reapprovals_cap_first_use_four_tokens.sum() / wallets.uses_four_tokens.sum(),
        "cost_without_heaviest_1pct": cost(light, price("")),
        "cost_cap_first_use": 100 * wallets.reapprovals_cap_first_use.sum() / wallets.uses.sum(),
        "wallets_interrupted_pct": {c: 100 * float((wallets[f"reapprovals_{c}"] > 0).mean()) for c in MAIN},
        "by_size": by_size(own),
        "registered_averted": averted(registered, ["loss_cap", "loss_expiry_7d"], "loss_recorded", recorded / total["total_loss_usd"]),
        "registered_cost": cost(old, ["reapprovals_cap", "reapprovals_idle_expiry_7d"]),
        **extra,
    }


def figure(res):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 5.2), sharey=True, sharex=True)
    for row, (block, suffix, label) in zip(axes, (("cost_four_tokens", "_four_tokens", "same four tokens"), ("cost", "", "all ERC-20 tokens"))):
        for ax, (period, title) in zip(row, PERIODS.items()):
            a, c = res[period]["averted"], res[period][block]
            for name in ("expiry_7d", "expiry_24h", "cap", "cap_double"):
                y, x = a[f"loss_{name}"], c[f"reapprovals_{name}{suffix}"]
                ax.errorbar(x[0], y[0], xerr=[[x[0] - x[1]], [x[2] - x[0]]], yerr=[[y[0] - y[1]], [y[2] - y[0]]], fmt="s" if "cap" in name else "o", color="#0072B2" if "cap" in name else "#D55E00", capsize=2, lw=0.8)
                if block == "cost_four_tokens" and "cap" in name:
                    ax.plot(res[period]["cost_four_tokens_net_transactions"][f"net_transactions_{name}"][0], y[0], "s", mfc="white", color="#0072B2")
                short, offset = {"cap": ("1x", (4, 6)), "cap_double": ("2x", (-14, 5)), "expiry_24h": ("24 hours", (5, -11)), "expiry_7d": ("7 days", (5, -11))}[name]
                ax.annotate(short, (x[0], y[0]), textcoords="offset points", xytext=offset, fontsize=7)
            ax.set(title=f"{title}, {label}", xlim=(0, 45), ylim=(55, 100))
            ax.title.set_fontsize(8)
        row[0].set_ylabel("Loss averted (%)")
    fig.supxlabel("Per 100 legitimate uses (filled: extra re-approvals; hollow: added transactions)\nSquares: cap at the balance (1x) or twice the balance (2x). Circles: expiry.", fontsize=8)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(ROOT / f"output/tradeoff.{ext}", dpi=300)


def main():
    (ROOT / "output").mkdir(exist_ok=True)
    totals = json.loads((ROOT / "data/totals.json").read_text())
    res = {p: analyse(p, totals[p]) for p in PERIODS}
    own = pd.concat([pd.read_csv(ROOT / f"data/cases_{p}.csv") for p in PERIODS]).query("signed_share == 0")
    res["all_periods"] = {"small_losses": small_losses(own)}
    (ROOT / "output/results.json").write_text(json.dumps(res, indent=1, default=float))
    fmt = lambda v: f"{v[0]:6.2f} [{v[1]:.2f}, {v[2]:.2f}]"
    lines = []
    for p, title in PERIODS.items():
        lines.append(f"== {title}")
        for c, name in CONTROLS.items():
            lines.append(f"{name:18s} averted {fmt(res[p]['averted'][f'loss_{c}'])}   cost {fmt(res[p]['cost'][f'reapprovals_{c}'])}")
        for k, block in res[p].items():
            if isinstance(block, dict) and "cap_minus_7d" in block:
                lines.append(f"cap minus 7-day expiry, {k}: {fmt(block['cap_minus_7d'])}")
    (ROOT / "output/tables.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    figure(res)


if __name__ == "__main__":
    main()
