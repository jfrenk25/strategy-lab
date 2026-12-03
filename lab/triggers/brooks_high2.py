"""High 2 and Low 2: the second attempt to resume a trend after a pullback (Al Brooks' bar counting).

Source: Al Brooks, "Reading Price Charts Bar by Bar" (2009), as described on two public pages read on 2026-12-03
through the page-reading helper: luxalgo.com/library/concept/bar-counting-h1-h2 and
tradingpedia.com/price-action-trading/counting-bars-to-detect-end-of-corrections. The book was not opened.
What the pages agree on: in a pullback within an up move, a High 1 is the first bar whose high is above the previous
bar's high; if the up move does not resume and price goes sideways or lower again, the next bar whose high is above
the previous bar's high is a High 2. Low 1 and Low 2 are the mirror image with lows. The High 2 is the one Brooks
treats as the standard entry.
Taken from the LuxAlgo page: the count is made while price holds above a rising 20-bar exponential average, and it
restarts when price makes a new extreme of the move.
Not used: Tradingpedia's extra condition of a small trendline break between High 1 and High 2 (no numbers given), its
variant that counts bearish closes as a leg, and the entry by stop order one tick above the bar.
The lab's own choices, since the pages give no numbers for them: "a new extreme of the move" is a high above the
highest high of the 20 bars before it; the count also restarts when a bar closes on the wrong side of the average;
"sideways or lower again" is at least one bar with a high below the previous bar's high.
Not the built-in streak or breakout (no run of closes, no n-bar extreme at the event), not `dow_swing` (no break of a
swing point) and not `td_setup` (a count of closes against the close four bars back).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="brooks_high2",
    source='Al Brooks, "Reading Price Charts Bar by Bar" (2009), bar counting as described at https://www.luxalgo.com/library/concept/bar-counting-h1-h2/ and https://www.tradingpedia.com/price-action-trading/counting-bars-to-detect-end-of-corrections',
    summary="+1 at the second bar that tops the previous bar's high (each after at least one lower high) since the last 20-bar high, while the close is above a rising 20-bar EMA; -1 for the mirror image.",
    variants=[{"count": 2}],
    timed=False,
)


def _side(hi, ext_break, trend_ok, k):
    """hi: highs (or negated lows). ext_break: bar makes a new extreme of the move. trend_ok: right side of the average."""
    n = len(hi)
    out = np.zeros(n, dtype=bool)
    count, pulled = 0, False
    for t in range(1, n):
        if ext_break[t] or not trend_ok[t]:
            count, pulled = 0, False
            continue
        if hi[t] < hi[t - 1]:
            pulled = True
        elif hi[t] > hi[t - 1] and pulled:
            count += 1
            pulled = False
            if count == k:
                out[t] = True
    return out


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    ema = c.ewm(span=20, adjust=False, min_periods=20).mean()
    rising = (ema > ema.shift(1)).to_numpy()
    falling = (ema < ema.shift(1)).to_numpy()
    above = (c > ema).to_numpy()
    below = (c < ema).to_numpy()
    new_high = (h > h.rolling(20).max().shift(1)).to_numpy()
    new_low = (l < l.rolling(20).min().shift(1)).to_numpy()
    k = int(p["count"])
    up = _side(h.to_numpy(), new_high, above & rising, k)
    dn = _side(-l.to_numpy(), new_low, below & falling, k)
    return np.where(up, 1, np.where(dn, -1, 0))
