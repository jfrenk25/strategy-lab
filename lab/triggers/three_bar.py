"""3-Bar: a down close, a bar that dips under both neighbours, then a close above both earlier highs.

Source: T. Bulkowski, "3-Bar", thepatternsite.com/3Bar.html (read on 2026-11-30 through the page-reading helper,
which gave the rules in its own words). The page defines a bullish three-bar shape on daily bars. Bar 1 closes below
the close of the bar before it. Bar 2's low is below the lows of bar 1 and bar 3. Bar 3 closes above the highs of
both other bars. No trend, size or volume condition.
Kept: the three conditions exactly, with no numbers added.
Changed: the page gives only the bullish shape; the -1 event is the lab's mirror image (an up close, a bar that pokes
above both neighbours, then a close under both earlier lows). Bulkowski enters on a later move above the top of the
pattern; here the event is the close of bar 3, which is already above that top. 1-hour bars instead of days.
His own results are modest: a little above his benchmark on stocks, below it on funds, mixed on crypto.
Counted on the lab's bars before any result was seen: about 18,000 firings on fifteen markets in the screen years.
Not the built-in breakout (a close beyond a 24-bar or longer range, with no shape), not `dow_swing` (a break of the
last confirmed swing point, many bars back), not `turn_key`, `hook_reversal` or `cl_morning_star` (other bars and
conditions), and not the built-in sweep (one bar poking through an old extreme and closing back).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="three_bar",
    source='T. Bulkowski, "3-Bar", https://thepatternsite.com/3Bar.html',
    summary="+1 when bar 1 closed below the close before it, bar 2 made a low under bar 1's and this bar's lows, and this bar closes above both earlier highs; -1 for the mirror image.",
    variants=[{"mirror": 1}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    h1, l1, c1, c0 = h.shift(2), l.shift(2), c.shift(2), c.shift(3)   # bar 1 and the close before it
    h2, l2 = h.shift(1), l.shift(1)                                   # bar 2, the middle bar

    up = (c1 < c0) & (l2 < l1) & (l2 < l) & (c > h1) & (c > h2)
    dn = (c1 > c0) & (h2 > h1) & (h2 > h) & (c < l1) & (c < l2)
    if int(p["mirror"]) == 0:
        dn = dn & False
    return np.where(up, 1, np.where(dn, -1, 0))
