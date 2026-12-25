"""Harris's 3L-R: two lower lows in a row, then a bar whose high tops the high of three bars back (mirror for shorts).

Source: P. Pezzutti, "Short-Term Pattern: 3L-R", Traders.com Advantage / Working Money, 9 November 2005,
http://technical.traders.com/tradersonline/display.asp?art=2739 (read on 2026-12-25 through the page-reading helper).
The article restates a pattern from Michael Harris, "Stock Trading Techniques Based on Price Patterns" (2001); the book
itself was not opened. The article gives the long side on four daily bars: the low of yesterday is under the low of
two days ago, that low is under the low of three days ago, and today's high is above the high of three days ago; buy
at the next open. Shorts are "the opposite".
Kept: the three comparisons, the mirror for shorts, entry at the next bar.
Changed: daily stock bars became 1-hour bars; the article's example target and stop of 7% each (which it calls only an
illustration) are not used, because the screen applies its own exits.
What the source reports: no statistics at all, one chart example. Nothing here is expected to be special.
Not `three_bar` or `alexander_three_bar_close` (closes against the previous bars), not `hook_reversal` (an inside
bar), not the built-in sweep (a new n-bar low that is rejected within the same bar).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="harris_3lr",
    source='P. Pezzutti, "Short-Term Pattern: 3L-R" (after M. Harris, Stock Trading Techniques Based on Price Patterns, 2001), Traders.com Advantage, 9 November 2005, http://technical.traders.com/tradersonline/display.asp?art=2739',
    summary="+1 when the lows of the two bars before fell in a row and this bar's high is above the high of three bars back; -1 when the highs of the two bars before rose in a row and this bar's low is below the low of three bars back.",
    variants=[{"back": 3}],
    timed=False,
)


def event(df, p):
    h, l = df["high"], df["low"]
    b = int(p["back"])                                   # the article's pattern is four bars: back = 3
    up = (l.shift(1) < l.shift(2)) & (l.shift(2) < l.shift(b)) & (h > h.shift(b))
    dn = (h.shift(1) > h.shift(2)) & (h.shift(2) > h.shift(b)) & (l < l.shift(b))
    return np.where(up & ~dn, 1, np.where(dn & ~up, -1, 0))
