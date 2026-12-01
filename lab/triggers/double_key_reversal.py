"""Double-key reversal: a weak close, then two bars in a row that each make a lower low yet close higher.

Source: T. Bulkowski, "Bullish Double-Key Reversal", thepatternsite.com/DoubleKeyBull.html (read on 2026-12-01
through the page-reading helper, which gave the rules in its own words). The page defines a bullish three-bar shape on
daily stock bars. Bar 1 closes in the lowest quarter of its own range. Bar 2 makes a lower low than bar 1 but closes
above bar 1's close. Bar 3 makes a lower low than bar 2 but closes above bar 2's close.
Kept: the three conditions and the 25% figure.
Changed: the page says a bearish version exists (and did worse) without stating it; the -1 event here is the lab's
mirror image (a close in the top quarter, then two higher highs with lower closes). The page also mentions, as
untested extras, a short second bar and an outside third bar: left out. Bulkowski enters on a later upward move and
sorts results by a five-day trend the page does not define; here the event is the close of bar 3 and the screen's own
filters do the sorting. 1-hour bars instead of days.
His own results are plain: below his benchmark on stocks in an uptrend, level with it in a downtrend, a little above
on funds; the crypto sample is 67 trades.
Counted on the lab's bars before any result was seen: about 2,150 firings on fifteen markets in the screen years.
Not `turn_key` (two such bars with a different bar between them, four bars), not the built-in sweep (one bar through
an old 24-bar or longer extreme), not `smash_day`, `three_bar` or `hook_reversal` (other conditions), and not the
built-in streak (closes only).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="double_key_reversal",
    source='T. Bulkowski, "Bullish Double-Key Reversal", https://thepatternsite.com/DoubleKeyBull.html',
    summary="+1 when bar 1 closed in the bottom quarter of its range and each of the next two bars made a lower low but a higher close than the bar before; -1 for the mirror image.",
    variants=[{"edge": 0.25}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    h1, l1, c1 = h.shift(2), l.shift(2), c.shift(2)      # bar 1
    h2, l2, c2 = h.shift(1), l.shift(1), c.shift(1)      # bar 2
    rng1 = h1 - l1
    e = p["edge"] * rng1

    up = (rng1 > 0) & ((c1 - l1) <= e) & (l2 < l1) & (c2 > c1) & (l < l2) & (c > c2)
    dn = (rng1 > 0) & ((h1 - c1) <= e) & (h2 > h1) & (c2 < c1) & (h > h2) & (c < c2)
    return np.where(up, 1, np.where(dn, -1, 0))
