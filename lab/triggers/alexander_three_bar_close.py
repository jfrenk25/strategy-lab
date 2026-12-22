"""Three-Bar Close: three closes in the upper half of their bars, then a close in the top quarter.

Source: Colin Alexander, "Timing Techniques for Commodity Futures Markets", chapter 4 ("price rules"), as set out on
sacredtraders.com/price-rules-by-colin-alexander/ (article dated May 2020, updated May 2026; read in full on
2026-12-22 through the page-reading helper). The book itself was not opened and the page gives no year for it.
The page's rule 1: a buy needs three bars in a row that each close in the upper half of their own range, completed by
a bar that closes in the top 25% of its range; the sell is the mirror image. Act on the completing bar and do not
chase a missed signal. The page gives no stop number, no exit and no test result, so this is an untested book rule.
Kept: the three upper-half closes, the top-quarter completing close, the direction, one signal per run.
Read plainly where the page is loose: it also says a mid-range close is "neutral" and does not reset the count, and
that a pattern can take four or five bars. Here the completing bar may come after more than three upper-half closes
(so a four or five bar pattern counts), but a close in the lower half ends the run. A bar with no range ends it too.
Not coded: the page's other rules. Its reversal, gap and island shortcuts lean on definitions from a chapter the page
does not show; its Lindahl formation is the separate trigger `lindahl_formation`.
Not the built-in streak (closes against the previous close) and not `alpha054` or `a158_shadow` (one bar's shape
measured against the market's past): this is a count of where each close sits inside its own bar.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="alexander_three_bar_close",
    source='Colin Alexander, "Timing Techniques for Commodity Futures Markets", chapter 4, rule 1 (Three-Bar Close), as set out at https://sacredtraders.com/price-rules-by-colin-alexander/',
    summary="+1 at the first top-quarter close that follows n or more closes in a row in the upper half of their bars; -1 at the first bottom-quarter close after n or more in the lower half.",
    variants=[{"n": 3}],
    timed=False,
)


def event(df, p):
    h = df["high"].to_numpy(float); l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    rng = h - l
    pos = np.where(rng > 0, (c - l) / np.where(rng > 0, rng, 1.0), np.nan)   # 0 = close at the low, 1 = at the high
    n = int(p["n"]); out = np.zeros(len(c), dtype=int)
    up = dn = 0                  # closes in a row in the upper (lower) half, before this bar
    up_done = dn_done = False    # this run has already given its signal
    for i in range(len(c)):
        x = pos[i]
        if x != x:                                   # no range: the run ends
            up = dn = 0; up_done = dn_done = False
            continue
        if up >= n and not up_done and x >= 0.75:
            out[i] = 1; up_done = True
        elif dn >= n and not dn_done and x <= 0.25:
            out[i] = -1; dn_done = True
        if x > 0.5:
            up += 1; dn = 0; dn_done = False
        elif x < 0.5:
            dn += 1; up = 0; up_done = False
        else:
            up = dn = 0; up_done = dn_done = False
    return out
