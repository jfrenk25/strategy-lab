"""Study 4 checks on the real data, run before the one test run.

Coverage, units, time alignment and look-ahead. It never puts a Kalshi price next to an outcome.
One check uses outcomes without prices: whether each market's Kalshi result agrees with
Coinbase's price at 17:00 ET against the strike (it should, except for strikes within a few
dollars of the price, since Kalshi settles on CF Benchmarks' index instead).

  python predict/crypto/study4_datacheck.py     # writes predict/crypto/out/study4_datacheck.json
"""
from __future__ import annotations

import datetime as dt
import json
import os
import random
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import study4 as s4  # noqa: E402


def main():
    os.makedirs(s4.OUT, exist_ok=True)
    rep = {}
    m = pd.read_csv(os.path.join(s4.DATA, "markets.csv"))
    m["event_date"] = pd.to_datetime(m["event_date"]).dt.date
    missing = json.load(open(os.path.join(s4.DATA, "missing_events.json")))
    rep["markets"] = {"rows": int(len(m)), "events": int(m["event_ticker"].nunique()),
                      "first_event": str(m["event_date"].min()), "last_event": str(m["event_date"].max()),
                      "by_coin": m.groupby("coin").size().to_dict(), "strike_types": m["strike_type"].value_counts().to_dict(),
                      "sources": m["source"].value_counts().to_dict(), "events_not_found": len(missing),
                      "events_not_found_sample": missing[:12],
                      "markets_per_event": m.groupby("event_ticker").size().describe().round(1).to_dict()}

    blank = m["strike_type"].isna()
    tk = m["ticker"].str.extract(r"-T(\d+(?:\.\d+)?)$")[0].astype(float)
    known = ~blank
    rep["strikes"] = {"blank_in_archive": int(blank.sum()), "blank_results": m.loc[blank, "result"].value_counts().to_dict(),
                      "blank_dates": [str(m.loc[blank, "event_date"].min()), str(m.loc[blank, "event_date"].max())],
                      "blank_events": int(m.loc[blank, "event_ticker"].nunique()),
                      "with_fields": int(known.sum()),
                      "ticker_matches_field_within_0.0001": int(((tk - m["floor_strike"]).abs() < 1e-4)[known].sum())}
    m, _ = s4.fill_missing_strikes(m)

    spot = s4.hourly(os.path.join(s4.DATA, "spot.csv.gz"))
    dvol = s4.hourly(os.path.join(s4.DATA, "dvol.csv.gz"))
    for name, src in (("spot", spot), ("dvol", dvol)):
        rep[name] = {}
        for coin, d in src.items():
            ts = np.array(sorted(d))
            gaps = np.diff(ts)
            vals = np.array([d[t] for t in ts])
            rep[name][coin] = {"hours": int(len(ts)), "first": str(dt.datetime.fromtimestamp(int(ts[0]), dt.timezone.utc)),
                               "last": str(dt.datetime.fromtimestamp(int(ts[-1]), dt.timezone.utc)),
                               "gaps_over_1h": int((gaps > 3600).sum()), "longest_gap_h": float(gaps.max() / 3600),
                               "min": float(vals.min()), "median": float(np.median(vals)), "max": float(vals.max())}

    coins = sorted(m["coin"].unique())
    first = min(m["event_date"]) - dt.timedelta(days=s4.WINDOW_DAYS)
    daily = s4.daily_inputs(spot, dvol, coins, first, max(m["event_date"]))
    ev = daily[daily["date"] >= min(m["event_date"])]
    rep["daily_inputs"] = {coin: {"days": int(len(g)), "with_S": int(g["S"].notna().sum()), "with_v": int(g["v"].notna().sum()),
                                  "with_z": int(g["z"].notna().sum()), "z_sd": float(g["z"].std()),
                                  "z_share_beyond_3": float((g["z"].abs() > 3).mean())}
                           for coin, g in ev.groupby("coin")}

    # look-ahead: candles end at 12:00 ET; none after
    c = pd.read_csv(os.path.join(s4.DATA, "candles12.csv.gz"), usecols=["ticker", "end_ts"])
    m["snap"] = [s4.ny_ts(d, s4.SNAP_HOUR) for d in m["event_date"]]
    cc = c.merge(m[["ticker", "snap"]], on="ticker", how="left")
    rep["candles"] = {"rows": int(len(c)), "markets_with_any": int(c["ticker"].nunique()), "unknown_ticker": int(cc["snap"].isna().sum()),
                      "after_snapshot": int((cc["end_ts"] > cc["snap"]).sum()),
                      "markets_with_candle_at_12": int(cc.loc[cc["end_ts"] == cc["snap"], "ticker"].nunique())}
    rep["candle_fetch_errors"] = len(json.load(open(os.path.join(s4.DATA, "fetch_errors.json"))))

    # look-ahead: the 365-day window, rebuilt from scratch for random event days
    random.seed(7)
    days = sorted(set(m["event_date"]))
    worst = 0
    for d in random.sample(days, min(40, len(days))):
        for coin in coins:
            a = s4.past_moves(daily, coin, d)
            want = [r.z for r in daily.itertuples(index=False)
                    if r.coin == coin and d - dt.timedelta(days=365) <= r.date < d and pd.notna(r.z)]
            worst = max(worst, abs(len(a) - len(want)), float(np.max(np.abs(np.sort(a) - np.sort(want)))) if len(a) and len(a) == len(want) else 0)
    rep["lookahead_window"] = {"event_days_sampled": min(40, len(days)), "largest_difference": worst}

    # outcomes without prices: Kalshi's result vs Coinbase at 17:00 ET against the strike
    p17 = {(coin, d): s4.bar_ending(spot, coin, s4.ny_ts(d, s4.SETTLE_HOUR)) for coin, d in set(zip(m["coin"], m["event_date"]))}
    g = m[m["strike_type"] == "greater"].copy()
    g["p17"] = [p17[(coin, d)] for coin, d in zip(g["coin"], g["event_date"])]
    g = g[g["p17"].notna()]
    g["coinbase_says_yes"] = g["p17"] > g["floor_strike"]
    g["agree"] = g["coinbase_says_yes"] == (g["result"] == "yes")
    g["dist"] = (g["p17"] - g["floor_strike"]).abs() / g["p17"]
    rep["settlement_vs_coinbase"] = {
        "markets": int(len(g)), "agree": float(g["agree"].mean()),
        "disagree": int((~g["agree"]).sum()),
        "disagree_further_than_0.2pct": int(((~g["agree"]) & (g["dist"] > 0.002)).sum()),
        "events_with_any_disagreement": int(g.loc[~g["agree"], "event_ticker"].nunique())}

    with open(os.path.join(s4.OUT, "study4_datacheck.json"), "w") as f:
        json.dump(rep, f, indent=1, default=str)
    print(json.dumps(rep, indent=1, default=str))


if __name__ == "__main__":
    sys.exit(main())
