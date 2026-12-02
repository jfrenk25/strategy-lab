"""Prediction-lab Study 4: options-implied price vs Kalshi's daily crypto markets.

The rules are in predict/RULES.md (Study 4), written before the data was downloaded.
One run:  python predict/crypto/study4.py
Writes predict/crypto/out/study4_bets.csv, study4_markets.csv and study4_result.json.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "weather"))
import study2 as s2  # noqa: E402  (shared, tested pieces: fee and verdict)

DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "out")
NY = ZoneInfo("America/New_York")
SNAP_HOUR, SETTLE_HOUR = 12, 17
WINDOW_DAYS = 365
MIN_DAYS = 300
EDGE = 0.05
MAX_SPREAD = 0.10
FAR_Q, FAR_LO, FAR_HI = 0.02, 0.90, 0.98
BARS = {"4a": 2.9827038754885775, "4b": 3.023341439739154}


def ny_ts(day: dt.date, hour: int) -> int:
    return int(dt.datetime(day.year, day.month, day.day, hour, tzinfo=NY).timestamp())


def hourly(path: str) -> dict:
    """coin -> {hour start (UTC epoch): close}."""
    d = pd.read_csv(path)
    d = d[pd.to_numeric(d["close"], errors="coerce").notna()]
    return {c: dict(zip(g["ts"].astype(int), g["close"].astype(float))) for c, g in d.groupby("coin")}


def bar_ending(series: dict, coin: str, t_end: int):
    """Close of the hourly bar that ends at t_end (it starts one hour earlier)."""
    return series.get(coin, {}).get(t_end - 3600)


def daily_inputs(spot: dict, dvol: dict, coins, first: dt.date, last: dt.date) -> pd.DataFrame:
    rows = []
    for coin in coins:
        day = first
        while day <= last:
            s12 = bar_ending(spot, coin, ny_ts(day, SNAP_HOUR))
            p17 = bar_ending(spot, coin, ny_ts(day, SETTLE_HOUR))
            dv = bar_ending(dvol, coin, ny_ts(day, SNAP_HOUR))
            v = dv / 100.0 if dv is not None and dv > 0 else None
            z = math.log(p17 / s12) / v if (s12 and p17 and v) else None
            rows.append({"coin": coin, "date": day, "S": s12, "v": v, "z": z})
            day += dt.timedelta(days=1)
    return pd.DataFrame(rows)


def past_moves(daily: pd.DataFrame, coin: str, day: dt.date) -> np.ndarray:
    d = daily[(daily["coin"] == coin) & (daily["date"] < day) & (daily["date"] >= day - dt.timedelta(days=WINDOW_DAYS))]
    return d["z"].dropna().to_numpy(dtype=float)


def chance(strike_type, floor, cap, S: float, v: float, z: np.ndarray) -> float:
    """Share of past moves that would make YES win from today's price, in units of today's DVOL."""
    if strike_type == "greater":
        return float(np.mean(z > math.log(float(floor) / S) / v))
    if strike_type == "less":
        return float(np.mean(z < math.log(float(cap) / S) / v))
    if strike_type == "between":
        lo, hi = math.log(float(floor) / S) / v, math.log(float(cap) / S) / v
        return float(np.mean((z >= lo) & (z <= hi)))
    raise ValueError(strike_type)


def taker_bet(base: dict, rule: str, side: str, cost: float, yes_won: bool) -> dict:
    fee = s2.taker_fee(cost)
    win = yes_won if side == "yes" else not yes_won
    worse = min(cost + 0.01, 0.99)
    return {**base, "rule": rule, "side": side, "cost": cost, "fee": fee,
            "pnl": (1.0 if win else 0.0) - cost - fee,
            "pnl_worse": (1.0 if win else 0.0) - (cost + 0.01) - s2.taker_fee(worse)}


def rule_4a(m: pd.DataFrame) -> list:
    bets = []
    for r in m.itertuples(index=False):
        if not (pd.notna(r.yes_bid) and pd.notna(r.yes_ask) and r.yes_bid > 0 and r.yes_ask < 1
                and r.yes_ask > r.yes_bid and r.yes_ask - r.yes_bid <= MAX_SPREAD + 1e-9):
            continue
        base = {"ticker": r.ticker, "city": r.coin, "event_date": r.event_date, "q": r.q, "bid": r.yes_bid, "ask": r.yes_ask}
        no_cost = 1.0 - r.yes_bid
        if r.q - r.yes_ask - s2.taker_fee(r.yes_ask) >= EDGE:
            bets.append(taker_bet(base, "4a", "yes", r.yes_ask, bool(r.yes_won)))
        elif (1.0 - r.q) - no_cost - s2.taker_fee(no_cost) >= EDGE:
            bets.append(taker_bet(base, "4a", "no", no_cost, bool(r.yes_won)))
    return bets


def rule_4b(m: pd.DataFrame) -> list:
    bets = []
    for r in m.itertuples(index=False):
        if pd.isna(r.yes_bid) or r.q > FAR_Q:
            continue
        no_cost = 1.0 - r.yes_bid
        if FAR_LO - 1e-9 <= no_cost <= FAR_HI + 1e-9:
            base = {"ticker": r.ticker, "city": r.coin, "event_date": r.event_date, "q": r.q, "bid": r.yes_bid, "ask": r.yes_ask}
            bets.append(taker_bet(base, "4b", "no", no_cost, bool(r.yes_won)))
    return bets


def fill_missing_strikes(m: pd.DataFrame):
    """Kalshi's archive returned some markets without strike fields (Jan 17 to Feb 9, 2025, every one
    settled YES, so dropping them would drop only winners). The ticker states the strike:
    KXBTCD-25FEB0217-T96499.99 is 'above 96,499.99'."""
    m = m.copy()
    miss = m["strike_type"].isna() | (m["floor_strike"].isna() & m["cap_strike"].isna())
    if miss.any():
        tail = m.loc[miss, "ticker"].str.extract(r"-T(\d+(?:\.\d+)?)$")[0]
        if tail.isna().any():
            raise ValueError(f"cannot read the strike of {list(m.loc[miss, 'ticker'][tail.isna()])[:5]}")
        m.loc[miss, "strike_type"] = "greater"
        m.loc[miss, "floor_strike"] = tail.astype(float)
    return m, int(miss.sum())


def verdict(rule: str, b: pd.DataFrame) -> dict:
    s2.BARS[rule] = BARS[rule]          # Study 2's verdict code, with this study's bar
    return s2.verdict(rule, b)


def main():
    os.makedirs(OUT, exist_ok=True)
    m = pd.read_csv(os.path.join(DATA, "markets.csv"))
    m["event_date"] = pd.to_datetime(m["event_date"]).dt.date
    m, n_filled = fill_missing_strikes(m)
    candles = pd.read_csv(os.path.join(DATA, "candles12.csv.gz"))
    spot = hourly(os.path.join(DATA, "spot.csv.gz"))
    dvol = hourly(os.path.join(DATA, "dvol.csv.gz"))
    coins = sorted(m["coin"].unique())
    first = min(m["event_date"]) - dt.timedelta(days=WINDOW_DAYS)
    daily = daily_inputs(spot, dvol, coins, first, max(m["event_date"]))

    funnel = {"markets": int(len(m)), "strikes_read_from_ticker": n_filled}
    m["snap"] = [ny_ts(d, SNAP_HOUR) for d in m["event_date"]]
    c = candles.merge(m[["ticker", "snap"]], on="ticker")
    c = c[c["end_ts"] == c["snap"]].drop_duplicates("ticker")
    m = m.merge(c[["ticker", "yes_bid", "yes_ask"]], on="ticker", how="inner")
    funnel["with_12h_candle"] = int(len(m))
    m = m.merge(daily[["coin", "date", "S", "v"]].rename(columns={"date": "event_date"}), on=["coin", "event_date"], how="left")
    m = m[m["S"].notna() & m["v"].notna()].copy()
    funnel["with_price_and_dvol"] = int(len(m))
    moves = {(coin, d): past_moves(daily, coin, d) for coin, d in set(zip(m["coin"], m["event_date"]))}
    m["past_days"] = [len(moves[(coin, d)]) for coin, d in zip(m["coin"], m["event_date"])]
    m = m[m["past_days"] >= MIN_DAYS].copy()
    funnel["with_300_past_days"] = int(len(m))
    m["q"] = [chance(st, fl, cp, S, v, moves[(coin, d)]) for st, fl, cp, S, v, coin, d in
              zip(m["strike_type"], m["floor_strike"], m["cap_strike"], m["S"], m["v"], m["coin"], m["event_date"])]
    m["yes_won"] = (m["result"] == "yes").astype(int)
    m["mid"] = (m["yes_bid"] + m["yes_ask"]) / 2

    bets = pd.DataFrame(rule_4a(m) + rule_4b(m))
    bets.to_csv(os.path.join(OUT, "study4_bets.csv"), index=False)
    m[["ticker", "coin", "event_date", "strike_type", "floor_strike", "S", "v", "past_days", "q", "yes_bid", "yes_ask",
       "mid", "yes_won"]].to_csv(os.path.join(OUT, "study4_markets.csv"), index=False)

    a = m[m["yes_bid"].notna() & m["yes_ask"].notna() & (m["yes_bid"] > 0) & (m["yes_ask"] < 1)
          & (m["yes_ask"] > m["yes_bid"]) & (m["yes_ask"] - m["yes_bid"] <= MAX_SPREAD + 1e-9)]
    funnel["4a_quote_ok"] = int(len(a))
    result = {"funnel": funnel, "rules": {}, "calibration": s2.calibration(a),
              "markets_by_coin_4a": a.groupby("coin").size().to_dict(),
              "first_event": str(min(m["event_date"])) if len(m) else None,
              "last_event": str(max(m["event_date"])) if len(m) else None}
    result["calibration"]["options_q"] = result["calibration"].pop("forecast_q")
    for rule in ("4a", "4b"):
        b = bets[bets["rule"] == rule] if len(bets) else pd.DataFrame()
        result["rules"][rule] = verdict(rule, b)
    with open(os.path.join(OUT, "study4_result.json"), "w") as f:
        json.dump(result, f, indent=2, default=str)
    print(json.dumps({"funnel": funnel, **{k: {kk: v.get(kk) for kk in ("bets", "days", "mean_per_contract", "t_daily", "bar", "verdict")}
                                           for k, v in result["rules"].items()}}, indent=1, default=str))


if __name__ == "__main__":
    sys.exit(main())
