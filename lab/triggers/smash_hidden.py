"""Hidden smash day: a bar that closes up on the bar before but near its own low, then a close above its high.

Source: L. Williams' smash day patterns as restated rule by rule on Oxford Strat's page "Smash Day Pattern (Type A)"
(https://oxfordstrat.com/trading-strategies/smash-day-pattern-a1/, read on 2026-12-07 through the page-reading helper,
which gave the conditions in its own words; Williams' book was not opened and the page cites none).
The page's long setup on daily futures bars: yesterday closed above the close before it, yet in the bottom quarter of
its own range; buy on a move above yesterday's high. Short: yesterday closed below the close before it, yet in the top
quarter of its range; sell on a move below yesterday's low. The page calls this type A; its types B and C are the
"naked" smash day (a close below the previous bar's low), which `smash_day` already covers.
Kept: the up-close-near-the-low bar (and its mirror), the 25% figure and the break of that bar's high or low.
Changed: 1-hour bars instead of days; the break must be a close beyond the setup bar's high or low, not a touch of a
resting order (as in `smash_day`); the page's trend filter (yesterday's close against the close n bars back, n swept
from 2 to 80 with no default given) is left out; its exits (a time exit and a stop behind the entry bar) are replaced
by the screen's standard exits.
The page's own verdict on 42 futures, 1980 to 2011: rating C.
Counted on the lab's bars before any result was seen: about 1,000 firings on fifteen markets in the screen years, so
ideas with a session or regime filter will often fall short of the screen's 150 trades.
Not `smash_day` (the setup bar there closes beyond the previous bar's range), not `a158_shadow` (a long shadow alone,
against 500 bars, with no second bar), not `eighty_twenty` (open at one end, close at the other, then a failed break
on the same side) and not `cooper_180` (two bars closing at opposite ends above two averages).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="smash_hidden",
    source='L. Williams, hidden smash day, via Oxford Strat, "Smash Day Pattern (Type A)", https://oxfordstrat.com/trading-strategies/smash-day-pattern-a1/',
    summary="+1 when the previous bar closed above the close before it but in the bottom quarter of its own range and this bar closes above its high; -1 when the previous bar closed lower but in its top quarter and this bar closes below its low.",
    variants=[{"edge": 0.25}],
    timed=False,
)


def event(df, p):
    e = float(p["edge"]); h, l, c = df["high"], df["low"], df["close"]
    h1, l1, c1, c2 = h.shift(1), l.shift(1), c.shift(1), c.shift(2)
    r1 = h1 - l1
    setup_up = (c1 > c2) & (c1 <= l1 + e * r1) & (r1 > 0)
    setup_dn = (c1 < c2) & (c1 >= h1 - e * r1) & (r1 > 0)
    return np.where(setup_up & (c > h1), 1, np.where(setup_dn & (c < l1), -1, 0))
