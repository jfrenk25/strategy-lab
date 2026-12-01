"""2-close reversal: a lower low and lower close, then a still lower low that closes above both earlier closes.

Source: T. Bulkowski, "Bullish 2-Close Reversal", thepatternsite.com/2Closebull.html (read on 2026-12-01 through the
page-reading helper, which gave the rules in its own words). The page defines a bullish three-bar shape on daily
bars. Bar 1 is any bar. Bar 2 has a low below bar 1's low and a close below bar 1's close. Bar 3 has a low below
bar 2's low and closes above the closes of both bar 1 and bar 2. No trend, size or volume condition.
Kept: the conditions exactly, with no numbers added.
Changed: the page gives only the bullish shape; the -1 event is the lab's mirror image, which is also the first three
bars of his "Bearish 2-Step Reversal" page (thepatternsite.com/2StepBear.html: a higher high and higher close, then a
still higher high that closes under bar 1's close). Bulkowski enters on a later move above the pattern; here the event
is the close of bar 3. 1-hour bars instead of days.
His own verdict is that it is a poor performer: level with his benchmark on stocks and below it on funds and crypto.
Counted on the lab's bars before any result was seen: about 12,600 firings on fifteen markets in the screen years.
Not `double_key_reversal` (there bar 2 closes higher, and bar 1 must close weak), not `smash_day` (a close above the
previous bar's high), not `three_bar` (the middle bar holds the low), not `turn_key`, and not the built-in sweep (one
bar through an old 24-bar or longer extreme).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="two_close_reversal",
    source='T. Bulkowski, "Bullish 2-Close Reversal", https://thepatternsite.com/2Closebull.html (mirror image: first three bars of https://thepatternsite.com/2StepBear.html)',
    summary="+1 when the previous bar made a lower low and lower close than the bar before it and this bar makes a still lower low but closes above both earlier closes; -1 for the mirror image.",
    variants=[{"mirror": 1}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    h1, l1, c1 = h.shift(2), l.shift(2), c.shift(2)      # bar 1
    h2, l2, c2 = h.shift(1), l.shift(1), c.shift(1)      # bar 2

    up = (l2 < l1) & (c2 < c1) & (l < l2) & (c > c1) & (c > c2)
    dn = (h2 > h1) & (c2 > c1) & (h > h2) & (c < c1) & (c < c2)
    if int(p["mirror"]) == 0:
        dn = dn & False
    return np.where(up, 1, np.where(dn, -1, 0))
