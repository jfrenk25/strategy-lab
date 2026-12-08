"""Unusually wide or unusually narrow implied spread (Corwin and Schultz's high-low estimator).

Source: S. Corwin and P. Schultz, "A Simple Way to Estimate Bid-Ask Spreads from Daily High and Low Prices",
Journal of Finance 67(2), 2012 (conference version at projects.nber.org/confer/2009/mms09/Corwin_Schultz.pdf, read on
2026-12-08 through the page-reading helper; the formulas came back garbled in part and were completed from the
standard published form, which the helper confirmed matches the paper's text).
The estimator, for two bars in a row: beta = the sum of the two bars' squared ln(high / low); gamma = the squared
ln(high / low) of the two bars taken together; alpha = (sqrt(2 beta) - sqrt(beta)) / (3 - 2 sqrt 2)
- sqrt(gamma / (3 - 2 sqrt 2)); spread S = 2 (e^alpha - 1) / (1 + e^alpha). If the second bar sits wholly above or
below the first bar's close, its high and low are moved by the gap first. Negative estimates are set to zero.
The idea behind it: a bar's range holds volatility plus the spread; volatility grows with time and the spread does
not, so comparing one-bar and two-bar ranges separates them.
Kept: the estimator, the gap adjustment, zero for negative estimates, and averaging over a window (the paper
averages over a month of days; here over n bars).
Changed: one market on 1-hour bars. The paper measures a cost and states no trade. The event is the lab's addition,
built like `amihud_illiq`: +1 when the average first moves above the 95% quantile of its own previous 500 bars,
-1 when it first moves below the 5% quantile. The screen tries both directions.
Not `amihud_illiq` (return per unit of volume; this uses no volume and no close-to-close return) and not the built-in
squeeze_break (a narrow range alone; here overlapping bars with wide single ranges give a high reading).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="cs_spread_extreme",
    source='S. Corwin and P. Schultz, "A Simple Way to Estimate Bid-Ask Spreads from Daily High and Low Prices", Journal of Finance 67(2), 2012',
    summary="+1 when the high-low spread estimate, averaged over n bars, first rises above the 95% quantile of its previous 500 bars; -1 when it first falls below the 5% quantile.",
    variants=[{"n": 24}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    h1, l1, c1 = h.shift(1), l.shift(1), c.shift(1)
    gap = np.where(l > c1, l - c1, np.where(h < c1, h - c1, 0.0))        # this bar wholly above or below the last close
    ha, la = h - gap, l - gap
    ok = (la > 0) & (l1 > 0) & (ha >= la)
    beta = np.log(ha / la) ** 2 + np.log(h1 / l1) ** 2
    hh = np.maximum(ha, h1); ll = np.minimum(la, l1)
    gamma = np.log(hh / ll) ** 2
    k = 3 - 2 * np.sqrt(2)
    alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
    s = (2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))).clip(lower=0).where(ok)
    x = s.rolling(int(p["n"])).mean()
    hi = x.rolling(500).quantile(0.95).shift(1); lo = x.rolling(500).quantile(0.05).shift(1)
    up = x > hi; dn = x < lo
    return np.where(up & ~up.shift(1, fill_value=False), 1, np.where(dn & ~dn.shift(1, fill_value=False), -1, 0))
