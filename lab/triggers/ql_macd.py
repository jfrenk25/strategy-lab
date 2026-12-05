"""MACD crossing its signal line.

Source: quantleak.zip/strategies, entry 23 "MACD cross" (citing Wikipedia, "MACD"), sent by Jeff on 2026-12-04. The page
states MACD = EMA(12) - EMA(26), signal = EMA(9) of MACD, long when MACD crosses above the signal line; 12, 26 and 9
are the common setting.
Kept: those lengths; EMA with alpha = 2 / (n + 1) started from the first close (recursive, no look-ahead).
Changed: 1-hour bars; +1 when MACD crosses above its signal line, -1 when it crosses below.
Caution: an indicator crossover on price alone, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_macd",
    source="quantleak.zip/strategies entry 23 (MACD cross), citing Wikipedia 'MACD'; 12, 26, 9",
    summary="+1 when MACD (EMA 12 minus EMA 26) crosses above its 9-bar EMA signal line; -1 when it crosses below.",
    variants=[{"fast": 12, "slow": 26, "sig": 9}],
    timed=False,
)


def event(df, p):
    c = df["close"]
    macd = c.ewm(span=int(p["fast"]), adjust=False).mean() - c.ewm(span=int(p["slow"]), adjust=False).mean()
    sig = macd.ewm(span=int(p["sig"]), adjust=False).mean()
    d = (macd - sig).to_numpy(); dp = np.r_[np.nan, d[:-1]]
    warm = np.arange(len(d)) >= int(p["slow"]) + int(p["sig"])     # skip the start-up bars
    return np.where(warm & (d > 0) & (dp <= 0), 1, np.where(warm & (d < 0) & (dp >= 0), -1, 0))
