"""Hill's 3-bar momentum: three bars one way, each with a wider true range and a bigger step than the one before.

Source: J. R. Hill, "Stock & Commodity Market Trend Trading by Advanced Technical Analysis" (Commodity Research
Institute, 1977), as restated rule by rule on Oxford Strat's page "3-Bar Momentum Pattern"
(https://oxfordstrat.com/trading-strategies/3-bar-momentum-pattern/, read on 2026-12-07 through the page-reading
helper, which gave the six conditions in its own words; the book was not opened).
The page's bullish setup, on daily futures bars, with true high = max(high, previous close) and true low =
min(low, previous close):
  A  the true range grew on each of the last two bars;
  B  all three bars closed above their open;
  C  each close is above the one before;
  D  the last close-to-close step is larger than the step before it;
  E  the last rise in the high is larger than the rise before it;
  F  each low is above the one before.
The bearish setup is the mirror image (falling closes, a larger last fall in the close and in the low, falling highs).
Kept: all six conditions on both sides, with no numbers added. The event is marked at the close of the third bar,
and the page's entry is the next bar's open, which is what the screen does.
Changed: 1-hour bars instead of days. The page's trend filter (take longs only at a new n-bar high, with n swept from
2 to 100 and no default given) is left out: the page says that at n = 2 every setup is taken, and a new n-bar high is
the built-in breakout. Its exits (a time exit and a stop under the pattern) are replaced by the screen's standard exits.
The page's own verdict on 42 futures, 1980 to 2015: rating C, and it says the pattern has been weaker since 2007.
Counted on the lab's bars before any result was seen: about 5,000 firings on fifteen markets in the screen years.
Not the built-in streak (same-sign closes only, no range or step condition), not `cl_three_soldiers` (three up bars
opening inside the previous body after a downtrend), not `advance_block` (three up bars that are getting weaker, the
opposite shape) and not `acceleration` (a 24-bar or 72-bar return against the one before, as a z-score).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="hill_three_bar_momentum",
    source='J. R. Hill, "Stock & Commodity Market Trend Trading by Advanced Technical Analysis" (1977), via Oxford Strat, "3-Bar Momentum Pattern", https://oxfordstrat.com/trading-strategies/3-bar-momentum-pattern/',
    summary="+1 when three up bars in a row have rising closes and lows, a true range that grew twice, and a last step in the close and in the high larger than the step before; -1 for the mirror image.",
    variants=[{"bars": 3}],
    timed=False,
)


def event(df, p):
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    pc = c.shift(1)
    tr = np.maximum(h, pc) - np.minimum(l, pc)
    a = (tr > tr.shift(1)) & (tr.shift(1) > tr.shift(2))
    up_bar, dn_bar = c > o, c < o
    b_up = up_bar & up_bar.shift(1, fill_value=False) & up_bar.shift(2, fill_value=False)
    b_dn = dn_bar & dn_bar.shift(1, fill_value=False) & dn_bar.shift(2, fill_value=False)
    dc, dc1 = c - c.shift(1), c.shift(1) - c.shift(2)
    dh, dh1 = h - h.shift(1), h.shift(1) - h.shift(2)
    dl, dl1 = l - l.shift(1), l.shift(1) - l.shift(2)
    bull = a & b_up & (dc > 0) & (dc1 > 0) & (dc > dc1) & (dh > dh1) & (dl > 0) & (dl1 > 0)
    bear = a & b_dn & (dc < 0) & (dc1 < 0) & (-dc > -dc1) & (-dl > -dl1) & (dh < 0) & (dh1 < 0)
    return np.where(bull, 1, np.where(bear, -1, 0))
