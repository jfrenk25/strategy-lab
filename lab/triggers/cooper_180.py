"""180 setup: a bar that closes at one end of its range, then a bar that closes at the other end, on the right side of two averages.

Source: the "180 Bullish Setup" and "180 Bearish Setup" entries on swingtradebot.com/stock-screens/definitions, which
credit the book "Hit & Run Trading" (Jeff Cooper, 1996). The page was read on 2026-12-03 through the page-reading
helper; these two entries were in the part it saw word for word. The book itself was not opened.
The page's rule, on daily stock bars: yesterday closed in the bottom 25% of its range; today closes in the top 25% of
its range; today's close is above both the 10-day and the 50-day moving average. Buy the next day 10 cents above
today's high, stop 1 point under the entry. The bearish setup is the mirror image.
Kept: the two-bar close-location flip, the 25% figure, the 10 and 50 bar averages (simple averages of the close; the
page does not say which kind).
Changed: the event is marked at the close of the second bar, not at a later break of its high or low (the 10 cents
and the 1 point are stock price units and are not used). Bars are 1-hour bars, not days.
Not `alpha054` (one bar's close location, measured against its own past), not `hook_reversal` (an inside bar that opens
at one end and closes at the other), not `smash_day` or `three_bar` (closes beyond earlier bars' highs and lows).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="cooper_180",
    source='"180 Bullish Setup" and "180 Bearish Setup", https://swingtradebot.com/stock-screens/definitions, after Jeff Cooper, "Hit & Run Trading" (1996)',
    summary="+1 when the previous bar closed in the bottom quarter of its range and this bar closes in the top quarter and above its 10 and 50 bar averages; -1 for the mirror image.",
    variants=[{"edge": 0.25}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    rng = h - l
    pos = (c - l) / rng.where(rng > 0)            # where the close sits in the bar: 0 at the low, 1 at the high
    ma10 = c.rolling(10).mean()
    ma50 = c.rolling(50).mean()
    e = p["edge"]
    up = (pos.shift(1) <= e) & (pos >= 1 - e) & (c > ma10) & (c > ma50)
    dn = (pos.shift(1) >= 1 - e) & (pos <= e) & (c < ma10) & (c < ma50)
    return np.where(up, 1, np.where(dn, -1, 0))
