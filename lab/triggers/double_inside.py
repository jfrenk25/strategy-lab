"""Break out of a double inside bar (Toby Crabel's "Double Inside Day").

Source: T. Crabel, "Day Trading with Short Term Price Patterns and Opening Range Breakout" (1990), as described on
the Time-Price-Research blog's Toby Crabel pages (read 2026-12-05; the book was not opened). The pattern: the
second bar sits inside the first, and the first sits inside the bar before it (the "mother" bar). The page treats
it as a sign that the range is about to widen and reports that the next range was wider in about four cases of
five; it gives no direction rule.
Kept: the three-bar shape. Added by the lab, because a trigger needs a direction: +1 at the first close above the
mother bar's high within `wait` bars of the pattern, -1 at the first close below its low. One event per pattern.
Changed: days become 1-hour bars. "Inside" means a high at or below and a low at or above the bar before, with the
two bars not identical in both.
Different from `crabel_idnr` (one inside bar that is also the narrowest of n) and from the built-in breakout
(a fixed lookback with no shape).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="double_inside",
    source='T. Crabel, "Day Trading with Short Term Price Patterns and Opening Range Breakout" (1990), Double Inside Day, via time-price-research-astrofin.blogspot.com/search/label/Toby%20Crabel',
    summary="+1 at the first close above the outer bar of a double inside bar (two bars in a row each inside the one before) within a few bars, -1 at the first close below it.",
    variants=[{"wait": 3}],
    timed=False,
)


def event(df, p):
    h = df["high"].to_numpy(); l = df["low"].to_numpy(); c = df["close"].to_numpy()
    n = len(df); out = np.zeros(n, dtype=int)
    inside = np.zeros(n, dtype=bool)
    inside[1:] = (h[1:] <= h[:-1]) & (l[1:] >= l[:-1]) & ((h[1:] < h[:-1]) | (l[1:] > l[:-1]))
    top = bot = np.nan; left = 0
    for i in range(2, n):
        if left > 0:
            if c[i] > top:
                out[i] = 1; left = 0
            elif c[i] < bot:
                out[i] = -1; left = 0
            else:
                left -= 1
        if inside[i] and inside[i - 1]:            # bar i inside i-1, and i-1 inside i-2: the mother bar is i-2
            top, bot, left = h[i - 2], l[i - 2], p["wait"]
    return out
