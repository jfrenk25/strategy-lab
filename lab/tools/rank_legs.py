"""Rank the lab's tested legs by how often they would have passed a prop-firm challenge inside a set number of days.

A calculator, not a test of edge. Each leg's own day-by-day results on the 2010 to 2021 futures bars are replayed from
every possible start day, at several sizes, against the challenge rules as the lab recorded them in November 2026
(CHECK THEM AGAINST THE FIRM'S PAGE). The size shown for each leg is the one that passed most often ON THESE SAME YEARS,
so every figure here is on the generous side: sizes were picked with hindsight, start days overlap, and the years are
the ones the legs were already judged on.

Legs (rules in LAB_RULES.md, studies 14 and 15):
  overnight_indices   PASSED study 14      buy NQ, ES, YM futures at 16:00 New York, sell 09:00 next trading day
  nq_dip_buy          REJECTED study 14    Cutler RSI(3) < 10 on the Nasdaq, in at 10:00, out at 10:00 after the first up close
  gold_overnight      REJECTED study 15    the overnight hold on the gold future
  ensembles           not tested as rules  the legs above added together at equal risk
A rejected leg is listed so the ranking is complete; it has no shown edge and its pass rate is luck plus hindsight sizing.

Rules modelled, on results at each day's end and the worst point inside the day:
  1step: +10%; daily loss 3% of the day's starting balance; max loss 10% under the highest day-start balance;
         the best day at most half of the profit.
  2step: +10%, then +5% from a fresh balance; daily loss 5% of the start; max loss 10% under the start;
         at least 4 trading days in each phase.
Sizes are fixed multiples of the account ("x2" = positions worth twice the account). Not modelled: the firm's day
boundary (a night's result is booked on the day it ends), financing on CFDs, margin limits, news and weekend rules.

Usage (from the repo root): python lab/tools/rank_legs.py [days ...]     default: 21 42 63
"""
import os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.join(HERE, "..")
sys.path.insert(0, LAB); sys.path.insert(0, os.path.join(LAB, "intraday"))
import costs
import zenom_style as z

NY = "America/New_York"
SIZES = (0.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10)


def hourly(m):
    df = z.load(m)
    ny = df.index.tz_convert(NY).tz_localize(None)
    return df, ny.to_numpy(), df["low"].to_numpy()


def worst_between(tt, lows, t0, t1, base):
    i0, i1 = np.searchsorted(tt, np.datetime64(t0)), np.searchsorted(tt, np.datetime64(t1))
    return min(lows[i0:i1].min() / base - 1, 0.0) if i1 > i0 else 0.0


def overnight_leg(markets):
    """Per exit day: the night's return after costs and its worst point, averaged over the markets."""
    rets, worsts = {}, {}
    for m in markets:
        df, tt, lows = hourly(m)
        cp = z.window(z.clock_prices(df)).dropna(subset=["p16"])
        days = list(cp.index); r, w = {}, {}
        for a, b in zip(days[:-1], days[1:]):
            if np.isnan(cp.at[b, "p09"]) or cp.at[a, "contract"] != cp.at[b, "contract"]:
                continue
            base = cp.at[a, "p16"]
            r[b] = cp.at[b, "p09"] / base - 1 - 2 * costs.COST[m]
            w[b] = worst_between(tt, lows, a + pd.Timedelta(hours=16), b + pd.Timedelta(hours=9), base) - costs.COST[m]
        rets[m], worsts[m] = pd.Series(r), pd.Series(w)
    return pd.DataFrame(rets).mean(axis=1), pd.DataFrame(worsts).mean(axis=1)


def dip_buy_leg():
    """Per day while a trade is open: the 10:00-to-10:00 change and the worst point inside it."""
    df, tt, lows = hourly("NAS100")
    d = z.window(z.clock_prices(df)).dropna(subset=["p10", "p16"])
    tr = z.dip_buy(d)
    idx = list(d.index); pos = {t: i for i, t in enumerate(idx)}
    r, w = {}, {}
    c = costs.COST["NAS100"]
    for _, t in tr.iterrows():
        i0, i1 = pos[t["entry"]], pos[t["exit"]]
        for i in range(i0, i1):
            a, b = idx[i], idx[i + 1]
            base = d.at[a, "p10"]
            fee = (c if i == i0 else 0.0) + (c if i + 1 == i1 else 0.0)
            r[b] = r.get(b, 0.0) + d.at[b, "p10"] / base - 1 - fee
            w[b] = w.get(b, 0.0) + worst_between(tt, lows, a + pd.Timedelta(hours=10), b + pd.Timedelta(hours=10), base) - fee
    return pd.Series(r), pd.Series(w)


def challenge(r, w, size, model, days):
    """Share of start days that pass, breach, or run out of time. r, w: daily result and worst point, as fractions."""
    r, w = size * r, size * w
    n = len(r) - days
    res = np.zeros(3)
    for s in range(n):
        bal = hi = best = 0.0; phase = 0; traded = 0; state = 2
        for k in range(s, s + days):
            start = bal
            if model == "1step":
                hi = max(hi, start); dlim = 0.03 * (1 + start); floor = hi - 0.10 * (1 + hi)
            else:
                dlim = 0.05; floor = -0.10
            if start - (start + w[k]) >= dlim - 1e-12 or start + w[k] <= floor + 1e-12:
                state = 1; break
            bal = start + r[k]
            if start - bal >= dlim - 1e-12 or bal <= floor + 1e-12:
                state = 1; break
            traded += r[k] != 0
            best = max(best, bal - start)
            if model == "1step":
                if bal >= 0.10 and best <= 0.5 * bal:
                    state = 0; break
            else:
                if phase == 0 and bal >= 0.10 and traded >= 4:
                    phase, bal, traded = 1, 0.0, 0
                elif phase == 1 and bal >= 0.05 and traded >= 4:
                    state = 0; break
        res[state] += 1
    return res / n * 100


def main():
    horizons = [int(a) for a in sys.argv[1:]] or [21, 42, 63]
    legs = {}
    r, w = overnight_leg(z.INDICES); legs["overnight_indices   (PASSED)"] = (r, w)
    rd, wd = dip_buy_leg(); legs["nq_dip_buy          (rejected)"] = (rd, wd)
    rg, wg = overnight_leg(("XAUUSD",)); legs["gold_overnight      (rejected)"] = (rg, wg)
    days = sorted(set(r.index) | set(rd.index) | set(rg.index))
    full = {k: (a.reindex(days).fillna(0.0), b.reindex(days).fillna(0.0)) for k, (a, b) in legs.items()}
    sd = {k: a[a != 0].std() * np.sqrt((a != 0).mean()) for k, (a, b) in full.items()}       # per calendar day, flat days included
    def blend(names):
        tot_r = sum(full[n][0] / sd[n] for n in names); tot_w = sum(full[n][1] / sd[n] for n in names)
        scale = sd[names[0]] / np.sqrt(len(names))                                                   # keep the blend near the first leg's size scale
        return tot_r * scale, tot_w * scale
    names = list(legs)
    full["ensemble: overnight + dip-buy"] = blend(names[:2])
    full["ensemble: all three"] = blend(names)
    print(f"{len(days)} days, {days[0].date()} to {days[-1].date()}. Sizes tried: {SIZES}.")
    for k, (a, b) in full.items():
        act = a[a != 0]
        print(f"  {k:32s} active days {len(act):5d}  average {act.mean() * 100:+.3f}%  typical swing {act.std() * 100:.2f}%  worst day {a.min() * 100:+.1f}%")
    rows = []
    for H in horizons:
        print(f"\nInside {H} trading days (best size for each; pass / breach / out of time, % of start days):")
        for k, (a, b) in full.items():
            line = f"  {k:32s}"
            for model in ("1step", "2step"):
                best = max(((challenge(a.to_numpy(), b.to_numpy(), s, model, H), s) for s in SIZES), key=lambda x: x[0][0])
                res, s = best
                line += f" | {model} x{s:<4g} {res[0]:5.1f} / {res[1]:5.1f} / {res[2]:5.1f}"
                rows.append((H, k, model, s, res[0]))
            print(line)
    return rows


if __name__ == "__main__":
    main()
