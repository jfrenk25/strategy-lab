"""The Market Profile "80% rule": open outside yesterday's value area, come back in and stay, then cross it.

Source: the "80% Rule" entries of two public glossaries, read in full on 2026-12-04 through the page-reading helper:
mypivots.com/dictionary/definition/25/80-rule and luxalgo.com/library/concept/80-percent-rule. Neither names an
author; the second says the rule comes from the trading floor and Market Profile teaching material.
The rule as the pages give it: the day opens outside the previous day's value area (the price band that held roughly
70% of the session's business, around the busiest price); price then moves back into the band and is inside it for
two consecutive 30-minute periods; the trade is toward the far side of the band. The first page adds that a test on
S&P futures suggests it works about 60% of the time, with no period given; the second calls the 80% a rule of thumb.
Kept: open outside, return inside, direction toward the far side, the 70% band around the busiest price.
Changed: the lab has 1-hour bars, so the two half-hours become one 1-hour bar that opens and closes inside the band
(the first page says the second period only has to open inside). A "day" is a UTC date. The value area is built from
that day's hourly bars: the day's range is cut into `bins` equal steps, each bar adds one count to every step it
covers (time at price; volume is not used because the lab's volume is a CFD's), and the band grows from the busiest
step, always toward the neighbour with more counts, until it holds 70% of them. It fires at most once a day.
Not `prev_day_break` (a close beyond yesterday's high or low) and not `open_distance` (levels measured from today's
open).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="value_area_80",
    source='Market Profile "80% rule", as defined at https://www.mypivots.com/dictionary/definition/25/80-rule and https://www.luxalgo.com/library/concept/80-percent-rule/ (no author named)',
    summary="+1 at the first bar that opens and closes inside yesterday's value area on a day that opened below it; -1 on a day that opened above it.",
    variants=[{"share": 0.7, "bins": 24}],
    timed=False,
)


def _value_area(hi, lo, bins, share):
    """Band holding `share` of the time-at-price counts of one day's bars. Returns (low edge, high edge) or None."""
    day_lo, day_hi = lo.min(), hi.max()
    if not np.isfinite(day_lo) or not np.isfinite(day_hi) or day_hi <= day_lo or len(hi) < 4:
        return None
    step = (day_hi - day_lo) / bins
    first = np.clip(np.floor((lo - day_lo) / step).astype(int), 0, bins - 1)
    last = np.clip(np.ceil((hi - day_lo) / step).astype(int) - 1, 0, bins - 1)
    counts = np.zeros(bins)
    for a, b in zip(first, last):
        counts[a:max(a, b) + 1] += 1
    top = np.flatnonzero(counts == counts.max())
    poc = top[np.argmin(np.abs(top - (bins - 1) / 2))]          # busiest step; ties go to the one nearest the middle
    a = b = poc
    held, need = counts[poc], share * counts.sum()
    while held < need and (a > 0 or b < bins - 1):
        below = counts[a - 1] if a > 0 else -1
        above = counts[b + 1] if b < bins - 1 else -1
        if above >= below:
            b += 1; held += counts[b]
        else:
            a -= 1; held += counts[a]
    return day_lo + a * step, day_lo + (b + 1) * step


def event(df, p):
    o = df["open"].to_numpy(); h = df["high"].to_numpy(); l = df["low"].to_numpy(); c = df["close"].to_numpy()
    bins, share = int(p["bins"]), p["share"]
    date = np.asarray(df.index.normalize())
    starts = np.r_[0, np.flatnonzero(date[1:] != date[:-1]) + 1, len(df)]
    out = np.zeros(len(df), dtype=np.int64)
    prev = None                                                  # yesterday's value area
    for k in range(len(starts) - 1):
        s, e = starts[k], starts[k + 1]
        if prev is not None:
            val, vah = prev
            side = 1 if o[s] < val else (-1 if o[s] > vah else 0)
            if side:
                for i in range(s + 1, e):                        # a later bar of the same day, wholly decided at its close
                    if val <= o[i] <= vah and val <= c[i] <= vah:
                        out[i] = side
                        break
        prev = _value_area(h[s:e], l[s:e], bins, share)
    return out
