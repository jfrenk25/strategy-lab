"""Close crosses to one side of a volume-weighted moving average while the Vortex lines cross the same way.

Source: a post by @joinfingrad on X, "Trading with VWMA & Vortex Indicator" (an infographic by Fingrad, joinfingrad.com),
sent by Jeff as a screenshot on 2026-11-29. The image states the bearish case: enter when price closes below the VWMA
and the +VI line crosses below the -VI line; leave when price closes above the VWMA and +VI crosses above -VI. The
bullish case is the mirror. The post gives no settings, no market, no timeframe and no results.
Kept: the two conditions and the direction.
Changed or filled in by the lab: the lengths (VWMA over 20 bars, Vortex over 14, the usual defaults; the post names
none). "Crosses" is read as: +VI is below -VI on this bar and was not on the bar before, with the close below the VWMA
on this bar (and the mirror). The post's exit is the opposite signal; the screen applies the lab's own exits, and an
opposite signal also closes a trade in the lab's engine.
The Vortex formula is the standard public one (Botes and Siepman, 2010), written from recall, not read today:
VM+ = |high - previous low|, VM- = |low - previous high|, each summed over n bars and divided by the sum of true range.
Volume here is the CFD feed's quote volume, not exchange volume, so the VWMA is close to a plain moving average.
This is an indicator crossover, a class the lab's notes say has shown nothing (`supertrend_flip`, `supercycle_surge`,
`trendilo_turn`). It is screened because Jeff sent it, with one setting.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="vwma_vortex",
    source='@joinfingrad on X, "Trading with VWMA & Vortex Indicator" (Fingrad infographic), screenshot from Jeff, 2026-11-29; Vortex indicator: Botes and Siepman, 2010',
    summary="+1 when +VI crosses above -VI on a bar that closes above its volume-weighted moving average; -1 when +VI crosses below -VI on a bar that closes below it.",
    variants=[{"vwma": 20, "vortex": 14}],
    timed=False,
)


def event(df, p):
    h, l, c, v = df["high"], df["low"], df["close"], df["volume"].astype(float)
    n, m = int(p["vortex"]), int(p["vwma"])
    vol_sum = v.rolling(m).sum()
    vwma = ((c * v).rolling(m).sum() / vol_sum).where(vol_sum > 0, c.rolling(m).mean())   # plain average if a market reports no volume

    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    trn = tr.rolling(n).sum()
    vi_plus = (h - l.shift(1)).abs().rolling(n).sum() / trn
    vi_minus = (l - h.shift(1)).abs().rolling(n).sum() / trn

    above = vi_plus > vi_minus
    below = vi_plus < vi_minus
    cross_up = above & ~above.shift(1, fill_value=False) & vi_plus.shift(1).notna()
    cross_dn = below & ~below.shift(1, fill_value=False) & vi_plus.shift(1).notna()
    return np.where(cross_up & (c > vwma), 1, np.where(cross_dn & (c < vwma), -1, 0))
