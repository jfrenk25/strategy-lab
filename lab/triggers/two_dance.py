"""2-Dance: two bars in a row that are each nearly all shadow, then a close beyond the pair.

Source: T. Bulkowski, "2-Dance", thepatternsite.com/2Dance.html (read on 2026-12-02 through the page-reading helper,
which gave the rules in its own words). The page defines the pattern on daily bars: two adjacent bars; in each, a
shadow at least 3 times as tall as the body, and the longer shadow at least twice the shorter one. The long shadows
may sit on the same side or on opposite sides, the body's colour does not matter, and a bar whose four prices are
equal is left out. He buys on a move above the top of the pair; downward breaks lost money in his tests.
Kept: the three numbers (3 times the body, 2 times the other shadow, two adjacent bars) and the exclusion of a bar
with no range.
Changed: the page enters with a stop order above the pair at any later time; here the event is the first CLOSE
beyond the pair within 5 bars after it (the 5 is the lab's). The -1 event (first close under the pair's low) is the
same rule turned over; the page tested it and advises against it, and the screen tries both ways in any case. His
stop and target are not used. 1-hour bars instead of days.
His own results: a "lower mid-list" performer on stocks, near the top of his small patterns on funds, below his
benchmark on crypto in an uptrend.
Counted on the lab's bars before any result was seen: about 4,000 firings on fifteen markets in the screen years.
Not `a158_shadow` (ONE bar with a long upper or lower shadow, pointing away from the shadow: here two such bars in a
row are needed, the side of the shadow does not matter, and direction comes from the later close), not `tweezer`
(two bars with matching highs or lows), not `two_tall` (bar height, not shadow shape), and not the built-in breakout.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="two_dance",
    source='T. Bulkowski, "2-Dance", https://www.thepatternsite.com/2Dance.html',
    summary="+1 at the first close above two adjacent bars that each had one shadow at least 3 times the body and twice the other shadow, within 5 bars of the pair; -1 at the first close below the pair.",
    variants=[{"shadow": 3.0, "ratio": 2.0}],
    timed=False,
)

WAIT = 5      # bars after the pair in which the first close beyond it counts


def event(df, p):
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    body = (c - o).abs()
    upper = h - np.maximum(o, c)
    lower = np.minimum(o, c) - l
    longer = np.maximum(upper, lower); shorter = np.minimum(upper, lower)
    dancer = ((h - l) > 0) & (longer >= p["shadow"] * body) & (longer >= p["ratio"] * shorter) & (longer > 0)
    pair = dancer & dancer.shift(1, fill_value=False)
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
