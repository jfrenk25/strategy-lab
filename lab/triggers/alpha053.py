"""Nine-bar change in where the bar closes, measured from the low (101 Formulaic Alphas: Alpha#53).

Source formula, read from Appendix A.1 of the paper (v1) on 2026-12-05:
    -1 * delta(((close - low) - (high - close)) / (close - low), 9)
delta(x, d) is today's x minus x of d days ago. The inner term is near +1 when a bar closes on its high and very
negative when it closes just above its low, so the score is high when this bar closes much nearer its low than the
bar nine bars back did.
Kept: the formula, its sign and the nine bars. Changed: bars become 1-hour bars; a bar that closes exactly on its
low has no value (the formula divides by zero there); the event fires when the score first reaches the q-quantile
(+1) or the (1-q)-quantile (-1) of its own previous 500 bars, so no price scale is assumed.
Known weakness: the division makes the score jump whenever either bar closes close to its low, so most events are
bars of that kind. That is the formula's own behaviour and is left as it is.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="alpha053",
    source='Z. Kakushadze, "101 Formulaic Alphas" (2016), arXiv:1601.00991, Appendix A.1, Alpha#53',
    summary="+1 when the bar closes unusually much nearer its low than the bar nine bars back did (by the Alpha#53 score), -1 for the opposite extreme.",
    variants=[{"q": 0.95}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    den = (c - l).where(c > l)
    x = ((c - l) - (h - c)) / den
    a = -(x - x.shift(9))
    hi = a.rolling(500, min_periods=250).quantile(p["q"]).shift(1)
    lo = a.rolling(500, min_periods=250).quantile(1 - p["q"]).shift(1)
    up = (a >= hi).fillna(False); dn = (a <= lo).fillna(False)
    return np.where(up & ~up.shift(1, fill_value=False), 1, np.where(dn & ~dn.shift(1, fill_value=False), -1, 0))
