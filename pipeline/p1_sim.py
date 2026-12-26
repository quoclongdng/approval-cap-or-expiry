"""Balance reconstruction and replay helpers, with small self-tests."""
INF = float("inf")


def b0_min(ev):
    cum = low = 0.0
    for e in ev:
        cum += e[2] if e[1] == "in" else -e[2]
        low = min(low, cum)
    return -low


def sweeps(grants, tau, t_end):
    out = []
    for i, (t, pos) in enumerate(grants):
        if not pos:
            continue
        x = t + tau
        nxt = grants[i + 1][0] if i + 1 < len(grants) else INF
        if x < nxt and x < t_end:
            out.append(x)
    return out


def run(ev, sw, tau, adaptive, enforce):
    cf = b0_min(ev)
    obs = loss = 0.0
    sw = sorted(sw) if adaptive else []
    j, px = 0, (ev[0][3] if ev else 1.0)
    for ts, kind, amt, p, g, slf in ev:
        while j < len(sw) and sw[j] < ts:
            loss += cf * px
            cf = 0.0
            j += 1
        px = p
        if kind == "in":
            cf += amt
        elif kind == "out":
            cf -= min(cf, amt)
        else:
            obs += amt * p
            if ts - g <= tau or (enforce == "hook" and not slf):
                x = min(cf, amt)
                loss += x * p
                cf -= x
    while j < len(sw):
        loss += cf * px
        cf = 0.0
        j += 1
    return obs, loss


def _test():
    D = 86400.0

    ev = [(10 * D, "drain", 100, 1, 0, True), (20 * D, "in", 500, 1, None, None), (21 * D, "drain", 500, 1, 0, True)]
    assert b0_min(ev) == 100
    g = [(0, True)]
    assert run(ev, [], 7 * D, False, "token") == (600, 0)
    assert run(ev, sweeps(g, 7 * D, 99 * D), 7 * D, True, "token") == (600, 100)
    assert run(ev, sweeps(g, 30 * D, 99 * D), 30 * D, True, "token") == (600, 600)
    assert sweeps([(0, True), (5 * D, True)], 7 * D, 99 * D) == [12 * D]
    assert sweeps([(0, True), (5 * D, False)], 7 * D, 99 * D) == []
    ev2 = [(1 * D, "in", 50, 1, None, None), (8 * D, "out", 50, 1, None, None)]
    assert run(ev2, sweeps(g, 7 * D, 99 * D), 7 * D, True, "token") == (0, 50)
    ev3 = [(10 * D, "drain", 100, 1, 0, False)]
    assert run(ev3, [], 7 * D, True, "hook") == (100, 100)
    print("test mo phong: dat")


if __name__ == "__main__":
    _test()
