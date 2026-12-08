"""Darvas box: after a new n-bar high, a top and a bottom each confirmed by three bars; then a close out of the box.

Source: N. Darvas' box method as tested rule by rule on T. Bulkowski's page "Darvas Box"
(https://thepatternsite.com/Darvas.html, read on 2026-12-08 through the page-reading helper, which gave the steps in
its own words; Darvas' book was not opened).
The page's steps on daily or weekly bars of stocks and funds: find a new yearly high (it also tried a quarter and half
a year). That bar's high is the box top once the next three bars all have lower highs; a bar that reaches the top
again restarts the count from itself. Then, counting from the top bar, a low is the box bottom once three later bars
all have higher lows; a lower or equal low restarts the count. Buy when a bar closes above the top. Sell when a bar
closes below the bottom. Long only.
Kept: the new-high start, the three-bar confirmation of the top and then of the bottom, the close above the top (+1)
and the close below the bottom (-1, the page's exit, used here as the down event).
Changed: 1-hour bars; the look-back for the new high is 63 or 252 bars (the page's quarter and year, counted in bars);
a high above the top while the bottom is still being searched restarts the top search; once the box is complete it
stays fixed until price closes out of it (the page lets a new top or bottom form inside a live box, which it says
happened in 39% of cases); the screen's standard exits replace the box-bottom exit.
The page's own results (104 funds and 557 stocks, March 2001 to October 2010, 10 USD a side): 49% winners and +10.5%
a trade on weekly fund bars with the yearly look-back; about +0.3% a trade on daily bars. Bulkowski calls the method
unstable and says it did not work on daily data.
Not the built-in breakout (a close above the highest high of a fixed window): the level here is a high that held for
three bars after a new high, with a bottom that also held for three bars, and the down event is the box bottom, not
an n-bar low. Not `flag_break` (a pole and a narrow drift) and not `dow_swing` (successive swing points).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="darvas_box",
    source='N. Darvas box method, via T. Bulkowski, "Darvas Box", https://thepatternsite.com/Darvas.html',
    summary="+1 at a close above the top of a Darvas box (a new n-bar high that held for three bars, with a low that then held for three bars); -1 at a close below the box bottom.",
    variants=[{"n": 63}, {"n": 252}],
    timed=False,
)


def event(df, p):
    n = int(p["n"])
    h = df["high"].to_numpy(float); l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    prior_high = df["high"].rolling(n).max().shift(1).to_numpy(float)     # highest high of the n bars before this one
    out = np.zeros(len(df), dtype=int)
    state = 0; top = bot = np.nan; top_i = -1; cnt = 0
    for t in range(len(df)):
        if state == 0:                                    # wait for a new n-bar high
            if prior_high[t] == prior_high[t] and h[t] > prior_high[t]:
                state, top, top_i, cnt = 1, h[t], t, 0
        elif state == 1:                                  # three lower highs fix the top
            if h[t] >= top:
                top, top_i, cnt = h[t], t, 0
            else:
                cnt += 1
                if cnt == 3:
                    bot, cnt = l[top_i], 0                # bottom search starts at the top bar
                    for k in range(top_i + 1, t + 1):
                        if l[k] <= bot:
                            bot, cnt = l[k], 0
                        else:
                            cnt += 1
                    state = 3 if cnt >= 3 else 2
        elif state == 2:                                  # three higher lows fix the bottom
            if h[t] > top:
                state, top, top_i, cnt = 1, h[t], t, 0
            elif l[t] <= bot:
                bot, cnt = l[t], 0
            else:
                cnt += 1
                if cnt >= 3:
                    state = 3
        else:                                             # box complete: wait for a close out of it
            if c[t] > top:
                out[t] = 1; state = 0
            elif c[t] < bot:
                out[t] = -1; state = 0
    return out
