"""Williams VIX Fix spike: a drop from the recent closing high that is large against its own recent past.

Source: Larry Williams, "The VIX Fix", Active Trader magazine, December 2007. The article was not opened. The
formula and the spike rule were read on 2026-12-20 from a public description
(luxalgo.com/library/concept/williams-vix-fix), which gives:
    WVF = 100 * (highest close of the last 22 bars, this bar included - this bar's low) / that highest close
and, from a widely used open-source script (not from Williams), a spike when WVF is at or above its 20-bar
average plus 2 standard deviations, or at or above 0.85 times its own 50-bar high.
The page reads a spike as a selling extreme, a possible start of a bottom: +1. It says a spike is not a buy
signal by itself, that declines print several spikes in a row, and that a common confirmation is the reading
falling back under the thresholds. It gives no test results, and says no numbers carry over between markets.
Kept: the formula with 22, and the spike rule with 20, 2, 50 and 0.85.
Changed: the event fires once, on the first bar of a spike (variant when=0) or on the first bar after a spike
has ended (variant when=1, the page's "falls back" confirmation without its price condition). The source uses
daily bars; these are hourly bars. The top version (-1) is described on the page in words only (lowest close in
place of highest close, the bar's high in place of its low); the formula 100 * (high - lowest close) / lowest
close is the lab's literal reading of those words.
Not a repeat: `ql_williams_r` places the close inside the high-low range of the window; `zmove` scales one move by
volatility; breakout asks for a new extreme. This measures the fall from the closing high in percent and compares
it only with its own last 20 and 50 readings. It is still a "big drop against recent drops" event, close to the
fade side of zmove in spirit, and nothing special is expected.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="williams_vix_fix",
    source='Larry Williams, "The VIX Fix", Active Trader, December 2007, as described at https://www.luxalgo.com/library/concept/williams-vix-fix/ (spike rule from the open-source script that page cites)',
    summary="+1 at the start (or, second variant, the end) of a spike in the percent drop from the 22-bar closing high; -1 for the mirror spike in the rise from the 22-bar closing low.",
    variants=[{"when": 0}, {"when": 1}],
    timed=False,
)

N, BB, K, RNG, FRAC = 22, 20, 2.0, 50, 0.85


def _spike(x):
    upper = x.rolling(BB).mean() + K * x.rolling(BB).std(ddof=0)
    high = FRAC * x.rolling(RNG).max()
    return ((x >= upper) | (x >= high)) & (x > 0) & upper.notna() & high.notna()


def event(df, p):
    c, h, l = df["close"], df["high"], df["low"]
    hc = c.rolling(N).max()
    lc = c.rolling(N).min()
    bottom = _spike(100.0 * (hc - l) / hc)          # fear spike: read as a possible bottom
    top = _spike(100.0 * (h - lc) / lc)             # mirror: read as a possible top
    if int(p["when"]) == 0:
        up = bottom & ~bottom.shift(1, fill_value=False)
        dn = top & ~top.shift(1, fill_value=False)
    else:
        up = ~bottom & bottom.shift(1, fill_value=False)
        dn = ~top & top.shift(1, fill_value=False)
    return np.where(up & ~dn, 1, np.where(dn & ~up, -1, 0))
