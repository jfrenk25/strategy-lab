"""Heikin-Ashi colour change.

Source: quantleak.zip/strategies, entry 07 "Heikin-Ashi trend" (citing Wikipedia, "Candlestick chart"), sent by Jeff
on 2026-12-04. The page states HA close = (open + high + low + close) / 4, HA open = (prior HA open + prior HA close)
/ 2, and "a common trend rule stays long while the smoothed close is above the smoothed open".
Kept: the two formulas. The first HA open is (open + close) / 2 of the first bar, the usual seed.
Changed: 1-hour bars; only the change is an event: +1 on the first bar whose HA close is above its HA open, -1 on the
first bar whose HA close is below it. The page's "wick rule" add-on is not coded (the page calls it a convention).
Caution: a smoothed-price trend rule, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_heikin_ashi",
    source="quantleak.zip/strategies entry 07 (Heikin-Ashi trend), citing Wikipedia 'Candlestick chart'",
    summary="+1 on the first bar whose Heikin-Ashi close is above its Heikin-Ashi open after one that was not; -1 on the first bar whose HA close is below its HA open after one that was not.",
    variants=[{}],
    timed=False,
)


def event(df, p):
    o = df["open"].to_numpy(dtype=float); h = df["high"].to_numpy(dtype=float)
    l = df["low"].to_numpy(dtype=float); c = df["close"].to_numpy(dtype=float)
    n = len(c); out = np.zeros(n, dtype=int)
    if n == 0:
        return out
    ha_c = (o + h + l + c) / 4.0
    ha_o = np.empty(n); ha_o[0] = (o[0] + c[0]) / 2.0
    for i in range(1, n):
        ha_o[i] = (ha_o[i - 1] + ha_c[i - 1]) / 2.0
    up = ha_c > ha_o; dn = ha_c < ha_o
    up_prev = np.r_[True, up[:-1]]; dn_prev = np.r_[True, dn[:-1]]     # no event on the first bar
    out[up & ~up_prev] = 1
    out[dn & ~dn_prev] = -1
    return out
