"""Relative signed jump variation at an extreme.

Source: Bollerslev, "Realized Semi(co)variation: Signs That All Volatilities are Not Created Equal", Journal of
Financial Econometrics 20(2), 2022, Section 1 (read on 2026-12-17 at public.econ.duke.edu/~boller/Papers/Semi_JFEC_2022.pdf,
first third word for word). It splits realized variance into RV+ (the sum of squared positive intraday returns) and
RV- (the sum of squared negative ones), credits the split to Barndorff-Nielsen, Kinnebrock and Shephard (2010), and
calls SJ = RV+ - RV- the signed jump variation. The finding that a high SJ relative to total variance is followed by
lower stock returns is from Bollerslev, Li and Zhao, "Good Volatility, Bad Volatility, and the Cross Section of Stock
Returns", Journal of Financial and Quantitative Analysis 55(3), 2020; that paper was not opened, and the reader saw
its finding only in a summary of the later pages.
Kept: RV+, RV- and SJ as defined, scaled by RV+ + RV-.
Changed: the source sorts stocks against each other each week using 5-minute returns. Here it is one market, hourly
returns over the last n bars, and the event fires when the ratio first moves above the 95% quantile (+1) or below
the 5% quantile (-1) of its own previous 500 bars. Those two numbers are the lab's (the same as in `realized_skew`,
its nearest registered cousin, which uses the third moment instead of this split of the second). The source's
direction is the fade side. Nothing special is expected: `realized_skew` passed nothing that confirmed.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="signed_jump",
    source='Bollerslev, "Realized Semi(co)variation: Signs That All Volatilities are Not Created Equal", Journal of Financial Econometrics 20(2), 2022; finding from Bollerslev, Li and Zhao, JFQA 55(3), 2020',
    summary="+1 when up-move variance minus down-move variance, as a share of total variance over n bars, is unusually high; -1 when unusually low.",
    variants=[{"n": 24}, {"n": 120}],
    timed=False,
)


def event(df, p):
    n = int(p["n"])
    c = df["close"]
    r = np.log(c / c.shift(1))
    up = (r.clip(lower=0) ** 2).rolling(n).sum()
    dn = (r.clip(upper=0) ** 2).rolling(n).sum()
    tot = up + dn
    x = ((up - dn) / tot.where(tot > 0)).where(r.rolling(n).count() == n)
    prev = x.shift(1)
    hi = prev.rolling(500).quantile(0.95)
    lo = prev.rolling(500).quantile(0.05)
    above = (x > hi)
    below = (x < lo)
    first_up = above & ~(above.shift(1, fill_value=False))
    first_dn = below & ~(below.shift(1, fill_value=False))
    return np.where(first_up, 1, np.where(first_dn, -1, 0))
