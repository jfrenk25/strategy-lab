"""V pivot: a three-bar V whose middle low stands well below both neighbours, then a close above all three bars.

Source: T. Bulkowski, "V Pivot", thepatternsite.com/VPivot.html (page dated 17 December 2020; read on 2026-12-09
through the page-reading helper, which gave the rules in its own words). The page credits the shape to a reader
and defines it on WEEKLY stock bars: three bars in a row, the middle bar's low below both outer lows, each outer
low at least 2% above the middle low. No trend is required before it. The pattern counts once price closes above
the highest high of the three bars, and he buys there. His target (the pattern's height added to its top) is not
used: the screen applies its own exits.
Kept: three adjacent bars, the middle low under both outer lows by a set margin, and the close above the highest
high of the three as the event.
Changed: 1-hour bars instead of weeks. "2% above" is a stock price scale, so the margin is measured against the
market's own bars: `depth` times the average height (high minus low) of the 22 bars before the pattern. The 0.4
is the lab's translation, on the rough view that 2% is somewhat under half of a typical weekly stock bar; the page
gives no such ratio. The page sets no time limit for the breakout; here it must come within 5 bars of the pattern
(the 5 is the lab's, as in `two_tall`). The page has upward breaks only; the -1 event (an inverted V, then a close
under the lowest low of the three) is the lab's mirror image.
His own results, on weekly stock bars in bull markets: almost 1,400 trades, an average rise of 55%, 8% of trades
failing to clear break-even. He says about half of the Vs reverse a downtrend. No costs are mentioned.
Counted on the lab's bars before any result was seen: about 7,800 firings on fifteen markets in the screen years
(4,400 up, 3,400 down).
Not `three_bar` (there the third bar itself must close above both earlier highs and no depth is asked; here the
middle low must stand clear of both neighbours and the break comes on a later bar, above all three highs). Not
`dow_swing` (a swing low that is higher than the swing low before it) and not the built-in sweep or breakout.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="v_pivot",
    source='T. Bulkowski, "V Pivot", https://thepatternsite.com/VPivot.html',
    summary="+1 at the first close above a three-bar V (middle low below both outer lows by `depth` average bar heights) within 5 bars of it; -1 at the first close below an inverted three-bar V.",
    variants=[{"depth": 0.4}],
    timed=False,
)

WAIT = 5      # bars after the pattern in which the first close beyond it counts
LOOK = 22     # bars before the pattern that set the average height


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    avg = (h - l).rolling(LOOK).mean().shift(3)                 # the 22 bars that end just before the three-bar shape
    m = p["depth"] * avg
    # the shape is bars i-2, i-1, i; bar i-1 is the middle
    vee = (l.shift(2) - l.shift(1) >= m) & (l - l.shift(1) >= m) & (avg > 0)
    cap = (h.shift(1) - h.shift(2) >= m) & (h.shift(1) - h >= m) & (avg > 0)
    top = pd.concat([h, h.shift(1), h.shift(2)], axis=1).max(axis=1).where(vee)
    bot = pd.concat([l, l.shift(1), l.shift(2)], axis=1).min(axis=1).where(cap)

    out = np.zeros(len(df), dtype=int)
    cv = c.to_numpy()
    for j in range(1, WAIT + 1):                                # the shape ended j bars ago
        t = top.shift(j).to_numpy(); b = bot.shift(j).to_numpy()
        up = ~np.isnan(t); dn = ~np.isnan(b)
        for i in range(1, j):                                   # no earlier close beyond it
            ci = c.shift(i).to_numpy()
            up &= ~(ci > t); dn &= ~(ci < b)
        up &= cv > t; dn &= cv < b
        out = np.where(out != 0, out, np.where(up & ~dn, 1, np.where(dn & ~up, -1, 0)))   # the most recent shape wins
    return out
