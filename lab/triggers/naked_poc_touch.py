"""Naked point of control: the first time price trades back to an earlier day's busiest price.

Source: LuxAlgo's library page "Naked POC" (luxalgo.com/library/concept/naked-poc/, no author or date shown), read in
full on 2026-12-16 through the page-reading helper. Statistics on the same event were read the same day at
pitmate.io/odds/point-of-control (one-minute QQQ and SPY, about 475 sessions, December 2024 to November 2026).
The definition as the page gives it: for each finished session, the point of control (POC) is the price at which
most business was done; the page gives a volume version and a time-at-price (TPO) version. The level is carried
forward. A later bar touches it when the level lies between that bar's low and high. Until its first touch the
level is "naked"; after it, it is done. The page says the first touch "often draws a reaction", gives no numbers
for anything, and says itself that the claims rest on anecdote. The statistics page found that yesterday's POC was
traded back to about as often as a mirror level the same distance on the other side of the open, so little is
to be expected here.
Kept: one POC per finished day, naked until the first bar whose range covers it, the event at that first touch.
Changed, and why:
- The TPO version is used: a day's range is cut into `bins` equal steps, each hourly bar adds one count to every
  step it covers, and the POC is the middle of the busiest step (ties go to the step nearest the middle of the
  range). The lab's volume is a CFD's, so volume at price cannot be built. This is the same counting as in
  `value_area_80`.
- A "day" is a UTC date; a day with fewer than 4 bars gives no level.
- The page gives no direction. The lab's reading of "reaction": +1 when price comes down to the level (the close
  before the touch is above it), -1 when price comes up to it. The screen tries both following and fading it.
- A level is dropped after `max_age` days without a touch. The page gives no lifetime; 1 means yesterday's POC
  only, 10 matches the "2 to 9 sessions old" group on the statistics page. Both numbers are the lab's choice.
- If two levels are first touched on one bar from opposite sides, the bar gives 0.
Not `value_area_80` (a day that opens outside yesterday's value area and comes back in), not `prev_day_break`
(yesterday's high or low) and not `round_number_cross` (fixed price steps).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="naked_poc_touch",
    source='LuxAlgo library, "Naked POC", https://www.luxalgo.com/library/concept/naked-poc/ (no author named); statistics at https://pitmate.io/odds/point-of-control',
    summary="+1 at the first bar whose range covers an earlier day's untouched point of control when the close before it was above the level; -1 when that close was below it.",
    variants=[{"max_age": 1, "bins": 24}, {"max_age": 10, "bins": 24}],
    timed=False,
)


def _poc(hi, lo, bins):
    """Middle of the busiest time-at-price step of one day's bars, or None."""
    if len(hi) < 4:
        return None
    day_lo, day_hi = lo.min(), hi.max()
    if not np.isfinite(day_lo) or not np.isfinite(day_hi) or day_hi <= day_lo:
        return None
    step = (day_hi - day_lo) / bins
    first = np.clip(np.floor((lo - day_lo) / step).astype(int), 0, bins - 1)
    last = np.clip(np.ceil((hi - day_lo) / step).astype(int) - 1, 0, bins - 1)
    counts = np.zeros(bins)
    for a, b in zip(first, last):
        counts[a:max(a, b) + 1] += 1
    top = np.flatnonzero(counts == counts.max())
    k = top[np.argmin(np.abs(top - (bins - 1) / 2))]
    return day_lo + (k + 0.5) * step


def event(df, p):
    h = df["high"].to_numpy(float); l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    bins, max_age = int(p["bins"]), int(p["max_age"])
    date = np.asarray(df.index.normalize())
    starts = np.r_[0, np.flatnonzero(date[1:] != date[:-1]) + 1, len(df)]
    out = np.zeros(len(df), dtype=np.int64)
    naked = []                                   # [level, number of the day it was made on]
    for k in range(len(starts) - 1):
        s, e = starts[k], starts[k + 1]
        naked = [x for x in naked if k - x[1] <= max_age]
        for i in range(s, e):
            if not naked or i == 0:
                continue
            total, left = 0, []
            for x in naked:
                if l[i] <= x[0] <= h[i]:
                    total += 1 if c[i - 1] > x[0] else (-1 if c[i - 1] < x[0] else 0)
                else:
                    left.append(x)
            naked = left
            out[i] = int(np.sign(total))
        lvl = _poc(h[s:e], l[s:e], bins)         # known only once the day is over; used from the next day on
        if lvl is not None:
            naked.append([lvl, k])
    return out
