"""Inversion fair value gap: a three-bar gap that price later closes right through.

Sources (both read on 2026-12-22 through the page-reading helper):
- ICT Trading Concepts, "IFVG (Inversion Fair Value Gap): A Broken FVG Read in Reverse", ictradingconcepts.com/ict/ifvg/
  (October 2026). The first 40,000 characters came back word for word; the definition below is from that part.
- LuxAlgo library, "Inversion FVG", luxalgo.com/library/concept/inversion-fvg/ (no date).
What they say: a fair value gap is three bars in a row whose first and third bars do not overlap. A rising gap runs
from the high of bar 1 up to the low of bar 3; a falling gap from the low of bar 1 down to the high of bar 3. The gap
is expected to hold when price comes back. If instead a later bar's BODY closes beyond the far edge (below the high of
bar 1 for a rising gap, above the low of bar 1 for a falling gap), the gap is "inverted" and read the other way: a
broken rising gap points down, a broken falling gap points up. A wick through the gap does not count. The first page
is firm on the body close; the second calls it the common reading and says conventions differ.
Neither page gives a win rate, a sample size or any test. This is a chart-reading claim with no evidence behind it,
and the lab's earlier triggers from the same school (`fair_value_gap`, `order_block_retest`, `naked_poc_touch`,
`choch_break`) confirmed nothing.
Kept: the wick-to-wick gap, the body close beyond the far edge, the flipped direction, the event on the closing bar
(the first page allows entry on that close; the second waits for a retest, which is not coded).
Added by the lab, because the pages give no numbers: a gap counts only if it is at least 0.25 of the market's own
average bar range over the 24 bars before the pattern (the same floor as `fair_value_gap`'s first variant), and a gap
is forgotten `max_age` bars after it forms (the pages set no limit; one day and one week of bars are tried). Each gap
can fire once. A bar that inverts a rising and a falling gap at once gives no event.
Not `fair_value_gap`: that fires when the gap forms, this fires when it fails. Not the built-in breakout or sweep: the
level is the far edge of a three-bar gap, not a high or low of a fixed number of bars.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="fvg_inversion",
    source='ICT Trading Concepts, "IFVG (Inversion Fair Value Gap): A Broken FVG Read in Reverse", https://ictradingconcepts.com/ict/ifvg/ (2026); LuxAlgo library, "Inversion FVG", https://www.luxalgo.com/library/concept/inversion-fvg/',
    summary="-1 when a bar closes below the far edge of a rising three-bar gap formed within the last max_age bars; +1 when it closes above the far edge of a falling one.",
    variants=[{"max_age": 24}, {"max_age": 120}],
    timed=False,
)


def event(df, p):
    h = df["high"].to_numpy(float); l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    avg = (df["high"] - df["low"]).rolling(24).mean().shift(3).to_numpy(float)   # the 24 bars before the pattern
    n = len(c); out = np.zeros(n, dtype=int); max_age = int(p["max_age"])
    up = []        # rising gaps still alive: [bar the gap became known, far edge = high of bar 1]
    dn = []        # falling gaps still alive: [bar the gap became known, far edge = low of bar 1]
    for i in range(n):
        up = [g for g in up if i - g[0] <= max_age]
        dn = [g for g in dn if i - g[0] <= max_age]
        hit_dn = [g for g in up if c[i] < g[1]]          # body close below a rising gap: points down
        hit_up = [g for g in dn if c[i] > g[1]]          # body close above a falling gap: points up
        if hit_dn:
            up = [g for g in up if not c[i] < g[1]]
        if hit_up:
            dn = [g for g in dn if not c[i] > g[1]]
        if hit_dn and not hit_up:
            out[i] = -1
        elif hit_up and not hit_dn:
            out[i] = 1
        if i >= 2 and avg[i] > 0:                         # a gap known on this bar can be inverted from the next bar on
            if l[i] - h[i - 2] >= 0.25 * avg[i]:
                up.append((i, h[i - 2]))
            elif l[i - 2] - h[i] >= 0.25 * avg[i]:
                dn.append((i, l[i - 2]))
    return out
