"""Keltner channel breakout.

Source: quantleak.zip/strategies, entry 28 "Keltner breakout" (citing Wikipedia, "Keltner channel"), sent by Jeff on
2026-12-04. The page states mid = EMA(n), upper = mid + m * ATR, lower = mid - m * ATR, a breakout buys a close above
the upper band; n = 20 and m = 2 is a common pair.
Kept: EMA(20) started from the first close, m = 2. The page gives no separate ATR length; we use the same 20 bars,
Wilder's smoothing.
Changed: 1-hour bars; +1 on the first close above the upper band, -1 on the first close below the lower band.
Caution: a channel breakout on price alone, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_keltner",
    source="quantleak.zip/strategies entry 28 (Keltner breakout), citing Wikipedia 'Keltner channel'; EMA 20, 2 x ATR(20)",
    summary="+1 on the first close above EMA(20) plus 2 average true ranges (20 bars, Wilder); -1 on the first close below EMA(20) minus 2 ATR.",
    variants=[{"n": 20, "m": 2}],
    timed=False,
)


def event(df, p):
    n = int(p["n"]); mlt = float(p["m"])
    h = df["high"].to_numpy(dtype=float); l = df["low"].to_numpy(dtype=float); c = df["close"].to_numpy(dtype=float)
    k = len(c); atr = np.full(k, np.nan); s = 0.0; a = np.nan
    for i in range(1, k):
        tr = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        if i <= n:
            s += tr
            if i == n:
                a = s / n; atr[i] = a
            continue
        a = (a * (n - 1) + tr) / n; atr[i] = a
    mid = df["close"].ewm(span=n, adjust=False).mean().to_numpy()
    up = c > mid + mlt * atr; dn = c < mid - mlt * atr
    up_prev = np.r_[False, up[:-1]]; dn_prev = np.r_[False, dn[:-1]]
    return np.where(up & ~up_prev, 1, np.where(dn & ~dn_prev, -1, 0))
