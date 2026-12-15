"""Critical slowing: returns follow each other more than a while ago, volatility is not shrinking, and price has moved.

Source: Wei Hao Khoong, "Novel Physics-Inspired Trading Signals from OHLCV Data: Acceleration, Relative Rebound,
Critical Slowing, Consensus, and Volume Propulsion", arXiv 2612.08094 (dated 20 November 2026). Sections 1 to 5 were
read word for word through the page reader on 2026-12-15; the results tables were seen only as a summary.
The paper's rule ("Critical Slowing"), with x = log close and r = one-bar change of x:
  A  = Cov(r, previous r) / Var(previous r) over N bars (the slope of each return on the one before it)
  dA = A now minus A q bars ago, q = max(2, N // 4)
  R  = variance of r over the last N bars / variance of r over the 3N bars ending one bar earlier
  m  = (x - x N bars ago) / (standard deviation of the N returns before this bar x sqrt(N))
  buy when A >= a_min, dA > 0, R >= 1, m >= m_min and the bar closed above the last close.
Baseline N = 40, a_min = 0, m_min = 0.25.
Kept: all four quantities, the baseline settings, the up-close condition.
Changed: the paper is long only on eight US stocks; the -1 side (same A, dA and R, with m <= -m_min and a down-close)
is the lab's addition. The event is the first bar on which the whole condition holds (the paper enters when it holds
and it is flat). The paper's exits (m <= 0, A falling 0.05 under a_min, R < 0.8, a down-close, 3N bars) are not used:
the screen applies its standard exits.
Unclear in the paper: which bars the N-bar window of A covers. Here it is the N returns ending at the current bar,
each paired with the return before it.
What the paper itself reports: smaller drawdowns than RSI rules but lower median returns at 15 minutes to 1 hour,
settings tuned on the scored path, costs set to zero. The author claims no outperformance.
Not `serial_corr`: that fires on an extreme of the correlation alone and points with the last bar; this one needs a
rising slope together with a variance ratio and a move over N bars, and points with that move.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="khoong_critical_slowing",
    source='W. H. Khoong, "Novel Physics-Inspired Trading Signals from OHLCV Data", arXiv 2612.08094 (2026), rule "Critical Slowing", https://arxiv.org/pdf/2612.08094',
    summary="+1 on the first up-close bar where the lag-1 slope of returns over N bars is at least a_min and higher than N/4 bars ago, N-bar variance is at least its 3N-bar level, and the N-bar move is at least m_min volatility units up; -1 for the mirror with a move down.",
    variants=[{"N": 40, "a_min": 0.0, "m_min": 0.25}],
    timed=False,
)


def event(df, p):
    N = int(p["N"]); a_min = float(p["a_min"]); m_min = float(p["m_min"])
    q = max(2, N // 4)
    x = np.log(df["close"]); r = x.diff(); r1 = r.shift(1)
    var1 = r1.rolling(N).var()
    A = (r.rolling(N).cov(r1) / var1.where(var1 > 0)).replace([np.inf, -np.inf], np.nan)
    dA = A - A.shift(q)
    vlong = r.shift(1).rolling(3 * N).var()
    R = r.rolling(N).var() / vlong.where(vlong > 0)
    sd = r.shift(1).rolling(N).std()
    m = (x - x.shift(N)) / (sd.where(sd > 0) * np.sqrt(N))
    base = (A >= a_min) & (dA > 0) & (R >= 1)
    up = base & (m >= m_min) & (r > 0)
    dn = base & (m <= -m_min) & (r < 0)
    up = up & ~up.shift(1, fill_value=False)
    dn = dn & ~dn.shift(1, fill_value=False)
    return np.where(up, 1, np.where(dn, -1, 0))
