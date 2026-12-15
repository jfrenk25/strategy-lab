"""Spin consensus: the signs of the moves over five look-backs agree.

Source: Wei Hao Khoong, "Novel Physics-Inspired Trading Signals from OHLCV Data: Acceleration, Relative Rebound,
Critical Slowing, Consensus, and Volume Propulsion", arXiv 2612.08094 (dated 20 November 2026). Sections 1 to 5 were
read word for word through the page reader on 2026-12-15; the results tables were seen only as a summary.
The paper's rule ("Spin Consensus"), with x = log close:
  s_h = sign(x - x h bars ago) for h = 4, 8, 16, 32 and 64
  M   = the average of the five signs (from -1 to +1);  chi = 1 - M squared
  buy when M >= M_in, chi <= chi_max and the bar closed above the last close.
Baseline M_in = 0.6, chi_max = 0.7 (so at least four of the five look-backs point up).
Kept: the five look-backs, M, chi, the baseline settings, the up-close condition.
Changed: the paper is long only on eight US stocks; the -1 side (M <= -M_in with a down-close) is the lab's addition.
The event is the first bar on which the whole condition holds (the paper enters when it holds and it is flat). The
paper's exits (M <= 0.2, a down-close, 128 bars) are not used: the screen applies its standard exits.
The paper writes the set of look-backs with two different letters in one equation; both are read as the five above.
What the paper itself reports: smaller drawdowns than RSI rules but lower median returns at 15 minutes to 1 hour,
settings tuned on the scored path, costs set to zero. The author claims no outperformance.
Not the built-in zmove (one look-back, an extreme size) or `a158_cntd` (a count of up-closes): this uses only the
signs of five nested moves and no size at all.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="khoong_spin_consensus",
    source='W. H. Khoong, "Novel Physics-Inspired Trading Signals from OHLCV Data", arXiv 2612.08094 (2026), rule "Spin Consensus", https://arxiv.org/pdf/2612.08094',
    summary="+1 on the first up-close bar where the average sign of the 4, 8, 16, 32 and 64-bar moves is at least M_in; -1 on the first down-close bar where it is at most -M_in.",
    variants=[{"M_in": 0.6, "chi_max": 0.7}],
    timed=False,
)

HORIZONS = (4, 8, 16, 32, 64)


def event(df, p):
    M_in = float(p["M_in"]); chi_max = float(p["chi_max"])
    x = np.log(df["close"])
    M = sum(np.sign(x - x.shift(h)) for h in HORIZONS) / len(HORIZONS)   # NaN until all five exist
    chi = 1 - M * M
    d = x.diff()
    up = (M >= M_in - 1e-9) & (chi <= chi_max + 1e-9) & (d > 0)
    dn = (M <= -M_in + 1e-9) & (chi <= chi_max + 1e-9) & (d < 0)
    up = up & ~up.shift(1, fill_value=False)
    dn = dn & ~dn.shift(1, fill_value=False)
    return np.where(up, 1, np.where(dn, -1, 0))
