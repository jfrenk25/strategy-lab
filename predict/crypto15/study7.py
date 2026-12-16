"""Prediction-lab Study 7: resting orders on Kalshi's 15-minute bitcoin markets.
Rules: predict/RULES.md (Study 7), written before the data was downloaded.  One run:
  python predict/crypto15/study7.py
"""
from __future__ import annotations

import json, math, os, sys
from statistics import NormalDist

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, OUT = os.path.join(HERE, "data"), os.path.join(HERE, "out")
BARS = {"7a": NormalDist().inv_cdf(1 - 0.01 / 13), "7b": NormalDist().inv_cdf(1 - 0.01 / 14)}
LO, HI, MAX_SPREAD, LAST_K = 6000, 9500, 500, 13


def choose(bid, ask):
    """(side, price) to rest, or None. Prices in hundredths of a cent."""
    if bid is None or ask is None or not (bid == bid and ask == ask):
        return None
    if not (bid > 0 and ask < 10000 and ask > bid and ask - bid <= MAX_SPREAD):
        return None
    if LO <= bid <= HI:
        return "yes", int(bid)
    if LO <= 10000 - ask <= HI:
        return "no", int(10000 - ask)
    return None


def run_market(quotes: dict, lows: dict, touch=False):
    """First fill (k, side, price) and the number of orders placed."""
    placed = 0
    for k in range(1, LAST_K + 1):
        o = choose(*quotes.get(k, (None, None)))
        if o is None:
            continue
        placed += 1
        low = lows.get((k, o[0]))
        if low is not None and (low <= o[1] if touch else low < o[1]):
            return (k, *o), placed
    return None, placed


def fills(markets, candles, lows, touch=False):
    q, l = {}, {}
    for t, off, b, a in candles[["ticker", "off", "bid", "ask"]].itertuples(index=False):
        if off % 60 == 0:
            q.setdefault(t, {})[off // 60] = (b, a)
    for t, k, s, low in lows[["ticker", "k", "side", "low"]].itertuples(index=False):
        l.setdefault(t, {})[(k, s)] = low
    rows, placed = [], 0
    for t, d, res in markets[["ticker", "date", "result"]].itertuples(index=False):
        f, p = run_market(q.get(t, {}), l.get(t, {}), touch)
        placed += p
        if f:
            rows.append((t, d, f[0], f[1], f[2] / 10000, int(f[1] == res)))
    df = pd.DataFrame(rows, columns=["ticker", "date", "k", "side", "price", "win"])
    df["profit"] = df["win"] - df["price"]
    return df, placed


def group(markets, cells, lo_band=LO // 500):
    c = cells.merge(markets[["ticker", "date", "result"]], on="ticker")
    c["profit"] = c["contracts"] * (c["side"] == c["result"]) - c["cost"]
    return c[c["band"] >= lo_band] if lo_band else c


def verdict(days: pd.DataFrame, bets: int, bar: float) -> dict:
    """days: index date, columns profit and size. The daily number is profit / size."""
    x = (days["profit"] / days["size"]).sort_index()
    n, h = len(x), len(x) // 2
    t = float(x.mean() / (x.std(ddof=1) / math.sqrt(n))) if n > 2 and x.std(ddof=1) > 0 else 0.0
    mon = pd.Series([d[:7] for d in x.index], index=x.index)
    best = days["profit"].groupby(mon).sum().idxmax()
    r = {"bets": int(bets), "days": n, "avg_daily_cents": 100 * float(x.mean()),
         "avg_per_contract_cents": 100 * float(days["profit"].sum() / days["size"].sum()), "t": t, "bar": bar,
         "first_half_cents": 100 * float(x.iloc[:h].mean()), "second_half_cents": 100 * float(x.iloc[h:].mean()),
         "one_cent_worse": 100 * float(x.mean()) - 1, "best_month": best,
         "without_best_month": 100 * float(x[mon != best].mean())}
    r["checks"] = {"enough": bets >= 300 and n >= 60, "t": r["avg_daily_cents"] > 0 and t >= bar,
                   "halves": r["first_half_cents"] > 0 and r["second_half_cents"] > 0,
                   "worse_costs": r["one_cent_worse"] > 0, "without_best_month": r["without_best_month"] > 0}
    r["verdict"] = "PASS" if all(r["checks"].values()) else "FAIL"
    return r


def daily(df):
    return df.groupby("date")["profit"].agg(profit="sum", size="count")


def study(markets, candles, cells, lows):
    g = group(markets, cells)
    da = g.groupby("date").agg(profit=("profit", "sum"), size=("contracts", "sum"))
    fb, placed = fills(markets, candles, lows)
    ft, placed_t = fills(markets, candles, lows, touch=True)
    res = {"markets": len(markets), "7a": verdict(da, g["ticker"].nunique(), BARS["7a"]),
           "7b": verdict(daily(fb), len(fb), BARS["7b"]),
           "reported": {"7b_orders": placed, "7b_avg_price": float(fb["price"].mean()), "7b_win_rate": float(fb["win"].mean())}}
    v = verdict(daily(ft), len(ft), BARS["7b"]); v.pop("verdict"); v.pop("checks")
    res["reported"]["first_in_queue"] = {**v, "orders": placed_t, "avg_price": float(ft["price"].mean()), "win_rate": float(ft["win"].mean())}
    cum = fb.merge(markets[["ticker", "close_ts"]], on="ticker").sort_values("close_ts")["profit"].cumsum()
    res["reported"]["7b_worst_drop_contracts"] = float((cum.cummax().clip(lower=0) - cum).max())
    allc = group(markets, cells, 0)
    def tab(by, f):
        a = f.groupby(by).agg(contracts=("contracts", "sum"), cost=("cost", "sum"), profit=("profit", "sum"))
        return {str(k): {"contracts": round(r.contracts), "avg_price": round(r.cost / r.contracts, 4), "profit_cents": round(100 * r.profit / r.contracts, 3)} for k, r in a.iterrows()}
    res["reported"]["group_by_band"] = tab("band", allc)
    res["reported"]["7a_by_five_minutes"] = tab("block", g)
    res["reported"]["7a_by_month"] = tab(g["date"].str[:7], g)
    for nm, f in (("7b_by_month", fb), ("first_in_queue_by_month", ft)):
        res["reported"][nm] = {m: {"fills": len(x), "profit_cents": round(100 * x["profit"].mean(), 3)} for m, x in f.groupby(f["date"].str[:7])}
    return res, da, fb


def load():
    r = lambda n: pd.read_csv(os.path.join(DATA, n))
    return r("markets.csv"), r("candles.csv.gz"), r("cells.csv.gz"), r("lows.csv.gz")


if __name__ == "__main__":
    out = os.path.join(OUT, "study7_result.json")
    if os.path.exists(out):
        sys.exit("Study 7 has already run. One run only.")
    m, ca, ce, lo = load()
    have = set(pd.read_csv(os.path.join(DATA, "counts.csv.gz"))["ticker"])
    m = m[m["ticker"].isin(have)]
    res, da, fb = study(m, ca, ce, lo)
    os.makedirs(OUT, exist_ok=True)
    json.dump(res, open(out, "w"), indent=1)
    da.to_csv(os.path.join(OUT, "study7a_days.csv"))
    fb.to_csv(os.path.join(OUT, "study7b_fills.csv.gz"), index=False)
    print(json.dumps(res, indent=1))
