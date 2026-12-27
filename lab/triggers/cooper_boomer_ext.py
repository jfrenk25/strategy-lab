"""Extended level boomer: a new 60-bar extreme, two bars that stay inside that bar, then a break of it the same way.

Source: P. Pezzutti, "Extended Level Boomers Setup For GM", Traders.com Advantage, 17 October 2005,
http://technical.traders.com/tradersonline/display.asp?art=2697 (read on 2026-12-27 through the page-reading helper),
which restates a pattern from Jeff Cooper's "Hit and Run Trading II". The book was not opened.
The article's rule, on daily stock bars: day 1 makes a new 60-day high; the next two days are inside days against
day 1; then buy one tick above day 1's high; cancel the order if price trades below day 1's low; trail a stop (no
numbers given). The mirror image, from a new 60-day low, is the short side. The article reports no statistics.
Kept: the 60-bar extreme, the two inside bars, the break of day 1's high or low, the cancel rule.
Changed: days become 1-hour bars. The event is marked on the first bar whose high goes above day 1's high (or whose
low goes below day 1's low for the short side), so the screen enters at the next open; the one tick is a stock price
unit and is not used. The article does not say how long the order waits: `wait` bars is the lab's number. The
article does not say whether an inside day is measured against day 1 or against the bar before it; this file reads
it as both bars lying within day 1's high and low (touching counts), which includes the nested case.
Not `double_inside` (two nested inside bars anywhere, direction from whichever side breaks), not `crabel_idnr` or
`strong_bar_inside` (one inside bar), and not the built-in breakout (a new extreme with no pause after it): here
the new extreme comes first, then a two-bar pause, and only a break in the same direction counts.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="cooper_boomer_ext",
    source='P. Pezzutti, "Extended Level Boomers Setup For GM", Traders.com Advantage, 17 October 2005, http://technical.traders.com/tradersonline/display.asp?art=2697, after Jeff Cooper, "Hit and Run Trading II"',
    summary="+1 when a bar made a new 60-bar high, the next two bars stayed inside it, and this bar is the first within a few bars to trade above its high (none having traded below its low); -1 for the mirror image from a new 60-bar low.",
    variants=[{"n": 60, "wait": 3}],
    timed=False,
)


def event(df, p):
    h = df["high"].to_numpy(); l = df["low"].to_numpy()
    n = len(df); out = np.zeros(n, dtype=int)
    prev_hi = df["high"].rolling(p["n"]).max().shift(1).to_numpy()     # highest high of the n bars before each bar
    prev_lo = df["low"].rolling(p["n"]).min().shift(1).to_numpy()
    side = 0; top = bot = np.nan; left = 0
    for i in range(2, n):
        if left > 0:
            if side == 1:
                if l[i] < bot:
                    left = 0                       # traded under day 1's low: order cancelled
                elif h[i] > top:
                    out[i] = 1; left = 0
                else:
                    left -= 1
            else:
                if h[i] > top:
                    left = 0
                elif l[i] < bot:
                    out[i] = -1; left = 0
                else:
                    left -= 1
        d = i - 2                                  # day 1 is two bars back; bars i-1 and i are the two inside bars
        ins = h[i] <= h[d] and l[i] >= l[d] and h[i - 1] <= h[d] and l[i - 1] >= l[d]
        if ins and h[d] > prev_hi[d] and not (l[d] < prev_lo[d]):
            side, top, bot, left = 1, h[d], l[d], p["wait"]
        elif ins and l[d] < prev_lo[d] and not (h[d] > prev_hi[d]):
            side, top, bot, left = -1, h[d], l[d], p["wait"]
    return out
