"""Ichimoku cloud with the Tenkan/Kijun order.

Source: quantleak.zip/strategies, entry 01 "Ichimoku cloud" (citing Wikipedia, "Ichimoku Kinko Hyo"), sent by Jeff
on 2026-12-04 from a post by @Maidaboii on X. The page states: Tenkan = (highest high + lowest low) / 2 over 9,
Kijun = the same over 26, Span A = (Tenkan + Kijun) / 2 plotted 26 ahead, Span B = the same midpoint over 52 plotted
26 ahead; "a common trend rule is long when price is above the cloud and the fast line is above the slow one".
Kept: Hosoda's default lengths and the page's 26-bar shift (the cloud under this bar was computed 26 bars earlier).
Changed: 1-hour bars; only the first bar on which the condition becomes true is an event (+1), and the mirror
(close below the cloud, Tenkan below Kijun) is -1. The lab has its own exits.
Caution: an indicator rule on price alone, a class the lab's notes call dead. Added because Jeff asked for every
entry on the page to be run.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_ichimoku",
    source="quantleak.zip/strategies entry 01 (Ichimoku cloud), citing Wikipedia 'Ichimoku Kinko Hyo'; Hosoda's defaults 9, 26, 52",
    summary="+1 on the first bar where the close is above both cloud spans (plotted 26 bars ahead) and Tenkan (9) is above Kijun (26); -1 on the first bar where the close is below both spans and Tenkan is below Kijun.",
    variants=[{"t": 9, "k": 26, "s": 52}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]

    def mid(n):
        return (h.rolling(n).max() + l.rolling(n).min()) / 2.0

    tenkan, kijun = mid(int(p["t"])), mid(int(p["k"]))
    span_a = ((tenkan + kijun) / 2.0).shift(int(p["k"]))
    span_b = mid(int(p["s"])).shift(int(p["k"]))
    top = np.fmax(span_a, span_b); bot = np.fmin(span_a, span_b)
    ok = span_a.notna() & span_b.notna()
    up = (ok & (c > top) & (tenkan > kijun)).to_numpy()
    dn = (ok & (c < bot) & (tenkan < kijun)).to_numpy()
    up_prev = np.r_[False, up[:-1]]; dn_prev = np.r_[False, dn[:-1]]
    return np.where(up & ~up_prev, 1, np.where(dn & ~dn_prev, -1, 0))
