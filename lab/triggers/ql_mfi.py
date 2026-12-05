"""Money flow index at an extreme.

Source: quantleak.zip/strategies, entry 04 "Money flow index" (citing Wikipedia), sent by Jeff on 2026-12-04. The page
states typical price = (high + low + close) / 3, raw flow = typical price * volume, flow split into up and down bars
over n bars, MFI = 100 - 100 / (1 + up flow / down flow), n = 14. The page files it under mean reversion but gives no
band; the bands 80 and 20 are the ones its cited source (Wikipedia, "Money flow index") calls overbought and oversold.
Kept: n = 14; a bar's flow is up when its typical price is above the previous bar's and down when below.
Changed: 1-hour bars; the event is the first bar that reaches a band (+1 at 80 or more, -1 at 20 or less).
Note: the lab's 1-hour files are CFD bars whose volume is a tick count, not traded volume (see STATE.md on VWAP).
Caution: an RSI-type level cross, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_mfi",
    source="quantleak.zip/strategies entry 04 (Money flow index), citing Wikipedia 'Money flow index'; n = 14, bands 80 and 20 from the cited source",
    summary="+1 on the first bar where the 14-bar money flow index is at or above 80; -1 on the first bar where it is at or below 20.",
    variants=[{"n": 14, "hi": 80, "lo": 20}],
    timed=False,
)


def event(df, p):
    n = int(p["n"])
    tp = (df["high"] + df["low"] + df["close"]) / 3.0
    flow = tp * df["volume"]
    d = tp.diff()
    up = flow.where(d > 0, 0.0).rolling(n).sum()
    dn = flow.where(d < 0, 0.0).rolling(n).sum()
    valid = d.notna().rolling(n).sum() == n
    mfi = pd.Series(np.where(dn > 0, 100.0 - 100.0 / (1.0 + up / dn.where(dn > 0)), np.where(up > 0, 100.0, 50.0)), index=df.index)
    mfi = mfi.where(valid)
    hi = (mfi >= float(p["hi"])).to_numpy(); lo = (mfi <= float(p["lo"])).to_numpy()
    hi_prev = np.r_[False, hi[:-1]]; lo_prev = np.r_[False, lo[:-1]]
    return np.where(hi & ~hi_prev, 1, np.where(lo & ~lo_prev, -1, 0))
