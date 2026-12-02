"""2-Tall: two bars in a row that are each far taller than the recent average, then a close beyond the pair.

Source: T. Bulkowski, "2-Tall", thepatternsite.com/TallDance.html (read on 2026-12-02 through the page-reading
helper, which gave the rules in its own words). The page defines the pattern on daily bars: two adjacent bars, each
at least 2 times the average bar height (high minus low) of the 22 bars before the pattern. It also reports a looser
1.5 times version, which it says is more common. He buys on a move above the top of the pair and tested upward
breaks only.
Kept: two adjacent tall bars, the 22-bar average taken from the bars before the pair, and both of the page's
multiples (2 and 1.5) as the two variants.
Changed: the page enters with a stop order above the pair at any later time; here the event is the first CLOSE
beyond the pair within 5 bars after it (the 5 is the lab's, to keep the event tied to the pattern). The page tested
upward breaks only; the -1 event (first close under the pair's low) is the lab's mirror image. His stop and target
are not used: the screen applies its own exits. 1-hour bars instead of days.
His own results: better than his benchmark on stocks, best as a reversal of a downtrend, worse than the benchmark on
funds in a downtrend, and a crypto sample of 58 trades he warns not to trust.
Counted on the lab's bars before any result was seen: about 4,000 firings (k of 2) and 11,700 (k of 1.5) on fifteen
markets in the screen years.
Not the built-in big_bar (ONE bar over a multiple of the ATR, pointing the way it closed within itself: here two tall
bars in a row are needed, their own direction does not matter, and the event is a later close beyond both). Not the
built-in breakout (a close beyond a 24-bar or longer range, no shape), and not `strong_bar_inside` or `crabel_idnr`
(a narrow bar after a wide one; 2-Did was left out on 2026-12-01 for that reason, 2-Tall has no inside bar).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="two_tall",
    source='T. Bulkowski, "2-Tall", https://www.thepatternsite.com/TallDance.html',
    summary="+1 at the first close above two adjacent bars that were each k times taller than the average of the 22 bars before them, within 5 bars of the pair; -1 at the first close below the pair.",
    variants=[{"k": 2.0}, {"k": 1.5}],
    timed=False,
)

WAIT = 5      # bars after the pair in which the first close beyond it counts
LOOK = 22     # bars before the pair that set the average height


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    rng = h - l
    # pair = bars i-1 and i; the average height comes from the 22 bars that end at i-2
    avg = rng.rolling(LOOK).mean().shift(2)
    pair = (rng >= p["k"] * avg) & (rng.shift(1) >= p["k"] * avg) & (avg > 0)
    top = np.maximum(h, h.shift(1)).where(pair)
    bot = np.minimum(l, l.shift(1)).where(pair)

    out = np.zeros(len(df), dtype=int)
    cv = c.to_numpy()
    for j in range(1, WAIT + 1):                      # the pair ended j bars ago
        t = top.shift(j).to_numpy(); b = bot.shift(j).to_numpy()
        ok = ~np.isnan(t)
        for i in range(1, j):                         # no earlier close beyond the pair
            ci = c.shift(i).to_numpy()
            ok &= ~((ci > t) | (ci < b))
        up = ok & (cv > t); dn = ok & (cv < b)
        out = np.where(out != 0, out, np.where(up, 1, np.where(dn, -1, 0)))   # the most recent pair wins
    return out
