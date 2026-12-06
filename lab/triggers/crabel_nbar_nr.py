"""Narrowest two-bar (or three-bar) range, then a move away from the next open (Toby Crabel's 2-Bar NR).

Source: T. Crabel, "Day Trading with Short Term Price Patterns and Opening Range Breakout" (1990), as specified on
Oxford Strat's "Toby Crabel: Narrow Range" pages (oxfordstrat.com/trading-strategies/narrow-range/ and its 2-bar page,
read 2026-12-06 through the page-reading helper; the book was not opened). The page's rule: the high-to-low range of
the last N days taken together is narrower than that of any N-day stretch in the previous 20 days (N = 2 is Crabel's
2-Bar NR; the page also tests larger N). The next day is traded as an opening range breakout: buy at the open plus
the "stretch", sell at the open minus it, where the stretch is twice the 10-day average of the smaller of
(high - open) and (open - low). The page tested 42 futures, 1980 to 2013, and grades the 2-bar version C; its
result tables are pictures and were not read.
Kept: the N-bar range against the previous 20, the stretch formula with its 10-bar average and factor of 2, and the
entry on the bar after the pattern.
Changed: days become 1-hour bars; the event is the bar after the pattern CLOSING beyond its open plus or minus the
stretch (the page uses a resting stop order at that level); the page's time exit and 6-ATR stop are replaced by the
screen's standard exits.
Different from `crabel_idnr` (one inside bar that is the narrowest single bar of 4 or 7), from the built-in
squeeze_break (the width of a 24- or 72-bar range) and from `open_distance` (a move from the session open with no
narrow-range setup).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="crabel_nbar_nr",
    source='T. Crabel, "Day Trading with Short Term Price Patterns and Opening Range Breakout" (1990), 2-Bar NR, via https://oxfordstrat.com/trading-strategies/narrow-range/',
    summary="The n bars before this one had, taken together, a narrower range than any n-bar stretch in the look bars before them: +1 if this bar closes above its open by more than twice the 10-bar average of min(high-open, open-low), -1 if it closes that far below.",
    variants=[{"n": 2, "look": 20}, {"n": 3, "look": 20}],
    timed=False,
)


def event(df, p):
    n = int(p["n"]); look = int(p["look"])
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    rng = h.rolling(n).max() - l.rolling(n).min()            # range of the n bars ending at each bar
    prev_min = rng.shift(1).rolling(look).min()              # narrowest such range among the look windows ending earlier
    setup = (rng < prev_min).shift(1, fill_value=False)      # the pattern ended on the bar before this one
    noise = np.minimum(h - o, o - l)
    stretch = 2.0 * noise.rolling(10).mean().shift(1)        # from the 10 bars before this one
    up = setup & (c > o + stretch) & (stretch > 0)
    dn = setup & (c < o - stretch) & (stretch > 0)
    return np.where(up, 1, np.where(dn, -1, 0))
