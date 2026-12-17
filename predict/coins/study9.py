"""Study 9 verdicts. One run. Rules: predict/RULES.md (Study 9)."""
import json, os, sys
from statistics import NormalDist
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "speed"))
import study8; from sim8 import TESTS
BAR = NormalDist().inv_cdf(1 - 0.01 / 94); study8.BAR = BAR
def study(m, t):
    t = t.assign(orders=0).merge(m[["ticker", "coin", "date"]], on="ticker"); out = {}
    for coin in ("BTC", "ETH", "SOL", "XRP"):
        nm = (m.coin == coin).sum(); nd = m[m.coin == coin].date.nunique()
        for q in ("first", "last"):
            for d in (.05, .25, 1., 5.):
                x = t[(t.coin == coin) & (t.test == TESTS.index(("M3", d, q)))]; r, _ = study8.verdict(x); r.pop("orders")
                if d != .25: r.pop("verdict"); r.pop("checks")
                else: r["by_month"] = {k: round(g.profit.sum() / g.contracts.sum() / 100, 2) for k, g in x.groupby(x.date.str[:7])}
                r["fills_per_market"] = round(len(x) and r["fills"] / nm, 1); r["markets"] = int(nm); r["dollars_per_day_96_markets"] = round(x.profit.sum() / 1e4 / nm * 96, 2)
                out[f"{coin}/{q}/{d}"] = r
    go = {c: bool(out[f"{c}/first/0.25"]["avg"] > 0 and out[f"{c}/first/0.25"]["t"] >= 2 and out[f"{c}/last/0.25"]["avg"] >= -.5) for c in ("BTC", "ETH", "SOL", "XRP")}
    return dict(bar=BAR, go=go, tests=out)
if __name__ == "__main__":
    o = os.path.join(HERE, "out", "study9_result.json")
    if os.path.exists(o): sys.exit("Study 9 has already run. One run only.")
    r = study(pd.read_csv(os.path.join(HERE, "data", "markets.csv")), pd.read_csv(os.path.join(HERE, "data", "totals.csv.gz"))); s = json.dumps(r, indent=1, default=bool)
    os.makedirs(os.path.dirname(o), exist_ok=True); open(o, "w").write(s)
    print("bar", round(BAR, 3), "go", r["go"])
    for k, v in r["tests"].items(): print(f"{k:15s}", {z: v[z] for z in ("fills", "days", "avg", "se", "t", "pooled", "h1", "h2", "without_best", "fills_per_market", "dollars_per_day_96_markets", "verdict", "checks") if z in v})
    for c in r["go"]: print(c, r["tests"][f"{c}/first/0.25"]["by_month"], r["tests"][f"{c}/last/0.25"]["by_month"])
