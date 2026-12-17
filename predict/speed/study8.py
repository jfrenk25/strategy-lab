"""Study 8 verdicts from the per-market totals. One run. Rules: predict/RULES.md (Study 8)."""
import json, math, os, sys
from statistics import NormalDist
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from sim8 import TESTS
BAR = NormalDist().inv_cdf(1 - 0.01 / 86)
def verdict(x):                                  # x: date, fills, contracts, profit (hundredths of a cent)
    g = x.groupby("date")[["contracts", "profit"]].sum(); g = g[g.contracts > 0].sort_index(); v = g.profit / g.contracts / 100
    n, h = len(v), len(v) // 2
    if n < 3: return None, v
    mon = v.index.str[:7]; best = g.profit.groupby(mon).sum().idxmax(); se = v.std(ddof=1) / math.sqrt(n)
    r = dict(fills=int(x.fills.sum()), orders=int(x.orders.sum()), days=n, avg=v.mean(), se=se, t=v.mean() / se if se > 0 else 0.0, pooled=g.profit.sum() / g.contracts.sum() / 100,
             h1=v.iloc[:h].mean(), h2=v.iloc[h:].mean(), without_best=v[mon != best].mean())
    c = [r["fills"] >= 300 and n >= 60, r["avg"] > 0 and r["t"] >= BAR, r["h1"] > 0 and r["h2"] > 0, r["avg"] > 1, r["without_best"] > 0]
    r["checks"] = c; r["verdict"] = "PASS" if all(c) else "FAIL"
    return {k: (round(float(z), 4) if isinstance(z, float) else z) for k, z in r.items()}, v
def study(markets, totals):
    t = totals.merge(markets[["ticker", "date"]], on="ticker"); out, daily = {}, {}
    for i, name in enumerate(TESTS):
        r, v = verdict(t[t.test == i]); key = "/".join(map(str, name)); out[key] = r; daily[name] = v
    speed = {}
    for a, q in dict.fromkeys((a, q) for a, _, q in TESTS):
        d = (daily[a, 0.05, q] - daily[a, 5.0, q]).dropna()
        if len(d) > 2: se = d.std(ddof=1) / math.sqrt(len(d)); speed[f"{a}/{q}"] = dict(gain=round(float(d.mean()), 3), se=round(float(se), 3), matters=bool(d.mean() > 2 * se))
    return dict(bar=BAR, tests=out, speed=speed)
if __name__ == "__main__":
    o = os.path.join(HERE, "out", "study8_result.json")
    if os.path.exists(o): sys.exit("Study 8 has already run. One run only.")
    D = os.path.join(HERE, "data"); r = study(pd.read_csv(os.path.join(D, "markets.csv")), pd.read_csv(os.path.join(D, "totals.csv.gz")))
    os.makedirs(os.path.dirname(o), exist_ok=True); json.dump(r, open(o, "w"), indent=1, default=bool)
    print("bar", round(r["bar"], 2))
    for k, v in r["tests"].items(): print(f"{k:16s}", v and {z: v[z] for z in ("orders", "fills", "days", "avg", "se", "t", "h1", "h2", "without_best", "verdict")})
    print(json.dumps(r["speed"], default=bool))
