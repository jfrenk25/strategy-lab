"""Donchian breakout allowed only when ADX is above 25.

Source: quantleak.zip/strategies, entries 24 (Donchian breakout, n = 20) and 27 (ADX trend filter, "a common gate is
ADX above 25"; its Claude line asks to add the filter to a Donchian rule), citing Wikipedia, sent by Jeff on 2026-12-04.
Kept: the channel is the high and low of the 20 bars before this one; Wilder's +DI, -DI and ADX over 14 bars; gate 25.
Changed: 1-hour bars; the breakout is the first close beyond the channel (the lab's engines enter after a close, not
at a resting stop): +1 above, -1 below, and only while ADX(14) is at or above 25.
The plain Donchian breakout is the screen's built-in `breakout`; the ADX gate is the new part here.
Caution: an indicator-gated channel breakout, classes the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_adx_donchian",
    source="quantleak.zip/strategies entries 24 (Donchian breakout) and 27 (ADX trend filter), citing Wikipedia; 20-bar channel, ADX(14) at or above 25",
    summary="+1 on the first close above the high of the previous 20 bars while ADX(14) is at or above 25; -1 on the first close below their low under the same gate.",
    variants=[{"n": 20, "adx": 14, "level": 25}],
    timed=False,
)


def _adx(h, l, c, n):
    m = len(c); adx = np.full(m, np.nan)
    trs = pls = mns = 0.0; dx = []; a = np.nan
    for i in range(1, m):
        up = h[i] - h[i - 1]; dn = l[i - 1] - l[i]
        pdm = up if (up > dn and up > 0) else 0.0
        mdm = dn if (dn > up and dn > 0) else 0.0
        tr = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        if i <= n:
            trs += tr; pls += pdm; mns += mdm
            if i < n:
                continue
        else:
            trs = trs - trs / n + tr; pls = pls - pls / n + pdm; mns = mns - mns / n + mdm
        if trs <= 0:
            continue
        pdi = 100.0 * pls / trs; mdi = 100.0 * mns / trs
        d = 100.0 * abs(pdi - mdi) / (pdi + mdi) if (pdi + mdi) > 0 else 0.0
        if np.isnan(a):
            dx.append(d)
            if len(dx) == n:
                a = float(np.mean(dx))
        else:
            a = (a * (n - 1) + d) / n
        adx[i] = a
    return adx


def event(df, p):
    n = int(p["n"])
    h = df["high"]; l = df["low"]; c = df["close"]
    hi = h.rolling(n).max().shift(1); lo = l.rolling(n).min().shift(1)
    adx = _adx(h.to_numpy(dtype=float), l.to_numpy(dtype=float), c.to_numpy(dtype=float), int(p["adx"]))
    gate = adx >= float(p["level"])
    above = (c > hi).to_numpy(); below = (c < lo).to_numpy()
    a_prev = np.r_[False, above[:-1]]; b_prev = np.r_[False, below[:-1]]
    return np.where(gate & above & ~a_prev, 1, np.where(gate & below & ~b_prev, -1, 0))
