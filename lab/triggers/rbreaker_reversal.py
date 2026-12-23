"""R-Breaker's reversal entry: the session pushes past yesterday's "observe" level, then falls back through the "enter" level.

Source: "R-Breaker Strategy" on alltick.io's blog (https://alltick.io/blog/r-breaker-strategy), read on 2026-12-23
through the page-reading helper, which gave the formulas and the logic. The page names no author for R-Breaker and
calls its numbers a "common parameterized version"; it reports no backtest and no result of any kind.
The page's levels, from the previous session's high H, low L and close C, with a = 0.35, k = 1.07, c = 0.07:
  sell setup (observe)  = H + a * (C - L)          buy setup (observe)  = L - a * (H - C)
  sell enter (reversal) = (k / 2) * (H + L) - c * L   buy enter (reversal) = (k / 2) * (H + L) - c * H
Reversal sell: the price first reaches the sell setup level, then crosses below sell enter. Reversal buy: the mirror.
The levels stay fixed for the whole session.
Kept: the four formulas, the three numbers, and the order (reach the observe level first, then cross the enter level).
Changed or added by the lab, because the page leaves them open:
  - a session runs 22:00 to 22:00 UTC, as in `open_distance`; the page says only "previous session";
  - "reaches" is read as the session's high so far (low so far, for the buy side) touching the level, and "crosses"
    as a bar's close moving from at-or-above the enter level to below it (from at-or-below to above it);
  - one event per side per session;
  - a previous session with fewer than 12 bars (a Sunday stub, a holiday) is not used: that session has no levels.
    The 12 is the lab's number;
  - the page's "while long" and "while short" are dropped: the screen has its own position handling. The page's
    breakout entries (a move beyond the setup level by a quarter of the gap between the two setups) are left out:
    they are a break of yesterday's range with a margin, the built-in prev_day_break with other numbers.
All four levels are yesterday's midpoint, high or low plus a share of yesterday's range, so nothing depends on a
price scale; no volume is used. Stops, sizing and end-of-day exits are not given by the page and are the screen's.
Counted on the lab's bars before any result was seen: see STATE.md, batch 2026-12-23.
Not the built-in sweep (one bar that pokes through an n-bar extreme and closes back inside it: here the push must
clear yesterday's high by 0.35 of the distance from yesterday's low to its close, and the event is a later close
back near yesterday's midpoint, usually several bars on). Not `pivot_trap_reversal` (a swing pivot and a shaped
reversal bar) and not the pivot-level cross that failed in the main track (a cross of one level, no push first).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="rbreaker_reversal",
    source='"R-Breaker Strategy", alltick.io blog, https://alltick.io/blog/r-breaker-strategy (no author credited; common parameter set 0.35, 1.07, 0.07)',
    summary="-1 when, after the session's high has reached yesterday's high plus a x (close - low), a bar closes back below (k/2)(H+L) - cL; +1 for the mirror image below yesterday's low.",
    variants=[{"a": 0.35, "k": 1.07, "c": 0.07}],
    timed=False,
)

MIN_BARS = 12     # a previous session shorter than this gives no levels


def event(df, p):
    idx = df.index
    sess = pd.Series((idx - pd.Timedelta(hours=22)).normalize(), index=idx)      # a session runs 22:00 to 22:00 UTC
    g = df.groupby(sess.to_numpy())
    day = pd.DataFrame({"H": g["high"].max(), "L": g["low"].min(), "C": g["close"].last(), "n": g["close"].size()})
    prev = day.shift(1)                                                          # the session before, complete
    prev = prev.where(prev["n"] >= MIN_BARS)
    H = prev["H"].reindex(sess.to_numpy()).to_numpy()
    L = prev["L"].reindex(sess.to_numpy()).to_numpy()
    C = prev["C"].reindex(sess.to_numpy()).to_numpy()
    s_setup = H + p["a"] * (C - L)
    b_setup = L - p["a"] * (H - C)
    s_enter = (p["k"] / 2) * (H + L) - p["c"] * L
    b_enter = (p["k"] / 2) * (H + L) - p["c"] * H

    hi_so_far = df["high"].groupby(sess.to_numpy()).cummax().to_numpy()          # this session, up to this bar
    lo_so_far = df["low"].groupby(sess.to_numpy()).cummin().to_numpy()
    c = df["close"].to_numpy()
    s = sess.to_numpy()

    out = np.zeros(len(df), dtype=int)
    done_dn = done_up = False
    for i in range(1, len(c)):
        if s[i] != s[i - 1]:
            done_dn = done_up = False
        if np.isnan(H[i]):
            continue
        same = s[i] == s[i - 1]
        if (not done_dn) and hi_so_far[i] >= s_setup[i] and c[i] < s_enter[i] and ((not same) or c[i - 1] >= s_enter[i]):
            out[i] = -1; done_dn = True
        elif (not done_up) and lo_so_far[i] <= b_setup[i] and c[i] > b_enter[i] and ((not same) or c[i - 1] <= b_enter[i]):
            out[i] = 1; done_up = True
    return out
