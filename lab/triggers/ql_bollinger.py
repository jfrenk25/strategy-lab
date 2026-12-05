"""Close outside a Bollinger band.

Source: quantleak.zip/strategies, entry 31 "Bollinger bands" (citing Wikipedia, "Bollinger Bands"), sent by Jeff on
2026-12-04. The page states mid = SMA(n), bands = mid +/- k * stdev(n), n = 20 and k = 2, and that a fade buys the
lower band while a breakout buys through it: opposite uses of the same formula.
Kept: n = 20, k = 2, the population standard deviation (Bollinger's own), the window includes the current bar.
Changed: 1-hour bars; +1 on the first close above the upper band, -1 on the first close below the lower band.
The screen tries both directions, so the breakout is "follow" and the fade is "fade"; each is judged on its own.
Caution: a band rule on price alone, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_bollinger",
    source="quantleak.zip/strategies entry 31 (Bollinger bands), citing Wikipedia 'Bollinger Bands'; SMA 20, 2 standard deviations",
    summary="+1 on the first close above SMA(20) plus 2 standard deviations of the last 20 closes; -1 on the first close below SMA(20) minus 2 standard deviations.",
    variants=[{"n": 20, "k": 2}],
    timed=False,
)


def event(df, p):
    n = int(p["n"]); k = float(p["k"]); c = df["close"]
    mid = c.rolling(n).mean(); sd = c.rolling(n).std(ddof=0)
    up = (c > mid + k * sd).to_numpy(); dn = (c < mid - k * sd).to_numpy()
    up_prev = np.r_[False, up[:-1]]; dn_prev = np.r_[False, dn[:-1]]
    return np.where(up & ~up_prev, 1, np.where(dn & ~dn_prev, -1, 0))
