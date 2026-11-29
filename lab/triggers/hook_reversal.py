"""Hook reversal: after a short run one way, an inside bar that opens at one end of its range and closes at the other.

Source: T. Bulkowski, "Hook Reversal, Uptrend" and "Hook Reversal, Downtrend", thepatternsite.com/HRU.html and
thepatternsite.com/HRD.html (read on 2026-11-29 through the page-reading helper). Bulkowski's pages define the shape
on daily stock bars: the second bar's high is below the first bar's high and its low above the first bar's low; it is
not a flat bar; in an uptrend it opens within 25% of its range of its high and closes within 25% of its low (in a
downtrend the other way round). The trend is the sign of a straight-line fit through the average of high and low over
the five bars before the pattern.
Kept: the two-bar shape, the 25% figure, the five-bar fit and its sign. The event points the way the pages describe
the pattern (a reversal): -1 after an uptrend, +1 after a downtrend.
Changed: Bulkowski does not trade the shape itself; he waits for a close beyond the first bar's high or low and takes
whichever comes. Here the event is marked at the close of the inside bar and the screen tries both directions. His own
count on 1,201 stocks, 1990 to 2013, has about half of them carrying on with the old trend.
Not `td_clopwin` (open and close inside the previous bar's body, no trend, direction with the bar), not `crabel_idnr`
(narrowest inside bar of n, direction from the later break), not `strong_bar_inside` (a small inside bar after a strong
bar, direction with the strong bar) and not `hikkake` (a failed break of an inside bar).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="hook_reversal",
    source='T. Bulkowski, "Hook Reversal, Uptrend" and "Hook Reversal, Downtrend", https://www.thepatternsite.com/HRU.html and https://thepatternsite.com/HRD.html',
    summary="An inside bar after a five-bar run: -1 when the run was up and the bar opens in the top quarter of its range and closes in the bottom quarter; +1 when the run was down and it opens in the bottom quarter and closes in the top quarter.",
    variants=[{"edge": 0.25}],
    timed=False,
)


def event(df, p):
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    rng = h - l
    inside = (h < h.shift(1)) & (l > l.shift(1)) & (rng > 0)

    # sign of the least-squares slope of (high + low) / 2 over the five bars before the two-bar pattern
    mid = (h + l) / 2
    slope = 2 * mid.shift(2) + mid.shift(3) - mid.shift(5) - 2 * mid.shift(6)

    e = p["edge"] * rng
    open_high_close_low = ((h - o) <= e) & ((c - l) <= e)
    open_low_close_high = ((o - l) <= e) & ((h - c) <= e)
    down = inside & (slope > 0) & open_high_close_low
    up = inside & (slope < 0) & open_low_close_high
    return np.where(up, 1, np.where(down, -1, 0))
