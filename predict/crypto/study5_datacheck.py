"""Study 5a checks on the real data, run before the one test run.

Strikes from tickers against the strike fields, time alignment and look-ahead. It never puts a Kalshi
price next to an outcome. One check uses outcomes without prices: whether each range market's result
agrees with Coinbase's 17:00 ET price.

  python predict/crypto/study5_datacheck.py     # writes predict/crypto/out/study5a_datacheck.json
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
import study5 as s5  # noqa: E402


def main():
    os.makedirs(s5.OUT, exist_ok=True)
    rep = {}
    m = pd.read_csv(os.path.join(s5.DATA5, "markets.csv"))
    m["event_date"] = pd.to_datetime(m["event_date"]).dt.date
    missing = json.load(open(os.path.join(s5.DATA5, "missing_events.json")))
    blank = m["strike_type"].isna()
    rep["markets"] = {"rows": int(len(m)), "events": int(m["event_ticker"].nunique()), "by_coin": m.groupby("coin").size().to_dict(),
                      "first_event": str(m["event_date"].min()), "last_event": str(m["event_date"].max()),
                      "strike_types": m["strike_type"].value_counts(dropna=False).to_dict(), "events_not_found": len(missing),
                      "events_not_found_list": missing[:12],
                      "markets_per_event": m.groupby("event_ticker").size().describe().round(1).to_dict(),
                      "yes_per_event": m.groupby("event_ticker")["result"].apply(lambda s: int((s == "yes").sum())).value_counts().to_dict()}
    rep["blank_strikes"] = {"rows": int(blank.sum()), "results": m.loc[blank, "result"].value_counts().to_dict(),
                            "dates": [str(m.loc[blank, "event_date"].min()), str(m.loc[blank, "event_date"].max())],
                            "kinds": m.loc[blank, "ticker"].str.extract(r"-([BT])\d")[0].value_counts().to_dict()}

    # the ticker against the strike fields, for every market that has them
    k = m["ticker"].str.extract(r"-([BT])(\d+(?:\.\d+)?)$")
    m["_k"], m["_v"] = k[0], k[1].astype(float)
    b = m[(m["strike_type"] == "between")]
    w = b["cap_strike"] - b["floor_strike"] + 0.01
    centre_ok = ((b["floor_strike"] + w / 2) - b["_v"]).abs() < 1e-6
    tails = m[m["strike_type"].isin(["less", "greater"])]
    tail_val = np.where(tails["strike_type"] == "greater", tails["floor_strike"], tails["cap_strike"])
    hi_c = m[m["_k"] == "B"].groupby("event_ticker")["_v"].max()
    lo_c = m[m["_k"] == "B"].groupby("event_ticker")["_v"].min()
    side_ok = np.where(tails["strike_type"] == "greater", tails["_v"].values > hi_c.reindex(tails["event_ticker"]).values,
                       tails["_v"].values < lo_c.reindex(tails["event_ticker"]).values)
    rep["ticker_vs_fields"] = {"brackets": int(len(b)), "bracket_centre_matches": int(centre_ok.sum()),
                               "bracket_widths": w.round(2).value_counts().head(8).to_dict(),
                               "tails": int(len(tails)), "tail_value_matches": int((np.abs(tails["_v"].values - tail_val) < 1e-6).sum()),
                               "tail_on_the_right_side": int(side_ok.sum())}
    m, _ = s5.fill_range_strikes(m.drop(columns=["_k", "_v"]))

    # outcomes without prices: Kalshi's result vs Coinbase at 17:00 ET
    spot = s4.hourly(os.path.join(s5.DATA, "spot.csv.gz"))
    m["p17"] = [s4.bar_ending(spot, c, s4.ny_ts(d, s4.SETTLE_HOUR)) for c, d in zip(m["coin"], m["event_date"])]
    g = m[m["p17"].notna()].copy()
    says = np.where(g["strike_type"] == "between", (g["p17"] >= g["floor_strike"]) & (g["p17"] <= g["cap_strike"]),
                    np.where(g["strike_type"] == "greater", g["p17"] > g["floor_strike"], g["p17"] < g["cap_strike"]))
    g["agree"] = says == (g["result"] == "yes")
    edge = np.nanmin(np.vstack([(g["p17"] - g["floor_strike"]).abs().values, (g["p17"] - g["cap_strike"]).abs().values]), axis=0) / g["p17"].values
    rep["settlement_vs_coinbase"] = {"markets": int(len(g)), "agree": float(g["agree"].mean()), "disagree": int((~g["agree"]).sum()),
                                     "disagree_further_than_0.2pct_from_an_edge": int(((~g["agree"].values) & (edge > 0.002)).sum())}

    # look-ahead: candles end at 12:00 ET; the window ends the day before
    c = pd.read_csv(os.path.join(s5.DATA5, "candles12.csv.gz"), usecols=["ticker", "end_ts"])
    m["snap"] = [s4.ny_ts(d, s4.SNAP_HOUR) for d in m["event_date"]]
    cc = c.merge(m[["ticker", "snap"]], on="ticker", how="left")
    rep["candles"] = {"rows": int(len(c)), "unknown_ticker": int(cc["snap"].isna().sum()), "after_snapshot": int((cc["end_ts"] > cc["snap"]).sum()),
                      "markets_with_candle_at_12": int(cc.loc[cc["end_ts"] == cc["snap"], "ticker"].nunique())}
    rep["candle_fetch_errors"] = len(json.load(open(os.path.join(s5.DATA5, "fetch_errors.json"))))
    dvol = s4.hourly(os.path.join(s5.DATA, "dvol.csv.gz"))
    coins = sorted(m["coin"].unique())
    daily = s4.daily_inputs(spot, dvol, coins, min(m["event_date"]) - dt.timedelta(days=365), max(m["event_date"]))
    random.seed(7)
    worst = 0
    for d in random.sample(sorted(set(m["event_date"])), 30):
        for coin in coins:
            a = s4.past_moves(daily, coin, d)
            want = [r.z for r in daily.itertuples(index=False) if r.coin == coin and d - dt.timedelta(days=365) <= r.date < d and pd.notna(r.z)]
            worst = max(worst, abs(len(a) - len(want)))
    rep["lookahead_window"] = {"event_days_sampled": 30, "largest_count_difference": worst}

    with open(os.path.join(s5.OUT, "study5a_datacheck.json"), "w") as f:
        json.dump(rep, f, indent=1, default=str)
    print(json.dumps(rep, indent=1, default=str))


if __name__ == "__main__":
    sys.exit(main())
