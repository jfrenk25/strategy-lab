"""Rob Hoffman's inventory retracement bar (IRB) and the break of its extreme.

Source: WH SelfInvest, "Rob Hoffman IRB (Inventory Retracement Bar)",
https://www.whselfinvest.de/en-de/trading-platform/trader-tools/technical-analysis/13-rob-hoffman-irb-inventory-retracement-bar
Read on 2027-01-01 through the page-reading helper, in its own words. The page reports no statistics.

Kept from the page
- An IRB in an uptrend is a bar that opens and closes at least 45 percent below its high.
- The bar itself means "wait". The buy signal comes only when price later rises above the IRB's high.
- A newer IRB that appears before the signal replaces the older one. Mirror image for downtrends.

Added by the lab, because the page leaves them out
- "45 percent below its high" is read as 45 percent of the bar's own high-to-low range (the page names no
  denominator).
- The page does not define the trend. No trend rule is added here: the screen's own regime filters (with the
  trend, against it, none) are tried on every trigger.
- The signal is a bar whose high is above the IRB's high (low below its low for the short side); the screen
  enters at the next bar's open. The page gives no stop, target or time limit, and none is added.

This is not `a158_shadow`, which fires on the long-shadow bar itself and points against the shadow. Here the
shadow bar only sets a level, and the event is the later break of the shadow's own tip.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="hoffman_irb",
    source='WH SelfInvest, "Rob Hoffman IRB (Inventory Retracement Bar)", https://www.whselfinvest.de/en-de/trading-platform/trader-tools/technical-analysis/13-rob-hoffman-irb-inventory-retracement-bar',
    summary="+1 on the first bar that trades above the high of the latest bar whose open and close both sit at least `pct` of its range below its high; -1 on the first bar that trades below the low of the latest bar whose open and close both sit at least `pct` of its range above its low.",
    variants=[{"pct": 0.45}],
    timed=False,
)


def event(df, p):
    q = float(p["pct"])
    o = df["open"].to_numpy(float); h = df["high"].to_numpy(float); l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    size = len(df); out = np.zeros(size, dtype=int)
    rng = h - l
    top = (rng > 0) & ((h - np.maximum(o, c)) >= q * rng)      # retracement from the high: waits for a break upward
    bot = (rng > 0) & ((np.minimum(o, c) - l) >= q * rng)      # retracement from the low: waits for a break downward
    up_lvl = np.nan; dn_lvl = np.nan
    for i in range(1, size):
        up = (not np.isnan(up_lvl)) and h[i] > up_lvl
        dn = (not np.isnan(dn_lvl)) and l[i] < dn_lvl
        if up: up_lvl = np.nan
        if dn: dn_lvl = np.nan
        if up != dn:
            out[i] = 1 if up else -1
        if top[i]: up_lvl = h[i]
        if bot[i]: dn_lvl = l[i]
    return out
