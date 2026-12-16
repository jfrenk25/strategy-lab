"""Order block retest: price comes back to the last opposite bar before a move that broke a swing point.

Sources, both read on 2026-12-16 through the page-reading helper: The Inner Circle Traders, "ICT Order Block
Trading: What It Is and How to Trade It" (theinnercircletraders.com/ict-order-block/, updated July 2026; an
education site for the "ICT" method of Michael Huddleston, whose own material was not opened) and Tradeify, "ICT
Trading Concepts Explained With Measured Base Rates" (tradeify.co/education/ict-trading-concepts-explained, updated
8 December 2026; a prop firm's page).
The rule as the pages give it: a bullish order block is the last bar that closed down before a strong rally; the
rally ("displacement": large-bodied bars) has to break a structural swing point, and a close, not a wick, counts as
a break. The trade is taken when price later comes back into that bar's range, as long as the block is unused and
price has not closed through its far side. Bearish is the mirror image. Neither page gives a number for the size
of the move, for what a swing point is in this rule, or for how long a block lives. Neither gives a result for
order blocks; the second page's own counts for the related sweep and gap ideas show no edge over a plain baseline.
Kept: the last opposite-closing bar before the break, the break by a close, the zone as that bar's whole range,
the event at the first return into the zone, and the far-side close as the end of the block.
Changed or added by the lab, because the pages give no numbers:
- A swing high is a bar whose high is above the highs of the two bars on each side (the second page uses this
  definition in its own study of sweeps). Only the most recent confirmed, unbroken swing on each side is watched.
- "Displacement": the bar that closes through the swing point closes in the direction of the break and has a range
  of at least `k` times the average range of the 24 bars before it.
- The order block is looked for among the `back` bars before the breaking bar.
- A block lives `life` bars after the break. The event is the first bar after the break that trades into the
  zone; it counts only if that bar does not close beyond the far side. Either way the block is then used up.
Not `fair_value_gap` (the three-bar gap itself, no return), not the built-in sweep or breakout (no zone, no
return) and not `brooks_high2` (a pullback counted in bars above an average).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="order_block_retest",
    source='The Inner Circle Traders, "ICT Order Block Trading", https://www.theinnercircletraders.com/ict-order-block/ (2026); Tradeify, "ICT Trading Concepts Explained With Measured Base Rates", https://tradeify.co/education/ict-trading-concepts-explained (2026)',
    summary="+1 at the first bar that trades back into the range of the last down-closing bar before a wide bar closed above the latest swing high, unless it closes below that range; -1 for the mirror image.",
    variants=[{"k": 1.0, "back": 5, "life": 48}, {"k": 1.5, "back": 5, "life": 48}],
    timed=False,
)


def event(df, p):
    k = float(p["k"]); back = int(p["back"]); life = int(p["life"])
    o = df["open"].to_numpy(float); h = df["high"].to_numpy(float); l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    n = len(df); out = np.zeros(n, dtype=np.int64)
    avg = (df["high"] - df["low"]).rolling(24).mean().shift(1).to_numpy(float)      # the 24 bars before this one
    sh = np.nan; sl = np.nan                     # latest confirmed, unbroken swing high and swing low
    bull = []; bear = []                         # live blocks: (zone low, zone high, last bar on which it is alive)
    for i in range(4, n):
        j = i - 2                                # bar j has two bars on each side now
        if h[j] > max(h[j - 2], h[j - 1], h[j + 1], h[j + 2]):
            sh = h[j]
        if l[j] < min(l[j - 2], l[j - 1], l[j + 1], l[j + 2]):
            sl = l[j]
        # returns into live blocks (made on earlier bars)
        sig = 0
        keep = []
        for z in bull:
            if i > z[2]:
                continue
            if l[i] <= z[1]:
                if c[i] >= z[0]:
                    sig += 1
            else:
                keep.append(z)
        bull = keep
        keep = []
        for z in bear:
            if i > z[2]:
                continue
            if h[i] >= z[0]:
                if c[i] <= z[1]:
                    sig -= 1
            else:
                keep.append(z)
        bear = keep
        out[i] = int(np.sign(sig))
        # new blocks from a break on this bar
        wide = avg[i] > 0 and (h[i] - l[i]) >= k * avg[i]
        if not np.isnan(sh) and c[i] > sh:
            if wide and c[i] > o[i]:
                for m in range(i - 1, max(i - 1 - back, -1), -1):
                    if c[m] < o[m]:
                        bull.append((l[m], h[m], i + life)); break
            sh = np.nan
        if not np.isnan(sl) and c[i] < sl:
            if wide and c[i] < o[i]:
                for m in range(i - 1, max(i - 1 - back, -1), -1):
                    if c[m] > o[m]:
                        bear.append((l[m], h[m], i + life)); break
            sl = np.nan
    return out
