"""Study 7 checks on made-up data, run before any real data is read."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch15 as f, study7 as s
n = [0]
def ok(c, msg):
    n[0] += 1
    if not c: raise SystemExit("FAILED: " + msg)
R = lambda tr: f.reduce_trades(tr, 0, 900)
r = R([(61.5, 7000, 3000, 2, "yes", False)])
ok(r["cells"] == [[0, "no", 6, 1, 2, 0.6]], "taker YES means the resting order bought NO at the NO price")
ok(r["lows"] == [[1, "no", 3000]], "low goes to the NO side")
r = R([(61.5, 7000, 3000, 2, "no", False)])
ok(r["cells"] == [[0, "yes", 14, 1, 2, 1.4]] and r["lows"] == [[1, "yes", 7000]], "taker NO means the resting order bought YES")
ok(R([(60.9, 7000, 3000, 1, "no", False)])["lows"] == [], "nothing in the first second")
ok(R([(61.0, 7000, 3000, 1, "no", False)])["lows"] == [[1, "yes", 7000]], "one second counts")
ok(R([(119.999, 7000, 3000, 1, "no", False)])["lows"][0][0] == 1, "just before the next decision")
ok(R([(120.0, 7000, 3000, 1, "no", False)])["lows"] == [], "at the next decision the order is gone")
ok(R([(59, 7000, 3000, 1, "no", False)])["lows"] == [], "before the first decision")
ok(R([(839.9, 7000, 3000, 1, "no", False)])["lows"][0][0] == 13, "last order")
ok(R([(841.5, 7000, 3000, 1, "no", False)])["lows"] == [], "final minute has no order")
ok(R([(841.5, 7000, 3000, 1, "no", False)])["cells"][0][0] == 2, "final minute still counts for the group")
ok(R([(10, 6000, 4000, 1, "no", False)])["cells"][0][2] == 12 and R([(10, 5990, 4010, 1, "no", False)])["cells"][0][2] == 11, "60 cents edge")
ok(R([(901, 6000, 4000, 1, "no", False)])["outside"] == 1 and R([(5, 6000, 4000, 1, "no", True)])["blocks"] == 1, "outside and block trades left out")
ok(R([(130, 7000, 3000, 1, "no", False), (140, 6500, 3500, 1, "no", False)])["lows"] == [[2, "yes", 6500]], "lowest price kept")
for q, e in (((6000, 6100), ("yes", 6000)), ((5990, 6100), None), ((9500, 9600), ("yes", 9500)), ((9510, 9600), None), ((3000, 4000), None),
             ((3600, 4000), ("no", 6000)), ((3600, 4010), None), ((400, 500), ("no", 9500)), ((6000, 6500), ("yes", 6000)), ((6000, 6510), None),
             ((0, 300), None), ((7000, 7000), None), ((9500, 10000), None), ((None, 7000), None), ((float("nan"), 7000), None)):
    ok(s.choose(*q) == e, f"choose {q}")
Q = {1: (7000, 7100), 2: (6800, 6900)}
ok(s.run_market(Q, {(1, "yes"): 7000})[0] is None, "a trade at the price does not fill the back of the queue")
ok(s.run_market(Q, {(1, "yes"): 7000}, True)[0] == (1, "yes", 7000), "it fills the front")
ok(s.run_market(Q, {(1, "yes"): 6990, (2, "yes"): 6000}) == ((1, "yes", 7000), 1), "first fill only")
ok(s.run_market(Q, {(1, "no"): 100})[0] is None, "the other side's trades do not fill")
ok(s.run_market({14: (7000, 7100)}, {(14, "yes"): 100})[0] is None, "no order after minute 13")

def world(edge, seed, per_day=40, days=200):
    """A price that follows a fair random walk to 0 or 1; `edge` sells the favourite below fair value."""
    g = np.random.default_rng(seed); M, C, E, L = [], [], [], []
    from math import erf, sqrt
    phi = np.vectorize(lambda z: 0.5 * (1 + erf(z / sqrt(2))))
    sub = 15
    for d in range(days):
        date = str(np.datetime64("2026-01-02") + np.timedelta64(d, "D"))
        w = np.cumsum(g.normal(size=(per_day, 900 // sub)), axis=1)
        T = 900 // sub; left = np.arange(T - 1, -1, -1)
        fair = np.where(left > 0, phi(w / np.sqrt(np.maximum(left, 1e-9))), w > 0)
        for i in range(per_day):
            t = f"X{d}-{i}"; M.append((t, date, d * 10000 + i, "yes" if w[i, -1] > 0 else "no"))
            p = np.clip(fair[i] - edge * np.sign(fair[i] - .5), .011, .989)
            bid = np.floor(p * 100 - .5) / 100; ask = bid + .01
            tr = []
            for j in range(T):
                if not 0.01 <= bid[j] <= 0.98: continue
                tt = (j + 1) * sub - .5
                b4, a4 = int(round(bid[j] * 1e4)), int(round(ask[j] * 1e4))
                tr += [(tt, b4, 10000 - b4, 5, "no", False), (tt, a4, 10000 - a4, 5, "yes", False)]
            r = f.reduce_trades(tr, 0, 900)
            E += [(t, *x) for x in r["cells"]]; L += [(t, *x) for x in r["lows"]]
            C += [(t, 60 * k, int(round(bid[60 * k // sub - 1] * 1e4)), int(round(ask[60 * k // sub - 1] * 1e4))) for k in range(1, 16)]
    return (pd.DataFrame(M, columns=["ticker", "date", "close_ts", "result"]), pd.DataFrame(C, columns=["ticker", "off", "bid", "ask"]),
            pd.DataFrame(E, columns=["ticker", "block", "side", "band", "trades", "contracts", "cost"]), pd.DataFrame(L, columns=["ticker", "k", "side", "low"]))
for edge, want in ((0.0, "FAIL"), (0.08, "PASS")):
    r, _, _ = s.study(*world(edge, 7))
    for k in ("7a", "7b"):
        print(f"edge {edge}: {k} bets {r[k]['bets']} avg {r[k]['avg_daily_cents']:+.2f}c t {r[k]['t']:.2f} {r[k]['verdict']}")
        ok(r[k]["verdict"] == want, f"{k} in world {edge}")
print(n[0], "checks passed; bars", s.BARS)
