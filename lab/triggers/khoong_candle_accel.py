"""Candle acceleration: the last finished bar's volume-weighted body is at least K times the one before it.

Source: Wei Hao Khoong, "Novel Physics-Inspired Trading Signals from OHLCV Data: Acceleration, Relative Rebound,
Critical Slowing, Consensus, and Volume Propulsion", arXiv 2612.08094 (dated 20 November 2026). Sections 1 to 5 were
read word for word through the page reader on 2026-12-15; the results tables were seen only as a summary.
The paper's rule ("Candle Acceleration"): Q = volume x (close - open); a_t = Q[t-1] / |Q[t-2]|, so the ratio is built
from the two bars BEFORE the current one; buy when a_t >= K, a_t > 0 and the current bar closed above the last close.
Baseline K = 1; the paper's tuning grid runs from 0 to 4.
Kept: the ratio, the two lagged bars, the up-close condition, K = 1 (baseline) and K = 2 (inside the paper's grid).
Changed: the paper is long only and tests eight US stocks. The -1 side here is the mirror (a_t <= -K and a down-close)
and is the lab's addition. The paper's own exit (leave when the condition fails) and its stop are not used: the screen
applies its standard exits. A bar with Q[t-2] = 0 gives no event, as in the paper.
What the paper itself reports: its rules gave smaller drawdowns than RSI rules but lower median returns at 15 minutes
to 1 hour, with settings tuned on the scored path and costs set to zero. The author claims no outperformance.
Not the built-in big_bar or vol_spike: nothing here is measured against an average; it is one bar against the bar
before it, with volume and body multiplied.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="khoong_candle_accel",
    source='W. H. Khoong, "Novel Physics-Inspired Trading Signals from OHLCV Data", arXiv 2612.08094 (2026), rule "Candle Acceleration", https://arxiv.org/pdf/2612.08094',
    summary="+1 on an up-close when the bar before had a positive volume-times-body at least K times the size of the one before that; -1 on a down-close after the negative mirror.",
    variants=[{"K": 1.0}, {"K": 2.0}],
    timed=False,
)


def event(df, p):
    K = float(p["K"])
    q = df["volume"] * (df["close"] - df["open"])
    q1 = q.shift(1); q2 = q.shift(2).abs()
    a = (q1 / q2.where(q2 > 0)).replace([np.inf, -np.inf], np.nan)
    d = df["close"].diff()
    up = (a >= K) & (a > 0) & (d > 0)
    dn = (a <= -K) & (a < 0) & (d < 0)
    return np.where(up, 1, np.where(dn, -1, 0))
