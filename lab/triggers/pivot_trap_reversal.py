"""A break of a swing point that fails on a strong reversal bar (Crabel's and Wyckoff's upthrust and spring).

Source: Oxford Strat, "Reversal Patterns: Part 1" (oxfordstrat.com/trading-strategies/reversal-patterns-1/, 2018,
read 2026-12-06 through the page-reading helper), which cites T. Crabel, "Day Trading with Short Term Price Patterns
and Opening Range Breakout" (1990) and names R. Wyckoff. The page's rule, with its defaults:
  a supply pivot is a high with 5 lower highs on each side; a demand pivot is a low with 5 higher lows on each side;
  top reversal (short): price trades above a supply pivot and, within 5 bars of that first break, a bar
    (A) closes below the two closes before it, (B) closes below the pivot, (C) closes below its own open and below
    the middle of its range, and (D) has a wider range than the bar before it;
  bottom reversal (long): the mirror image at a demand pivot.
The page tested 42 futures, 1980 to 2018: profit factor 0.94 with a target of twice the risk and 1.09 with eight
times, grade C, "very sensitive to trading costs". So the source itself reports little or no edge.
Kept: the pivot size of 5, the 5-bar window and the four conditions on the reversal bar.
Changed: days become 1-hour bars. A pivot is used only once 5 later bars have confirmed it, and only the most
recent confirmed pivot on each side is watched. The window is the bar of the first break and the 5 bars after it;
the middle of the range is (high + low) / 2, which the page does not spell out. One event per pivot.
Different from the built-in sweep (a bar that pokes through an n-bar extreme and closes back inside, in one bar,
with no pivot and no conditions on the bar's shape) and from `lmw_double` (two tops of similar height).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="pivot_trap_reversal",
    source='Oxford Strat, "Reversal Patterns: Part 1", https://oxfordstrat.com/trading-strategies/reversal-patterns-1/, after T. Crabel (1990) and R. Wyckoff',
    summary="-1 when, within `trap` bars of the first trade above the latest swing high (size `size`), a bar closes below the two closes before it, below the swing high, below its open and its mid-point, with a wider range than the bar before; +1 for the mirror image at a swing low.",
    variants=[{"size": 5, "trap": 5}],
    timed=False,
)


def event(df, p):
    k = int(p["size"]); trap = int(p["trap"])
    o = df["open"].to_numpy(float); h = df["high"].to_numpy(float); l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    n = len(df); out = np.zeros(n, dtype=int)
    rng = h - l; mid = (h + l) / 2.0
    sup = np.nan; sup_left = -1          # watched swing high; bars left in its window (-1: not broken yet, -2: used up)
    dem = np.nan; dem_left = -1
    for i in range(2 * k, n):
        j = i - k                        # bar j can be confirmed as a pivot now: k bars on each side are known
        if h[j] > h[j - k:j].max() and h[j] > h[j + 1:i + 1].max():
            sup, sup_left = h[j], -1
        if l[j] < l[j - k:j].min() and l[j] < l[j + 1:i + 1].min():
            dem, dem_left = l[j], -1
        if sup_left == -1 and not np.isnan(sup) and h[i] > sup:
            sup_left = trap + 1          # this bar and the `trap` bars after it
        if dem_left == -1 and not np.isnan(dem) and l[i] < dem:
            dem_left = trap + 1
        wide = rng[i] > rng[i - 1]
        if sup_left > 0:
            if c[i] < c[i - 1] and c[i] < c[i - 2] and c[i] < sup and c[i] < o[i] and c[i] < mid[i] and wide:
                out[i] = -1; sup_left = -2
            else:
                sup_left -= 1
                if sup_left == 0: sup_left = -2
        if dem_left > 0:
            if c[i] > c[i - 1] and c[i] > c[i - 2] and c[i] > dem and c[i] > o[i] and c[i] > mid[i] and wide:
                out[i] = 1 if out[i] == 0 else 0; dem_left = -2
            else:
                dem_left -= 1
                if dem_left == 0: dem_left = -2
    return out
