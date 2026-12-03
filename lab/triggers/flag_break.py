"""Flag break: a fast move (the pole), a short shallow pause, then a close out of the pause the way the pole went.

Source: the "Bear Flags and Pennants" and "Bear Flag and Pennant Breakdowns" entries on
swingtradebot.com/stock-screens/definitions, read on 2026-12-03 through the page-reading helper (these two entries
were in the part it saw word for word; the bull-flag entries, their mirror image, came back only as a summary).
The page's rule, on daily stock bars: a pole of at least 5 ATR and 5% inside 10 trading days or fewer; a pause of 5
to 15 days that gives back no more than half the pole and does not break the pole's end; the event is a close beyond
the line along the pause's far side (below its lower line for a bear flag).
Kept: 5 ATR, 10 bars for the pole, 5 to 15 bars for the pause, the half-pole limit, no break of the pole's end, a
close out of the pause as the event.
Changed: the 5% test is dropped (it is a stock price scale; the ATR test stays). The pause's line is taken as flat:
the lowest low of the pause for a bear flag, the highest high for a bull flag, so the event is the first close beyond
every bar of the pause. The page fits a sloping line; its fit is not described. ATR is the 24-bar average true range
at the pole's end (the page does not give a length). Bars are 1-hour bars, not days.
This shape was left out on 2026-11-24 for want of an outside definition with numbers; this page gives one.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="flag_break",
    source='"Bear Flags and Pennants" and "Bear Flag and Pennant Breakdowns" (and the bull-flag mirror), https://swingtradebot.com/stock-screens/definitions',
    summary="-1 at the first close below a 5 to 15 bar pause that followed a fall of 5 ATR or more within 10 bars and gave back no more than half of it; +1 for the mirror image.",
    variants=[{"pole_atr": 5}],
    timed=False,
)

POLE_BARS, PAUSE_MIN, PAUSE_MAX = 10, 5, 15


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    prev_c = c.shift(1)
    tr = pd.concat([h - l, (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    atr = tr.rolling(24).mean()

    # a bar that ends a pole: its low is the lowest of the last 10 bars and the fall from their highest high is big enough
    top = h.rolling(POLE_BARS + 1).max()
    bot = l.rolling(POLE_BARS + 1).min()
    dn_end = (l <= bot) & ((top - l) >= p["pole_atr"] * atr)
    up_end = (h >= top) & ((h - bot) >= p["pole_atr"] * atr)

    dn = pd.Series(False, index=df.index)
    up = pd.Series(False, index=df.index)
    for m in range(PAUSE_MIN, PAUSE_MAX + 1):          # the pause is the m bars before this one
        e = m + 1                                      # the pole ended e bars ago
        p_hi = h.rolling(m).max().shift(1)             # highest high and lowest low of the pause
        p_lo = l.rolling(m).min().shift(1)
        # bear flag
        end_low, pole = l.shift(e), (top - l).shift(e)
        ok = dn_end.shift(e, fill_value=False) & (p_lo >= end_low) & (p_hi <= end_low + 0.5 * pole)
        dn |= ok & (c < p_lo)
        # bull flag
        end_high, pole_u = h.shift(e), (h - bot).shift(e)
        ok_u = up_end.shift(e, fill_value=False) & (p_hi <= end_high) & (p_lo >= end_high - 0.5 * pole_u)
        up |= ok_u & (c > p_hi)
    return np.where(dn & ~up, -1, np.where(up & ~dn, 1, 0))
