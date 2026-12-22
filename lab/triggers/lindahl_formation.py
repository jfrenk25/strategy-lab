"""Lindahl buy and sell formations: a five-bar turn close to a recent low or high.

Source: Colin Alexander, "Timing Techniques for Commodity Futures Markets", chapter 4, rule 5 (the Lindahl buy and
sell rules), as set out on sacredtraders.com/price-rules-by-colin-alexander/ (article dated May 2020, updated May
2026; read in full on 2026-12-22 through the page-reading helper). The book was not opened.
The page's rule, bars lettered a to e:
- Buy, all within nine bars counted from the low bar a: bar b's high is above a's high; bar d's low is below bar c's
  low; on bar e the high is above d's high, the close is above d's close and the close is above e's own open.
- Sell, all within eight bars counted from the high bar a: b's low is below a's low; d's high is above c's high; on
  bar e the low is below d's low, the close is below d's close and the close is below e's open.
The page gives no stop number, no exit and no test result: an untested book rule.
Kept: every comparison above, the nine-bar and eight-bar limits, the event on bar e.
Read plainly where the page does not say: c, d and e are taken as three bars in a row (the two before the signal bar
and the signal bar); b is any bar after a and before c, so the five bars are five different bars; "the low bar a" is the bar with the lowest low of the
nine bars that end at e (the highest high of the eight bars for a sell), so nothing after a has undercut it.
Not the built-in sweep or breakout (no level of a fixed number of bars is crossed) and not `dow_swing` or
`choch_break` (no confirmed swing points): the bars are compared with their neighbours only.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="lindahl_formation",
    source='Colin Alexander, "Timing Techniques for Commodity Futures Markets", chapter 4, rule 5 (Lindahl buy and sell), as set out at https://sacredtraders.com/price-rules-by-colin-alexander/',
    summary="+1 when, within nine bars of a low, a bar has topped the low bar's high, the previous bar undercut the bar before it, and this bar tops the previous bar's high and closes above its close and its own open; -1 for the mirror image within eight bars of a high.",
    variants=[{"buy_bars": 9, "sell_bars": 8}],
    timed=False,
)


def event(df, p):
    o = df["open"].to_numpy(float); h = df["high"].to_numpy(float)
    l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    nb, ns = int(p["buy_bars"]), int(p["sell_bars"])
    out = np.zeros(len(c), dtype=int)
    for i in range(max(nb, ns) - 1, len(c)):
        buy = sell = False
        if h[i] > h[i - 1] and c[i] > c[i - 1] and c[i] > o[i] and l[i - 1] < l[i - 2]:
            s = i - nb + 1
            a = s + int(np.argmin(l[s:i + 1]))                 # the low bar of the nine bars ending here
            if a <= i - 4 and np.max(h[a + 1:i - 2]) > h[a]:   # some bar b after a and before c
                buy = True
        if l[i] < l[i - 1] and c[i] < c[i - 1] and c[i] < o[i] and h[i - 1] > h[i - 2]:
            s = i - ns + 1
            a = s + int(np.argmax(h[s:i + 1]))
            if a <= i - 4 and np.min(l[a + 1:i - 2]) < l[a]:
                sell = True
        if buy and not sell:
            out[i] = 1
        elif sell and not buy:
            out[i] = -1
    return out
