"""Parabolic SAR flip.

Source: quantleak.zip/strategies, entry 26 "Parabolic SAR" (citing Wikipedia, "Parabolic SAR"), sent by Jeff on
2026-12-04. The page states SAR(t+1) = SAR(t) + alpha * (EP - SAR(t)), alpha starting near 0.02 and stepping up toward a
cap, often 0.20; EP is the best price since the trade started; a long flips when price trades through the SAR.
Kept: start 0.02, step 0.02, cap 0.20 (Wilder's values); the SAR may not move inside the two previous bars' range.
Changed: 1-hour bars; the flip is the event: +1 when a short flips to long, -1 when a long flips to short.
The first trend is set by the second bar's close against the first; no event before the first flip.
Caution: a trailing-stop flip on price alone, a class the lab's notes call dead. Added because Jeff asked.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="ql_psar",
    source="quantleak.zip/strategies entry 26 (Parabolic SAR), citing Wikipedia 'Parabolic SAR'; Wilder's 0.02 step, 0.20 cap",
    summary="+1 on the bar whose high trades through a falling Parabolic SAR (flip to long); -1 on the bar whose low trades through a rising SAR (flip to short).",
    variants=[{"start": 0.02, "step": 0.02, "cap": 0.2}],
    timed=False,
)


def event(df, p):
    h = df["high"].to_numpy(dtype=float); l = df["low"].to_numpy(dtype=float); c = df["close"].to_numpy(dtype=float)
    a0, st, cap = float(p["start"]), float(p["step"]), float(p["cap"])
    n = len(c); out = np.zeros(n, dtype=int)
    if n < 3:
        return out
    trend = 1 if c[1] >= c[0] else -1
    sar = min(l[0], l[1]) if trend == 1 else max(h[0], h[1])
    ep = max(h[0], h[1]) if trend == 1 else min(l[0], l[1])
    af = a0
    for i in range(2, n):
        nxt = sar + af * (ep - sar)
        if trend == 1:
            nxt = min(nxt, l[i - 1], l[i - 2])
            if l[i] < nxt:
                trend = -1; nxt = ep; ep = l[i]; af = a0; out[i] = -1
            elif h[i] > ep:
                ep = h[i]; af = min(af + st, cap)
        else:
            nxt = max(nxt, h[i - 1], h[i - 2])
            if h[i] > nxt:
                trend = 1; nxt = ep; ep = h[i]; af = a0; out[i] = 1
            elif l[i] < ep:
                ep = l[i]; af = min(af + st, cap)
        sar = nxt
    return out
