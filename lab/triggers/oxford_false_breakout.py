"""Failed channel breakout with a delayed turn, after Oxford Strat's "False Breakout" pages.

Source: Oxford Strat R&D, "False Breakout | Trading Strategy (Setup & Exit 1)" and "(Setup & Exit 2)",
https://oxfordstrat.com/trading-strategies/false-breakout-1/ and .../false-breakout-2/ (2012). The pages credit
the entry to R. Wyckoff and L. Williams and the setup to L. Connors. Read on 2027-01-01 through the page-reading
helper, in its own words. The pages rate the idea C on their A to D scale, on 42 futures, daily bars, 1980 to 2011.

Kept from the pages
- Setup (long): a bar makes a new low under the lowest low of the `n` bars before it (their default channel is 20),
  that earlier low was made at least 5 bars before, and the breakout bar closes at or below that earlier low.
- Entry: within the 4 bars after the breakout bar (the pages say "less than 5 bars"), price trades above the
  breakout bar's high. Short side: the mirror image.

Changed
- The pages enter on a resting order one tick above the high. Here the event fires on the first bar, inside the
  window, whose high is above the breakout bar's high; the screen enters at the next bar's open.
- The pages' exits (a set number of days or a second channel, a quick stop, a 6 ATR stop) are not used: the screen
  applies its own exits.
- 1-hour bars instead of daily bars. A newer breakout on the same side replaces the one being watched.

This is not the built-in `sweep`, which needs the bar that pokes through the range to close back inside it. Here
the breakout bar must close beyond the old extreme, and the turn comes one to four bars later.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="oxford_false_breakout",
    source='Oxford Strat R&D, "False Breakout | Trading Strategy (Setup & Exit 1 and 2)", https://oxfordstrat.com/trading-strategies/false-breakout-1/ (after Wyckoff, Williams and Connors)',
    summary="+1 when, within 4 bars after a bar that closed at or below the lowest low of the `n` bars before it (a low set at least 5 bars earlier), a bar trades above that breakout bar's high; -1 for the mirror image.",
    variants=[{"n": 20}],
    timed=False,
)


def event(df, p):
    n = int(p["n"]); gap = 5; wait = 4
    h = df["high"].to_numpy(float); l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    size = len(df); out = np.zeros(size, dtype=int)
    lo_bar = -1; lo_trig = np.nan        # watched downside breakout bar and its high
    hi_bar = -1; hi_trig = np.nan
    for i in range(n, size):
        up = dn = False
        if lo_bar >= 0:
            if i - lo_bar > wait: lo_bar = -1
            elif h[i] > lo_trig: up = True; lo_bar = -1
        if hi_bar >= 0:
            if i - hi_bar > wait: hi_bar = -1
            elif l[i] < hi_trig: dn = True; hi_bar = -1
        if up != dn:
            out[i] = 1 if up else -1
        wl = l[i - n:i]; j = int(np.argmin(wl))              # j counts from the oldest bar of the window
        if l[i] < wl[j] and (n - j) >= gap and c[i] <= wl[j]:
            lo_bar, lo_trig = i, h[i]
        wh = h[i - n:i]; j = int(np.argmax(wh))
        if h[i] > wh[j] and (n - j) >= gap and c[i] >= wh[j]:
            hi_bar, hi_trig = i, l[i]
    return out
