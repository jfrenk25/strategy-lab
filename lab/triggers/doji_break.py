"""Doji break: a bar that closes almost where it opened, then a close beyond that bar's high or low.

Source: Oxford Strat's pages "Doji Pattern - Trend" and "Doji Pattern - Reversal"
(https://oxfordstrat.com/trading-strategies/doji-trend-1/ and .../doji-countertrend-1/, read on 2026-12-08 through the
page-reading helper, which gave the conditions in its own words; the pages cite no book).
The pages' setup on daily futures bars: yesterday is a doji, meaning its body |close - open| is at most a small share
of its range (the text says 5%; the settings table sweeps 0 to 30% and names no default). Long: buy on a move above
the doji's high. Short: sell on a move below the doji's low. One page adds a filter with the trend, the other against
it (yesterday's close against the close n bars back, n swept from 1 to 40, no default).
Kept: the doji bar with the 5% figure from the text and the break of its high or low.
Changed: 1-hour bars instead of days; the break must be a close beyond the doji's high or low, not a touch of a
resting order (as in `smash_day` and `smash_hidden`); the trend filter is left out, since it has no default and the
screen applies its own with-trend and against-trend filters; the pages' exits (20 days, a quick stop behind the entry
bar, 6 ATR) are replaced by the screen's standard exits.
The pages' own verdict on 42 futures, 1980 to 2011: rating C with the trend, D against it.
Not `a158_shadow` (a long shadow alone, against 500 bars, no second bar; doji alone was left out on 2026-11-23 for
that reason), not the built-in big_bar or breakout (the bar before must be a doji; the break is of one bar only).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="doji_break",
    source='Oxford Strat, "Doji Pattern - Trend" and "Doji Pattern - Reversal", https://oxfordstrat.com/trading-strategies/doji-trend-1/',
    summary="+1 when the previous bar's body is at most 5% of its range and this bar closes above its high; -1 when this bar closes below its low.",
    variants=[{"body": 0.05}],
    timed=False,
)


def event(df, p):
    b = float(p["body"]); o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    o1, h1, l1, c1 = o.shift(1), h.shift(1), l.shift(1), c.shift(1)
    r1 = h1 - l1
    doji = (r1 > 0) & ((c1 - o1).abs() <= b * r1)
    return np.where(doji & (c > h1), 1, np.where(doji & (c < l1), -1, 0))
