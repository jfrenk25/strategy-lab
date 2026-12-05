"""Renko reversal brick with an ATR box.

Source: quantleak.zip/strategies, entry 08 "Renko bricks" (citing Wikipedia, "Renko chart"), sent by Jeff on
2026-12-04. The page states: a new brick prints when price has moved one box from the last brick's close; a common
reversal needs a two-box move the other way; the box is a fixed price or a multiple of ATR, "that choice is yours".
Kept: one-box continuation, two-box reversal, bricks built from closes.
Our choices, made before any run: box = k x ATR(14) (Wilder) of 1-hour bars, read at the bar being judged, so the box
follows volatility instead of a fixed price that would not fit fifteen markets; k = 1 (the usual "ATR box") and k = 3.
Changed: only a reversal is an event: +1 on the bar where an up brick prints after down bricks, -1 for the mirror.
Caution: a price-only trend rule, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_renko",
    source="quantleak.zip/strategies entry 08 (Renko bricks), citing Wikipedia 'Renko chart'; box = k x ATR(14) is our stated choice",
    summary="+1 on the bar where a two-box reversal prints the first up brick after down bricks (box k x 14-bar ATR, close-based bricks); -1 on the bar where the first down brick prints after up bricks.",
    variants=[{"n": 14, "k": 1}, {"n": 14, "k": 3}],
    timed=False,
)


def event(df, p):
    h = df["high"].to_numpy(dtype=float); l = df["low"].to_numpy(dtype=float); c = df["close"].to_numpy(dtype=float)
    n = int(p["n"]); k = float(p["k"]); m = len(c)
    out = np.zeros(m, dtype=int)
    atr = np.nan; tr_sum = 0.0; last = np.nan; trend = 0
    for i in range(1, m):
        tr = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        if i <= n:
            tr_sum += tr
            if i < n:
                continue
            atr = tr_sum / n
            last = c[i]                                      # the first brick base is the close where ATR is first known
            continue
        atr = (atr * (n - 1) + tr) / n
        box = k * atr
        if not box > 0:
            continue
        if trend == 0:
            if c[i] >= last + box:
                last += np.floor((c[i] - last) / box) * box; trend = 1
            elif c[i] <= last - box:
                last -= np.floor((last - c[i]) / box) * box; trend = -1
        elif trend == 1:
            if c[i] >= last + box:
                last += np.floor((c[i] - last) / box) * box
            elif c[i] <= last - 2 * box:                     # reversal: the first down brick closes two boxes below
                steps = np.floor((last - c[i]) / box)
                last -= steps * box; trend = -1; out[i] = -1
        else:
            if c[i] <= last - box:
                last -= np.floor((last - c[i]) / box) * box
            elif c[i] >= last + 2 * box:
                steps = np.floor((c[i] - last) / box)
                last += steps * box; trend = 1; out[i] = 1
    return out
