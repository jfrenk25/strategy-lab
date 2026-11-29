"""Turn-key: four bars that zig-zag, each dip making a lower low but a higher close.

Source: T. Bulkowski, "Bulkowski on the Bullish Turn-Key Pattern", thepatternsite.com/TurnkeyBull.html (first released
14 February 2025; read on 2026-11-29 through the page-reading helper). The page defines a bullish four-bar shape on
daily bars. Bar 1 is any bar. Bar 2 has a lower low than bar 1 and a higher close. Bar 3 has a higher high than bar 2
and a close below bar 2's close but above bar 1's. Bar 4 has a lower low than bar 3 and a higher close. An optional
extra rule asks bar 4 to close above bar 3's high.
Kept: the four-bar conditions exactly. The optional rule (strict=1 in the code) is NOT screened: counted on the lab's
bars before any result was seen, it fires about 540 times on fifteen markets in the three screen years, too few for
the screen's 150 trades once the filters are applied. The plain shape fires about 2,400 times.
Changed: the page gives only the bullish shape; the -1 event is the lab's mirror image (highs and lows swapped, closes
stepping down). Bulkowski enters on a later move above the pattern; here the event is the close of bar 4. His page
reports that the plain shape did worse than his benchmark on stocks, funds and crypto and that only the strict version
beat it on stocks in a downtrend, so this screens a shape its own source rates poorly.
Not `streak` (same-sign closes in a row: here closes alternate), not `smash_day`, `td_clop` or `three_line_strike`
(different bars and conditions), and not the built-in sweep (one bar poking through an old extreme and closing back).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="turn_key",
    source='T. Bulkowski, "Bulkowski on the Bullish Turn-Key Pattern", https://www.thepatternsite.com/TurnkeyBull.html',
    summary="+1 when bar 2 has a lower low and higher close than bar 1, bar 3 a higher high and a close between those two closes, and this bar a lower low and higher close than bar 3; -1 for the mirror image.",
    variants=[{"strict": 0}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    h1, l1, c1 = h.shift(3), l.shift(3), c.shift(3)
    h2, l2, c2 = h.shift(2), l.shift(2), c.shift(2)
    h3, l3, c3 = h.shift(1), l.shift(1), c.shift(1)

    up = (l2 < l1) & (c2 > c1) & (h3 > h2) & (c3 < c2) & (c3 > c1) & (l < l3) & (c > c3)
    dn = (h2 > h1) & (c2 < c1) & (l3 < l2) & (c3 > c2) & (c3 < c1) & (h > h3) & (c < c3)
    if int(p["strict"]) == 1:
        up = up & (c > h3)
        dn = dn & (c < l3)
    return np.where(up, 1, np.where(dn, -1, 0))
