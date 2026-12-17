"""Study 8 checks on made-up data, before any real data."""
import os, sys, math, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim8, study8, verify8
N = [0]
def ok(c, m):
    N[0] += 1
    if not c: raise SystemExit("FAILED: " + m)
flat = (np.full(46000, 80000.0), np.zeros(46000), np.zeros(46000))
def run(tr, yes=True, btc=flat):
    tr = sorted(tr, key=lambda x: x[0]); r = sim8.run_market([x[0] for x in tr], [x[1] for x in tr], [x[2] for x in tr], yes, *btc)
    return {sim8.TESTS[a]: (o, int(f), int(c), round(p / 100, 4)) for a, o, f, c, p in r if o or f}
S, B = True, False                                  # taker sells YES / taker buys YES
q = [(99.0, 5000, S), (99.1, 5100, B)]
r = run(q + [(100, 5000, S)]); ok(r[("M1", .05, "first")] == (0, 1, 1, 50.0) and ("M1", .05, "last") not in r, "at the price: first fills, last does not")
r = run(q + [(100, 4900, S)]); ok(r[("M1", .05, "last")][1:] == (1, 1, 50.0), "through the price: last fills at its own price")
ok(("M1", 1.0, "first") not in r and ("M1", 5.0, "first") not in r, "an order is not live before the delay")
r = run(q + [(100, 5100, B)], yes=False); ok(r[("M1", .25, "first")][3] == 51.0, "a taker buying YES fills the resting NO bid at 49")
r = run([(90, 5000, S), (90, 5100, B), (100, 4900, S)]); ok(("M1", .05, "first") not in r, "quotes older than 5 seconds are ignored")
r = run([(99.0, 5000, S), (99.1, 5600, B), (100, 4900, S)]); ok(("M1", .05, "first") not in r, "spread over 5 cents: no order")
r = run(q + [(100, 4900, S), (100.5, 4800, S)]); ok(r[("M1", .05, "first")][1] == 1, "one fill a second on a side")
r = run(q + [(100, 4700, S)]); ok(r[("M2", .05, "first")][1:] == (1, 4, 100 * 4 - 50 - 49 - 48 - 47) and r[("M2", .05, "last")][2] == 3, "ladder levels")
ok(("M3", .05, "first") not in r, "a 50-cent bid is not a favourite")
r = run([(850, 9900, B), (851, 9900, S), (852, 9890, S)]); ok(r[("M4", .25, "first")][3] == 1.0 and r[("M4", .25, "last")][1] == 1 and ("M4", 5.0, "first") not in r, "sweeper")
def btc(f):                                          # f(seconds after open) -> price
    x = np.array([f((i - 37000 + 1) / 10) for i in range(46000)]); return x, np.zeros(46000), np.zeros(46000)
jump = btc(lambda s: 80000.0 if s < 100 else 80080.0)
tr = [(99.5, 5000, B), (100.2, 5000, B), (101.5, 5100, B), (104.9, 5100, B), (105.2, 6000, B)]
r = run(tr, btc=jump); ok(r[("T1", .05, "take")] == (1, 1, 1, round(50 - 1.75, 4)), "bitcoin jump: the fast order gets the old price")
ok(r[("T1", 1.0, "take")][1:3] == (1, 1) and abs(r[("T1", 1.0, "take")][3] - (49 - .07 * 51 * .49)) < 1e-3, "1 second later it pays 51")
ok(r[("T1", 5.0, "take")][:2] == (1, 0), "5 seconds later the price is past the limit")
r = run([(883, 9800, B), (885, 9850, B)]); ok(r[("T3", .25, "take")] == (1, 1, 1, round(1.5 - .07 * 98.5 * .015, 4)), "near the close")
r = run([(872, 100, B), (873, 100, B)]); ok(r[("T10", .25, "take")][1] == 1 and r[("T10", 5.0, "take")][1] == 0, "1-cent sniper")
fl = [np.full(46000, 80000.0), np.zeros(46000), np.zeros(46000)]; fl[1][37000:37100] = 3; fl[2][37000:37100] = 1
r = run([(9.5, 5000, B), (10.4, 5200, B)], btc=tuple(fl)); ok(r[("T7", .25, "take")][:2] == (1, 1) and ("T7", 5.0, "take") in r and r[("T7", 5.0, "take")][1] == 0, "order flow at 10 seconds")
up = btc(lambda s: 80000.0 + (60 if s > 30 else 0))
r = run([(59, 7000, B), (60.1, 7400, B)], btc=up); ok(r[("T9", .05, "take")][1] == 1, "first-minute breakout"); ok(run([(59, 7000, B), (60.1, 7600, B)], btc=up)[("T9", .05, "take")][1] == 0, "breakout limit")
ok(run([(719, 9000, B), (720.1, 9100, B)], btc=up)[("T6", .05, "take")][1] == 1, "same side every minute")
trend = btc(lambda s: 80000 + s * .05)
r = run([(659, 7000, B), (660.1, 7000, B), (670, 9000, S), (671, 9100, S)], btc=trend, yes=False)
ok(abs(r[("T5", .05, "take")][3] - (91 - 70 - .07 * 70 * .3 - .07 * 91 * .09)) < 1e-3, "quick exit at the next trade after the trigger")

def world(days, per, lag, seed, edge=0):
    """Bitcoin follows a random walk with jumps of $80 every few minutes. Kalshi's price is the model's chance from `lag` seconds ago, half a cent either side."""
    g = np.random.default_rng(seed); out = []
    for d in range(days):
        date = str(np.datetime64("2026-01-02") + np.timedelta64(d, "D"))
        for k in range(per):
            sg = 80000 * 4e-5 * math.sqrt(.1) * g.uniform(.7, 1.6); stp = g.normal(0, sg, 46000); stp[g.integers(0, 46000, 300)] += g.choice([-1, 1], 300) * 80; px = np.round(80000 + np.cumsum(stp), 2); K = px[36400:37000].mean()
            bv, sv = g.exponential(1, 46000) * (g.random(46000) < .3), g.exponential(1, 46000) * (g.random(46000) < .3)
            yes = px[45400:].mean() >= K; tt = np.sort(g.uniform(.5, 899.9, 1800)); sell = g.random(1800) < .5; y = np.empty(1800, int)
            ds = np.maximum(((tt - lag) * 10).astype(int), 1)
            for i in range(1800):
                if i == 0 or ds[i] != ds[i - 1]: c = sim8.chance_yes(px, ds[i], K) if ds[i] < 8999 else float(yes)
                f = min(max(c, .004), .996) * 100; y[i] = int(100 * (math.floor(f) if sell[i] else math.ceil(f + 1e-9)))
            y = np.clip(y, 50, 9950); out.append((f"W{d}-{k}", date, tt, y, sell, yes, px, bv, sv))
    return out
def tot(w):
    rows = [(m[0], *r) for m in w for r in sim8.run_market(*m[2:]) if r[1] or r[2]]
    return pd.DataFrame([(m[0], m[1]) for m in w], columns=["ticker", "date"]), pd.DataFrame(rows, columns=["ticker", "test", "orders", "fills", "contracts", "profit"])
t0 = time.time(); w = world(1, 12, .5, 5)
for m in w:
    a = {sim8.TESTS[x[0]]: (x[1], int(x[2]), int(x[3]), x[4] / 100) for x in sim8.run_market(*m[2:]) if x[1] or x[2]}
    b = verify8.replay([(t, p / 100, bool(s)) for t, p, s in zip(m[2], m[3].tolist(), m[4])], bool(m[5]), [z.tolist() for z in m[6:]])
    for k in set(a) | set(b):
        x, z = a.get(k, (0,) * 4), b.get(k, (0,) * 4); ok(tuple(x[:3]) == tuple(z[:3]) and abs(x[3] - z[3]) < .01, f"two programs agree: {m[0]} {k} {x} {z}")
print("two programs agree", f"{time.time() - t0:.0f}s")
for nm, lag, seed in (("fair", 0.0, 1), ("slow by 2 seconds", 2.0, 2)):
    r = study8.study(*tot(world(100, 12, lag, seed))); p = [k for k, v in r["tests"].items() if v and v["verdict"] == "PASS"]
    print(nm, "| passes:", p); print("  ", {k: (round(v["avg"], 2), round(v["t"], 1)) for k, v in r["tests"].items() if v and k.split("/")[0] in ("M1", "T1", "T2", "T3", "T8") and "last" not in k})
    tk = [k for k in p if k[0] == "T"]
    if lag == 0: ok(not tk, "no taking idea passes in a fair market")
    else: ok("T1/0.05/take" in tk and "T2/0.05/take" in tk and not {"T1/5.0/take", "T2/5.0/take"} & set(tk) and r["speed"]["T1/take"]["matters"], "a 2-second lag is found fast and lost at 5 seconds")
print(N[0], "checks passed", f"{time.time() - t0:.0f}s")
