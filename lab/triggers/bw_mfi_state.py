"""Bill Williams' Market Facilitation Index: green, fake and squat bars.

Source: B. Williams, "Trading Chaos" (1990s), as described on Wikipedia's "Market facilitation index" page and
LuxAlgo's library page for the index (both read 2026-12-06 through the page-reading helper; the book was not opened).
The index is a bar's range divided by its volume. Each bar is compared with the bar before it:
  green: index up, volume up (a move that new participants joined);
  fake:  index up, volume down (a move with nothing behind it, said to retrace);
  squat: index down, volume up (heavy trade and little progress; the pages say the break of that bar tends to
         start or end a move, and give no direction).
The fourth state, fade (both down), is described as a dying market with no trade and is left out.
Kept: the index, the bar-to-bar comparison and the three states.
Added by the lab, because a trigger needs a direction and the pages give none:
  state 1 (green) and state 2 (fake) point with the bar's own close against its open (the screen's fade side then
  tests the "fake bars retrace" reading);
  state 3 (squat) fires at the first close beyond the squat bar's high (+1) or low (-1) within 3 bars.
Not the built-in vol_spike (volume far above its average): these states only ask whether volume and range per
unit of volume rose or fell from one bar to the next, so they fire on ordinary bars too. Green and fake each fire
on roughly a fifth of all bars, and the lab's six-bar cooldown thins that out.
Volume here is the CFD's own, which is nearly flat through the day; bars with no volume give no signal.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="bw_mfi_state",
    source='B. Williams, "Trading Chaos", Market Facilitation Index, via https://en.wikipedia.org/wiki/Market_facilitation_index and https://www.luxalgo.com/library/concept/bill-williams-market-facilitation-index.md',
    summary="state 1: range per unit of volume and volume both rose from the last bar, point with the bar; state 2: range per volume rose and volume fell, point with the bar; state 3: range per volume fell and volume rose, then +1 at the first close above that bar's high within 3 bars, -1 below its low.",
    variants=[{"state": 1}, {"state": 2}, {"state": 3}],
    timed=False,
)


def event(df, p):
    o = df["open"].to_numpy(float); h = df["high"].to_numpy(float); l = df["low"].to_numpy(float)
    c = df["close"].to_numpy(float); v = df["volume"].to_numpy(float)
    n = len(df); out = np.zeros(n, dtype=int)
    with np.errstate(divide="ignore", invalid="ignore"):
        idx = np.where(v > 0, (h - l) / v, np.nan)
    up_i = np.zeros(n, dtype=bool); dn_i = np.zeros(n, dtype=bool); up_v = np.zeros(n, dtype=bool); dn_v = np.zeros(n, dtype=bool)
    ok = ~np.isnan(idx[1:]) & ~np.isnan(idx[:-1])
    up_i[1:] = ok & (idx[1:] > idx[:-1]); dn_i[1:] = ok & (idx[1:] < idx[:-1])
    up_v[1:] = ok & (v[1:] > v[:-1]);     dn_v[1:] = ok & (v[1:] < v[:-1])
    state = int(p["state"])
    body = np.sign(c - o).astype(int)
    if state == 1:
        return np.where(up_i & up_v, body, 0)
    if state == 2:
        return np.where(up_i & dn_v, body, 0)
    squat = dn_i & up_v
    top = bot = np.nan; left = 0
    for i in range(1, n):
        if left > 0:
            if c[i] > top:
                out[i] = 1; left = 0
            elif c[i] < bot:
                out[i] = -1; left = 0
            else:
                left -= 1
        if squat[i]:
            top, bot, left = h[i], l[i], 3
    return out
