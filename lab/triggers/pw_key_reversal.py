"""Key reversal bar: an outside bar at a 10-bar extreme, after a move, that closes back beyond the two closes before it.

Source: PatternsWizard, "Key reversal bar pattern: tested on 6 markets", https://patternswizard.com/key-reversal-bar-pattern/
(read on 2026-12-31 through the page-reading helper; the detection rule was read word for word).
Bullish: an outside bar (higher high and lower low than the bar before) that makes the lowest low of the previous 10
bars, is at least as wide as their average range, and closes above the two previous closes. Prior move, from the
page's mechanics section: the close before the bar is at least 1 ATR below the close 10 bars earlier and in the lower
half of the last 40 closes. Bearish is the mirror image.
Kept: every number above (10 bars, the average range, two closes, 1 ATR over 10 bars, 40 closes), both sides.
Changed: daily bars became 1-hour bars; the page's 2:1 trade is not used, because the screen applies its own exits.
Added by the lab, because the page does not say: ATR is a plain 14-bar average of the true range, and "the lower half
of the last 40 closes" is read as below the median of the 40 closes ending at the bar before.
What the source reports (daily bars, six asset classes, 1970 to 2026, before costs): bullish 23,281 cases, target hit
38.4% against 36.0% on random dates; bearish 39,867 cases, 27.8% against 28.5%. Its verdict: no clear edge on either.
Nothing here is expected to be special.
Not the built-in sweep (a new n-bar extreme rejected inside one bar, with no outside-bar, width or two-close test),
not `double_key_reversal` or `turn_key` (runs of lower lows with higher closes), not `davey_inout_momentum` (an
inside bar next to an outside bar).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="pw_key_reversal",
    source='PatternsWizard, "Key reversal bar pattern: tested on 6 markets", https://patternswizard.com/key-reversal-bar-pattern/',
    summary="+1 when, after a fall of 1 ATR or more over 10 bars, an outside bar makes the lowest low of the previous `n` bars, is at least as wide as their average and closes above the two closes before it; -1 for the mirror image after a rise.",
    variants=[{"n": 10}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    n = int(p["n"])
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean().shift(1)                # known at the bar before
    rng = h - l
    outside = (h > h.shift(1)) & (l < l.shift(1))
    wide = rng >= rng.rolling(n).mean().shift(1)
    mid40 = c.rolling(40).median().shift(1)             # median of the 40 closes ending at the bar before
    fell = (pc <= c.shift(n + 1) - atr) & (pc < mid40)
    rose = (pc >= c.shift(n + 1) + atr) & (pc > mid40)
    up = outside & wide & (l < l.rolling(n).min().shift(1)) & (c > pc) & (c > c.shift(2)) & fell
    dn = outside & wide & (h > h.rolling(n).max().shift(1)) & (c < pc) & (c < c.shift(2)) & rose
    return np.where(up & ~dn, 1, np.where(dn & ~up, -1, 0))
