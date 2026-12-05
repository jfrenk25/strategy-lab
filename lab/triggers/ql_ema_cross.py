"""Exponential moving-average cross, 50 over 200 bars.

Source: quantleak.zip/strategies, entry 22 "Exponential-average cross" (citing Wikipedia, "Exponential smoothing"),
sent by Jeff on 2026-12-04. The page states EMA(t) = alpha * P(t) + (1 - alpha) * EMA(t-1), alpha = 2 / (n + 1), long
when the faster EMA crosses above the slower, and calls it "the same cross as a simple average".
Kept: alpha = 2 / (n + 1), started from the first close. The page gives no lengths; we use entry 21's 50 and 200 since
the page calls it the same cross. Changed: 1-hour bars; +1 on the cross up, -1 on the cross down; no event in the
first 200 bars.
Caution: a moving-average crossover, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_ema_cross",
    source="quantleak.zip/strategies entry 22 (Exponential-average cross), citing Wikipedia 'Exponential smoothing'; 50 and 200 bars as in entry 21",
    summary="+1 when the 50-bar EMA of closes crosses above the 200-bar EMA; -1 when it crosses below.",
    variants=[{"fast": 50, "slow": 200}],
    timed=False,
)


def event(df, p):
    c = df["close"]
    d = (c.ewm(span=int(p["fast"]), adjust=False).mean() - c.ewm(span=int(p["slow"]), adjust=False).mean()).to_numpy()
    dp = np.r_[np.nan, d[:-1]]
    warm = np.arange(len(d)) >= int(p["slow"])
    return np.where(warm & (d > 0) & (dp <= 0), 1, np.where(warm & (d < 0) & (dp >= 0), -1, 0))
