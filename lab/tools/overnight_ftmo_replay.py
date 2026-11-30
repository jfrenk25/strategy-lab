"""Replay the stopped overnight hold (study 16's rule) against FTMO's 1-Step and 2-Step rules, firm day by firm day.

A calculator, not a test of edge: study 16 REJECTED this rule as an edge (t-stat 1.09 on 2021 to 2026). This asks only how
often its actual nights would have carried an account to the target before a loss limit, from every possible start.

Rules modelled, from third-party pages that cite FTMO's own site, read on 2026-11-30 (CHECK THEM ON FTMO'S SITE):
  1step: +10%. Daily: equity may not fall 3% of the initial balance below the closed balance at midnight Prague time;
         open trades count. Max loss: 10% of the initial balance below the highest midnight closed balance.
         Best day at most 50% of the total net profit. No minimum days, no time limit.
  2step: +10%, then +5% on a fresh account. Daily 5% and max loss 10%, both from fixed lines. 4 trading days per phase.
  Friday evening entries are left out: opening a trade two hours or less before a market closes for two hours or more
  is on FTMO's list of forbidden practices ("gap trading"), and the index closes for the weekend an hour after 16:00.
The rule: buy the Nasdaq at 16:00 New York, stop one average night range (20 nights) under the entry, sell at 09:00.
Size: each night risks a fixed share of the INITIAL balance at the stop.
Extra nightly cost: the bars are a future's, whose price already carries interest. A CFD's swap is interest plus the
broker's markup, so only the markup is extra. It is not known (FTMO's symbol table could not be read): several values are shown.
Hindsight warning: the risk shown for each row is the one that passed most often on these same nights, and start days overlap.

Usage (from the repo root): python lab/tools/overnight_ftmo_replay.py
"""
import os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.join(HERE, "..")
sys.path.insert(0, LAB); sys.path.insert(0, os.path.join(LAB, "intraday"))
import costs
import overnight_stop as os16

RISKS = (0.005, 0.0075, 0.01, 0.0125, 0.015, 0.0175, 0.02, 0.0225, 0.025)
MARKUPS = (0.0, 0.00005, 0.0001, 0.0002)             # extra cost per night, as a share of price
HORIZONS = (21, 42, 63, 250)


def night_paths(df):
    """Per night, in R: the result, the open result at Prague midnight, and the lowest open result before and after it."""
    nt, (o, h, l) = os16.nights(df, True)
    nt = nt[nt["day"] >= pd.Timestamp(os16.JUDGED_FROM)].reset_index(drop=True)
    dist = nt["rng"].rolling(os16.LOOKBACK, min_periods=os16.LOOKBACK).mean().shift(1).to_numpy()
    ny = df.index.tz_convert(os16.NY)
    prague = df.index.tz_convert("Europe/Prague")
    pday = np.asarray(prague.tz_localize(None).normalize())
    wd = np.asarray(ny.dayofweek)
    cost = costs.COST["NAS100"]
    rows = []
    for i, row in enumerate(nt.itertuples(index=False)):
        if np.isnan(dist[i]) or wd[row.first] == 4:                     # no Friday evening entries
            continue
        d = dist[i]; stop = row.entry * (1 - d)
        seg = slice(row.first, row.last)
        px, end = row.exit, row.last
        for j in range(row.first, row.last):
            if o[j] <= stop:
                px, end = o[j], j; break
            if l[j] <= stop:
                px, end = stop, j + 1; break
        stopped = px != row.exit or end != row.last
        lows = np.minimum(l[row.first:max(end, row.first + 1)], np.inf)
        if stopped:
            lows = np.r_[l[row.first:end - 1] if end - 1 > row.first else np.array([]), px]      # the stop bar counts as the fill price
        mid = np.searchsorted(pday[row.first:row.last] != pday[row.first], True)                  # first bar of the next Prague day
        k = min(mid, len(lows))
        low_a = lows[:k].min() / row.entry - 1 if k > 0 else 0.0
        low_b = lows[k:].min() / row.entry - 1 if len(lows) > k else None                         # None: closed before midnight
        mark = (o[row.first + k] / row.entry - 1) if low_b is not None else None
        fee = cost * (2 + (1 if stopped else 0))
        rows.append(dict(day=row.day, dist=d, total=(px / row.entry - 1 - fee) / d, low_a=min(low_a, 0.0) / d - cost / d,
                         low_b=None if low_b is None else min(low_b, 0.0) / d - cost / d, closed_early=low_b is None))
    return pd.DataFrame(rows)


def replay(p, risk, model, days, markup):
    """p: frame from night_paths. Returns pass / breach / out of time, % of start nights."""
    tot = (p["total"].to_numpy() - markup / p["dist"].to_numpy()) * risk
    la = p["low_a"].to_numpy() * risk
    lb = np.array([np.nan if v is None else v for v in p["low_b"]], float) * risk
    early = p["closed_early"].to_numpy()
    n = len(p) - days
    res = np.zeros(3)
    for s in range(n):
        closed = 0.0; hi = 0.0; best = 0.0; phase = 0; traded = 0; state = 2
        # evening of the first entry: only the part before midnight counts on that firm day
        day_start = closed
        def limits(day_start, hi):
            if model == "1step":
                return day_start - 0.03, hi - 0.10
            return day_start - 0.05, -0.10
        for k in range(s, s + days):
            # firm day of entry k (evening): the day's earlier closed result is already in `closed`
            dl, ml = limits(day_start, hi)
            if closed + la[k] <= max(dl, ml) + 1e-12:
                state = 1; break
            if early[k]:                                    # stopped before midnight: booked the same firm day
                closed += tot[k]
                if closed <= max(dl, ml) + 1e-12:
                    state = 1; break
                day_pnl = closed - day_start
            # midnight: new firm day
            if not early[k]:
                pass
            hi = max(hi, closed) if model == "1step" else hi
            new_start = closed
            dl, ml = limits(new_start, hi)
            if not early[k]:
                if closed + lb[k] <= max(dl, ml) + 1e-12:
                    state = 1; break
                closed += tot[k]
                if closed <= max(dl, ml) + 1e-12:
                    state = 1; break
            traded += 1
            best = max(best, closed - (day_start if early[k] else new_start))
            day_start = new_start                           # the next entry is on this same firm day, in the evening
            if model == "1step":
                if closed >= 0.10 - 1e-12 and best <= 0.5 * closed + 1e-12:
                    state = 0; break
            else:
                if phase == 0 and closed >= 0.10 - 1e-12 and traded >= 4:
                    phase, closed, traded, day_start, best = 1, 0.0, 0, 0.0, 0.0
                elif phase == 1 and closed >= 0.05 - 1e-12 and traded >= 4:
                    state = 0; break
        res[state] += 1
    return res / n * 100


def main():
    df = os16.load_minute()
    p = night_paths(df)
    t = p["total"].to_numpy()
    print(f"{len(p)} nights from {p['day'].iloc[0].date()} to {p['day'].iloc[-1].date()} (Friday entries left out). "
          f"Average {t.mean():+.3f}R, t-stat {t.mean() / t.std(ddof=1) * np.sqrt(len(t)):.2f}, stopped before midnight on {p['closed_early'].mean():.0%} of nights.")
    for markup in MARKUPS:
        print(f"\nExtra cost per night {markup * 100:.3f}% of price (about {markup / p['dist'].mean():.3f}R):")
        for model in ("1step", "2step"):
            line = f"  {model}:"
            for H in HORIZONS:
                best = max(((replay(p, r, model, H, markup), r) for r in RISKS), key=lambda x: x[0][0])
                res, r = best
                line += f"  {H:>3d} nights: risk {r * 100:.2f}% pass {res[0]:4.1f} breach {res[1]:4.1f} open {res[2]:4.1f} |"
            print(line)


if __name__ == "__main__":
    main()
