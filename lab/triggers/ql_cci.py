"""Commodity channel index beyond plus or minus 100.

Source: quantleak.zip/strategies, entry 33 "Commodity channel index" (citing Wikipedia), sent by Jeff on 2026-12-04.
The page states TP = (high + low + close) / 3, CCI = (TP - SMA(TP, n)) / (0.015 * mean absolute deviation of TP),
n = 20, readings beyond about 100 being the unusual ones.
Kept: n = 20, Lambert's 0.015, the mean absolute deviation of the 20 typical prices from their own mean.
Changed: 1-hour bars; +1 on the first bar with CCI above +100, -1 on the first bar with CCI below -100.
Caution: an oscillator level cross on price alone, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

TRIGGER = dict(
    name="ql_cci",
    source="quantleak.zip/strategies entry 33 (Commodity channel index), citing Wikipedia; n = 20, Lambert's 0.015, level 100",
    summary="+1 on the first bar where CCI(20) is above +100; -1 on the first bar where it is below -100.",
    variants=[{"n": 20, "level": 100}],
    timed=False,
)


def event(df, p):
    n = int(p["n"]); lev = float(p["level"])
    tp = ((df["high"] + df["low"] + df["close"]) / 3.0).to_numpy(dtype=float)
    m = len(tp); cci = np.full(m, np.nan)
    if m >= n:
        w = sliding_window_view(tp, n)
        mu = w.mean(axis=1); mad = np.abs(w - mu[:, None]).mean(axis=1)
        val = np.where(mad > 0, (tp[n - 1:] - mu) / (0.015 * np.where(mad > 0, mad, 1.0)), np.nan)
        cci[n - 1:] = val
    up = cci > lev; dn = cci < -lev
    up_prev = np.r_[False, up[:-1]]; dn_prev = np.r_[False, dn[:-1]]
    return np.where(up & ~up_prev, 1, np.where(dn & ~dn_prev, -1, 0))
