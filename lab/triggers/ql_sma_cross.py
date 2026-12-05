"""Simple moving-average cross, 50 over 200 bars.

Source: quantleak.zip/strategies, entry 21 "Moving-average cross" (citing Wikipedia, "Moving average"), sent by Jeff on
2026-12-04. The page states long when SMA(short) crosses above SMA(long), flat or short on the cross the other way,
and that 50 and 200 is a common pair (in days), not a requirement.
Kept: 50 and 200. Changed: 1-hour bars, so the lengths are 50 and 200 hours, not days; +1 on the cross up, -1 on the
cross down. The daily 50/200 version is answered by the entry's own Claude line, run separately on daily S&P 500
futures, and by the lab's position-mode moving-average studies.
Caution: a moving-average crossover, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_sma_cross",
    source="quantleak.zip/strategies entry 21 (Moving-average cross), citing Wikipedia 'Moving average'; 50 and 200 bars",
    summary="+1 when the 50-bar simple average of closes crosses above the 200-bar one; -1 when it crosses below.",
    variants=[{"fast": 50, "slow": 200}],
    timed=False,
)


def event(df, p):
    c = df["close"]
    d = (c.rolling(int(p["fast"])).mean() - c.rolling(int(p["slow"])).mean()).to_numpy()
    dp = np.r_[np.nan, d[:-1]]
    return np.where((d > 0) & (dp <= 0), 1, np.where((d < 0) & (dp >= 0), -1, 0))
