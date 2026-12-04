"""The "80-20's" setup: a bar that opened near its high and closed near its low, then a failed break of its low.

Source: Linda Bradford Raschke and Laurence Connors, "Street Smarts" (1996), the 80-20's setup, as restated in the
MQL5 article "80-20 trading strategy" (22 December 2016, mql5.com/en/articles/2785), read on 2026-12-04 through the
page-reading helper (the rules section word for word; the book itself was not opened).
The article's buy rules: yesterday opened in the top 20% of its range and closed in the bottom 20%; today's low
breaks yesterday's low by at least 5 ticks; buy at yesterday's low on the way back up; stop at today's low. Its size
filter: yesterday's range is larger than the average daily range (the article's code uses 20 days). The sell side is
the reverse after a bar that opened near its low and closed near its high.
A second page (therighttrader.com, 13 October 2026) gives the bar shapes the other way round. The MQL5 version is
used here; the screen tries both directions anyway.
Kept: the 20% edges, the range filter with 20 bars, the break of the previous bar's extreme and the return through it.
Changed: "day" is one 1-hour bar. The 5-tick minimum is dropped (a tick has no meaning across fifteen markets). The
event is the close of the bar that broke the previous low and closed back above it, not a resting order at that low.
Not the built-in sweep (a poke through an n-bar range of 24 bars or more, with no bar-shape test), not `smash_day`
or `cooper_180` (no failed break in either).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="eighty_twenty",
    source='Raschke and Connors, "Street Smarts" (1996), 80-20\'s setup, as restated in "80-20 trading strategy", MQL5 article 2785, 22 December 2016, https://mql5.com/en/articles/2785',
    summary="+1 when the previous bar opened in the top 20% and closed in the bottom 20% of a larger-than-average range, and this bar dips below its low but closes back above it; -1 for the mirror image.",
    variants=[{"edge": 0.2, "n": 20}],
    timed=False,
)


def event(df, p):
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    edge, n = p["edge"], int(p["n"])
    rng = h - l
    safe = rng.where(rng > 0)
    open_pos = (o - l) / safe
    close_pos = (c - l) / safe
    big = rng > rng.rolling(n).mean().shift(1)                   # larger than the average of the n bars before it
    down_bar = (open_pos >= 1 - edge) & (close_pos <= edge) & big
    up_bar = (open_pos <= edge) & (close_pos >= 1 - edge) & big
    pl, ph = l.shift(1), h.shift(1)
    buy = down_bar.shift(1, fill_value=False) & (l < pl) & (c > pl)
    sell = up_bar.shift(1, fill_value=False) & (h > ph) & (c < ph)
    return np.where(buy, 1, np.where(sell, -1, 0))
