"""Pocket pivot: an up bar off the 10-bar average on more volume than any down bar of the last ten.

Source: G. Morales and C. Kacher, "Trade Like an O'Neil Disciple" (Wiley, 2010), as set out on ChartMill's
documentation page "Pocket Pivots" by A. Keppens, last updated 19 April 2024,
chartmill.com/documentation/technical-analysis/indicators/36-Pocket-Pivots (read on 2026-11-29 through the
page-reading helper; the book itself was not opened). The page gives two parts: the day's volume is above the highest
volume of any down day in the prior 10 sessions, and price is coming up off, or up through, the 10-day moving average.
It says there is no exact definition beyond the volume rule.
Kept: the volume rule with its 10 bars, and the 10-bar simple average.
Changed: "up off or up through the average" is made exact as a bar that closes above its previous close and above the
10-bar average of closes while its low is at or below that average. ChartMill's own overlay instead asks the open to be
within 2.5% of the average, which is a daily-stock price scale and is not used. "Down bar" is read as a bar that closed
below the close before it; the page does not define it. The source is a buy signal for stocks only: the -1 event is the
lab's mirror image (a down bar from the average on more volume than any up bar of the last ten). The book's guidelines
about bases and long downtrends are judgment and are left out.
Not the built-in vol_spike (volume against its own average, no price condition), not `high_volume_premium` (volume
against the same hour on other days) and not `cooper_volume_filter` (an n-bar move sorted by rising or falling volume):
here the yardstick is the volume of the recent bars that went the other way.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="pocket_pivot",
    source='G. Morales and C. Kacher, "Trade Like an O\'Neil Disciple", 2010, as described at https://chartmill.com/documentation/technical-analysis/indicators/36-Pocket-Pivots',
    summary="+1 on an up-close bar that rises off or through its n-bar average of closes on more volume than any down-close bar of the n bars before; -1 for the mirror image.",
    variants=[{"n": 10}],
    timed=False,
)


def event(df, p):
    n = int(p["n"])
    h, l, c, v = df["high"], df["low"], df["close"], df["volume"]
    chg = c.diff()
    sma = c.rolling(n).mean()

    # highest volume among the down-close (up-close) bars of the n bars before this one; NaN when there was none
    max_down_vol = v.where(chg < 0).rolling(n, min_periods=1).max().shift(1)
    max_up_vol = v.where(chg > 0).rolling(n, min_periods=1).max().shift(1)

    up = (chg > 0) & (v > max_down_vol) & (l <= sma) & (c > sma)
    dn = (chg < 0) & (v > max_up_vol) & (h >= sma) & (c < sma)
    return np.where(up, 1, np.where(dn, -1, 0))
