"""RSI(14) at its conventional bands.

Source: quantleak.zip/strategies, entry 30 "RSI extremes" (citing Wikipedia, "Relative strength index"), sent by Jeff on
2026-12-04. The page states Wilder's smoothing avg(t) = (avg(t-1) * (n - 1) + today) / n, RS = average gain / average
loss, RSI = 100 - 100 / (1 + RS), n = 14, and 30 and 70 as conventional bands; a mean-reversion use fades them.
Kept: n = 14, Wilder's smoothing started from the plain average of the first 14 changes, bands 70 and 30.
Changed: 1-hour bars; +1 on the first bar at or above 70, -1 on the first bar at or below 30. The screen tries both
follow and fade. The lab's `rsi2_reversion` (RSI over 2 bars) is a different setting of the same class.
Caution: an oscillator level cross on price alone, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_rsi14",
    source="quantleak.zip/strategies entry 30 (RSI extremes), citing Wikipedia 'Relative strength index'; Wilder RSI(14), bands 70 and 30",
    summary="+1 on the first bar where Wilder's RSI(14) is at or above 70; -1 on the first bar where it is at or below 30.",
    variants=[{"n": 14, "hi": 70, "lo": 30}],
    timed=False,
)


def event(df, p):
    n = int(p["n"]); c = df["close"].to_numpy(dtype=float); m = len(c)
    rsi = np.full(m, np.nan); g = lo = 0.0
    for i in range(1, m):
        ch = c[i] - c[i - 1]; up = max(ch, 0.0); dn = max(-ch, 0.0)
        if i <= n:
            g += up; lo += dn
            if i < n:
                continue
            g /= n; lo /= n                                  # first average: plain mean of the first n changes
        else:
            g = (g * (n - 1) + up) / n; lo = (lo * (n - 1) + dn) / n
        rsi[i] = 100.0 if lo == 0 else 100.0 - 100.0 / (1.0 + g / lo)
    hi_ = rsi >= float(p["hi"]); lo_ = rsi <= float(p["lo"])
    hp = np.r_[False, hi_[:-1]]; lp = np.r_[False, lo_[:-1]]
    return np.where(hi_ & ~hp, 1, np.where(lo_ & ~lp, -1, 0))
