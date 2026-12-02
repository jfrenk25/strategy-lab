"""Prediction-lab Study 5a: rule 4b, unchanged, on Kalshi's crypto range markets.

The rules are in predict/RULES.md (Study 5), written before the data was downloaded.
One run:  python predict/crypto/study5.py
Reads the range markets from predict/crypto/data5/ and DVOL and Coinbase prices from predict/crypto/data/.
Writes predict/crypto/out/study5a_bets.csv, study5a_markets.csv and study5a_result.json.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import study4 as s4  # noqa: E402  (the chance, the fee and the verdict, unchanged)

s2 = s4.s2
DATA5 = os.path.join(HERE, "data5")
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "out")
BAR = 3.058804356459086
RULE = "5a"


def fill_range_strikes(m: pd.DataFrame):
    """Strikes the archive left blank, read from the ticker: B<centre> is the bracket of the event's
    width around that centre; T<value> is the tail at that end of the event."""
    m = m.copy()
    m["_kind"] = m["ticker"].str.extract(r"-([BT])\d")[0]
    m["_num"] = pd.to_numeric(m["ticker"].str.extract(r"-[BT](\d+(?:\.\d+)?)$")[0], errors="coerce")
    miss = m["strike_type"].isna() | (m["floor_strike"].isna() & m["cap_strike"].isna())
    if miss.any():
        have = m[~miss & (m["strike_type"] == "between")]
        width = (have["cap_strike"] - have["floor_strike"] + 0.01).round(2).groupby(have["event_ticker"]).agg(lambda s: s.mode().iloc[0])
        centres = m[m["_kind"] == "B"].groupby("event_ticker")["_num"]
        hi, lo = centres.max(), centres.min()
        for i in m.index[miss]:
            e, k, v = m.at[i, "event_ticker"], m.at[i, "_kind"], m.at[i, "_num"]
            if k == "B" and e in width.index:
                w = float(width[e])
                m.loc[i, ["strike_type", "floor_strike", "cap_strike"]] = ["between", round(v - w / 2, 2), round(v + w / 2 - 0.01, 2)]
            elif k == "T" and e in hi.index and v > hi[e]:
                m.loc[i, ["strike_type", "floor_strike", "cap_strike"]] = ["greater", v, np.nan]
            elif k == "T" and e in lo.index and v < lo[e]:
                m.loc[i, ["strike_type", "floor_strike", "cap_strike"]] = ["less", np.nan, v]
    still = m["strike_type"].isna()
    if still.any():
        raise ValueError(f"cannot read the strike of {list(m.loc[still, 'ticker'])[:5]}")
    return m.drop(columns=["_kind", "_num"]), int(miss.sum())


def rule_5a(m: pd.DataFrame) -> list:
    bets = []
    for r in m.itertuples(index=False):
        if pd.isna(r.yes_bid) or r.q > s4.FAR_Q:
            continue
        no_cost = 1.0 - r.yes_bid
        if s4.FAR_LO - 1e-9 <= no_cost <= s4.FAR_HI + 1e-9:
            base = {"ticker": r.ticker, "city": r.coin, "event_date": r.event_date, "q": r.q, "bid": r.yes_bid, "ask": r.yes_ask}
            bets.append(s4.taker_bet(base, RULE, "no", no_cost, bool(r.yes_won)))
    return bets


def main():
    os.makedirs(OUT, exist_ok=True)
    m = pd.read_csv(os.path.join(DATA5, "markets.csv"))
    m["event_date"] = pd.to_datetime(m["event_date"]).dt.date
    m, n_filled = fill_range_strikes(m)
    candles = pd.read_csv(os.path.join(DATA5, "candles12.csv.gz"))
    spot = s4.hourly(os.path.join(DATA, "spot.csv.gz"))
    dvol = s4.hourly(os.path.join(DATA, "dvol.csv.gz"))
    coins = sorted(m["coin"].unique())
    first = min(m["event_date"]) - dt.timedelta(days=s4.WINDOW_DAYS)
    daily = s4.daily_inputs(spot, dvol, coins, first, max(m["event_date"]))

    funnel = {"markets": int(len(m)), "strikes_read_from_ticker": n_filled}
    m["snap"] = [s4.ny_ts(d, s4.SNAP_HOUR) for d in m["event_date"]]
    c = candles.merge(m[["ticker", "snap"]], on="ticker")
    c = c[c["end_ts"] == c["snap"]].drop_duplicates("ticker")
    m = m.merge(c[["ticker", "yes_bid", "yes_ask"]], on="ticker", how="inner")
    funnel["with_12h_candle"] = int(len(m))
    m = m.merge(daily[["coin", "date", "S", "v"]].rename(columns={"date": "event_date"}), on=["coin", "event_date"], how="left")
    m = m[m["S"].notna() & m["v"].notna()].copy()
    funnel["with_price_and_dvol"] = int(len(m))
    moves = {(coin, d): s4.past_moves(daily, coin, d) for coin, d in set(zip(m["coin"], m["event_date"]))}
    m["past_days"] = [len(moves[(coin, d)]) for coin, d in zip(m["coin"], m["event_date"])]
    m = m[m["past_days"] >= s4.MIN_DAYS].copy()
    funnel["with_300_past_days"] = int(len(m))
    m["q"] = [s4.chance(st, fl, cp, S, v, moves[(coin, d)]) for st, fl, cp, S, v, coin, d in
              zip(m["strike_type"], m["floor_strike"], m["cap_strike"], m["S"], m["v"], m["coin"], m["event_date"])]
    m["yes_won"] = (m["result"] == "yes").astype(int)
    m["mid"] = (m["yes_bid"] + m["yes_ask"]) / 2

    bets = pd.DataFrame(rule_5a(m))
    bets.to_csv(os.path.join(OUT, "study5a_bets.csv"), index=False)
    m[["ticker", "coin", "event_date", "strike_type", "floor_strike", "cap_strike", "S", "v", "past_days", "q", "yes_bid",
       "yes_ask", "mid", "yes_won"]].to_csv(os.path.join(OUT, "study5a_markets.csv"), index=False)
    a = m[m["yes_bid"].notna() & m["yes_ask"].notna() & (m["yes_bid"] > 0) & (m["yes_ask"] < 1)
          & (m["yes_ask"] > m["yes_bid"]) & (m["yes_ask"] - m["yes_bid"] <= s4.MAX_SPREAD + 1e-9)]
    funnel["quote_ok_for_calibration"] = int(len(a))
    s2.BARS[RULE] = BAR
    result = {"funnel": funnel, "rule": s2.verdict(RULE, bets if len(bets) else pd.DataFrame()),
              "calibration": s2.calibration(a), "strike_types": m["strike_type"].value_counts().to_dict(),
              "first_event": str(min(m["event_date"])) if len(m) else None,
              "last_event": str(max(m["event_date"])) if len(m) else None}
    result["calibration"]["options_q"] = result["calibration"].pop("forecast_q")
    with open(os.path.join(OUT, "study5a_result.json"), "w") as f:
        json.dump(result, f, indent=2, default=str)
    r = result["rule"]
    print(json.dumps({"funnel": funnel, RULE: {k: r.get(k) for k in ("bets", "days", "mean_per_contract", "t_daily", "bar", "verdict")}},
                     indent=1, default=str))


if __name__ == "__main__":
    sys.exit(main())
