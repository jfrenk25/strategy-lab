"""Mass index reversal bulge: bar ranges widen sharply and then narrow again, read as the end of the current move.

Source: D. Dorsey's Mass Index (Technical Analysis of Stocks and Commodities, 1992), as set out on StockCharts
ChartSchool, "Mass Index", and on Wikipedia, "Mass index" (both read on 2026-11-29 through the page-reading helper;
Dorsey's article was not opened). Formula from those pages: take the 9-period exponential average of high minus low,
then the 9-period exponential average of that; the Mass Index is the 25-period sum of the first divided by the second,
so it sits near 25. A "reversal bulge" is a rise above 27 followed by a fall back below 26.5. The bulge has no
direction of its own: the pages say it warns that the existing trend may turn.
Kept: the formula and Dorsey's two levels (27 and 26.5). The levels are ratios of a market's ranges to its own recent
ranges, so they carry over between markets.
Changed: the pages leave the trend tool open (Wikipedia names a 9-period average, ChartSchool uses other indicators).
Here the trend is up when the 9-period exponential average of closes is above its value 9 bars earlier, and the event
points against it: -1 after an up move, +1 after a down move. That reading of "trend" is the lab's. ChartSchool notes
the index rarely passes 27 on daily bars and that some users lower the level; only Dorsey's own levels are used.
Not the built-in squeeze_break (a quiet stretch and then a break: this is the opposite order and has no break), not
vol_spike or big_bar (one bar), and not a crossover of price and an average: the signal comes from bar ranges alone.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="mass_index_bulge",
    source='D. Dorsey, Mass Index (1992), as described at https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/mass-index and https://en.wikipedia.org/wiki/Mass_index',
    summary="When the Mass Index (25-bar sum of the 9-bar average range over its own 9-bar average) falls back below lo after having been above hi: -1 if the 9-bar average close is above its level 9 bars ago, +1 if below.",
    variants=[{"hi": 27.0, "lo": 26.5}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    single = (h - l).ewm(span=9, adjust=False).mean()
    double = single.ewm(span=9, adjust=False).mean()
    mass = (single / double).rolling(25).sum()

    # 1 from the bar the index passes hi until it drops below lo, 0 after that
    state = pd.Series(np.where(mass > p["hi"], 1.0, np.where(mass < p["lo"], 0.0, np.nan)), index=df.index).ffill()
    bulge_done = (state == 0) & (state.shift(1) == 1)

    ema = c.ewm(span=9, adjust=False).mean()
    trend = ema - ema.shift(9)
    return np.where(bulge_done & (trend > 0), -1, np.where(bulge_done & (trend < 0), 1, 0))
