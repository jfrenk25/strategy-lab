"""Williams %R at the edge of its range (also the stochastic %K of entry 32: %K = %R + 100).

Source: quantleak.zip/strategies, entry 02 "Williams %R" (citing Wikipedia), sent by Jeff on 2026-12-04. The page
states %R = -100 * (highest high(n) - close) / (highest high(n) - lowest low(n)), n = 14, and that a fade treats
readings near 0 as stretched up and near -100 as stretched down, the bands being a convention. Entry 32 (stochastic
oscillator, n = 14) is the same number shifted by 100, so this one trigger covers both entries.
Kept: n = 14, the window includes the current bar. Bands: the common -20 and -80.
Changed: 1-hour bars; the event is the first bar that reaches a band (+1 at the top band, -1 at the bottom band).
The screen tries both follow and fade, so the page's fade is one of the two directions.
Caution: an oscillator level cross on price alone, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_williams_r",
    source="quantleak.zip/strategies entries 02 (Williams %R) and 32 (stochastic %K), citing Wikipedia; n = 14, bands -20 and -80",
    summary="+1 on the first bar where Williams %R(14) is at or above -20 (close near the top of its 14-bar range); -1 on the first bar where it is at or below -80.",
    variants=[{"n": 14, "band": 20}],
    timed=False,
)


def event(df, p):
    n = int(p["n"]); b = float(p["band"])
    hh = df["high"].rolling(n).max(); ll = df["low"].rolling(n).min(); c = df["close"]
    rng = (hh - ll).where(hh > ll)
    wr = -100.0 * (hh - c) / rng
    up = (wr >= -b).to_numpy(); dn = (wr <= -100.0 + b).to_numpy()
    up_prev = np.r_[False, up[:-1]]; dn_prev = np.r_[False, dn[:-1]]
    return np.where(up & ~up_prev, 1, np.where(dn & ~dn_prev, -1, 0))
