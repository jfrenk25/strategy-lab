"""Sushi roll: five bars whose combined range is swallowed by the next five, read by where the last bar closes.

Source: Mark Fisher's sushi roll reversal from "The Logical Trader" (2002), as set out on Angel One's knowledge-centre
page "Sushi Roll Reversal Pattern" (angelone.in, updated 10 October 2026), read through the page reader in the session
that wrote this file. Billy Williams, "Inside Bar Patterns And The Sushi Roll" (technical.traders.com, 12 June 2012)
was read too: it agrees on five bars and five bars, says the count is "not set in stone" and gives no other number.
The book itself was not opened.

Rule on the page: ten bars in a row. The highest high of bars 6 to 10 is above the highest high of bars 1 to 5 AND the
lowest low of bars 6 to 10 is below the lowest low of bars 1 to 5. It points up when the last bar closes near the top
of the second group's range (after a fall), and down when it closes near the bottom (after a rise).

Kept: five and five bars, both strict comparisons, the close of the last bar deciding the side.
Changed or added by the lab, because the page gives no number for them:
- "near the top" is the top quarter of the second group's range, "near the bottom" the bottom quarter;
- the event fires on the first bar on which the two groups line up with that close and not again on the next bars
  while they still do (the page says both "ten consecutive bars" and "a rolling window");
- the prior fall or rise is left to the screen's trend filters, and the page's optional volume condition is left out;
- 1-hour bars. The page says any bar size.
Evidence in the sources: none. Neither page reports a test; a 2010 forum thread (elitetrader.com) has one poster
saying he found no statistical edge with 3 to 6 bars on stocks.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="sushi_roll",
    source='Mark Fisher, "The Logical Trader" (2002), sushi roll reversal, as set out at angelone.in/knowledge-center/online-share-trading/sushi-roll-reversal-pattern; also Billy Williams, technical.traders.com/tradersonline/display.asp?art=6783',
    summary="+1 when the last five bars make a higher high and a lower low than the five before them and this bar closes in the top quarter of their range, -1 when it closes in the bottom quarter; first bar only.",
    variants=[{"n": 5, "edge": 0.25}],
    timed=False,
)


def event(df, p):
    n = int(p["n"]); edge = float(p["edge"])
    h, l, c = df["high"], df["low"], df["close"]
    hi2 = h.rolling(n).max(); lo2 = l.rolling(n).min()          # the last n bars, this one included
    hi1 = hi2.shift(n); lo1 = lo2.shift(n)                      # the n bars before them
    swallow = (hi2 > hi1) & (lo2 < lo1)
    rng = hi2 - lo2
    pos = (c - lo2) / rng.where(rng > 0)                        # where this bar closes inside the second group's range
    up = swallow & (pos >= 1 - edge)
    dn = swallow & (pos <= edge)
    first_up = up & ~up.shift(1, fill_value=False)
    first_dn = dn & ~dn.shift(1, fill_value=False)
    return np.where(first_up, 1, np.where(first_dn, -1, 0))
