"""Independent rebuild of Study 3 (written separately from study3.py, plain Python + csv).

Reads the same downloaded files, recomputes every bet from the rules text in predict/RULES.md,
and compares them with out/study3_bets.csv.

  python predict/weather/study3_verify.py [--data DIR --out DIR]
"""
from __future__ import annotations

import argparse
import bisect
import csv
import datetime as dt
import gzip
import math
import os
import statistics
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))


def rows(folder, name):
    path = os.path.join(folder, name)
    op = gzip.open if name.endswith(".gz") else open
    with op(path, "rt", newline="") as f:
        yield from csv.DictReader(f)


def utc_epoch(s: str) -> int:
    s = s.strip().replace("T", " ").replace("Z", "")[:19]
    fmt = "%Y-%m-%d %H:%M:%S" if s.count(":") == 2 else "%Y-%m-%d %H:%M"
    return int(dt.datetime.strptime(s, fmt).replace(tzinfo=dt.timezone.utc).timestamp())


def whole_f(c10: int) -> int:
    """Exact: tenths of C -> F, nearest whole degree, halves up."""
    return math.floor(Fraction(c10 * 9, 50) + 32 + Fraction(1, 2))


def lst_midnight(day: dt.date, tz: str) -> int:
    std = ZoneInfo(tz).utcoffset(dt.datetime(day.year, 1, 1))      # January is standard time in the US
    return int(dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc).timestamp() - std.total_seconds())


def clock(day: dt.date, hour: int, minute: int, tz: str) -> int:
    return int(dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZoneInfo(tz)).timestamp())


def fee(p):
    return 0.07 * p * (1 - p)


def num(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(HERE, "data"))
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    a = ap.parse_args()
    D, O = a.data, a.out

    markets = list(rows(D, "markets.csv"))
    tz_of = {}
    for m in markets:
        tz_of[m["station"]] = m["tz"]
    # strikes from the ticker
    values = defaultdict(list)
    for m in markets:
        tail = m["ticker"].split("-")[-1]
        m["_kind"], m["_v"] = tail[0], float(tail[1:])
        m["_day"] = dt.date.fromisoformat(m["event_date"])
        values[m["event_ticker"]].append(m["_v"])
    for m in markets:
        v, vals = m["_v"], values[m["event_ticker"]]
        if m["_kind"] == "B":
            m["_yes"] = (lambda lo, hi: (lambda h: lo <= h <= hi))(v - 0.5, v + 0.5)
            m["_dead"] = (lambda hi: (lambda M: M > hi))(v + 0.5)
            m["_won"] = lambda M: False
        elif v == max(vals):
            m["_yes"] = (lambda fl: (lambda h: h > fl))(v)
            m["_dead"] = lambda M: False
            m["_won"] = (lambda fl: (lambda M: M > fl))(v)
        elif v == min(vals):
            m["_yes"] = (lambda cp: (lambda h: h < cp))(v)
            m["_dead"] = (lambda cp: (lambda M: M >= cp))(v)
            m["_won"] = lambda M: False
        else:
            raise ValueError(m["ticker"])

    # readings: station -> sorted [(epoch, F)], one per time (the highest)
    best = {}
    for r in rows(D, "asos_temps.csv.gz"):
        c10 = num(r["tc10"])
        if c10 is None:
            continue
        k = (r["station"], utc_epoch(r["valid"]))
        f = whole_f(int(c10))
        if k not in best or f > best[k]:
            best[k] = f
    obs = defaultdict(list)
    for (st, t), f in best.items():
        obs[st].append((t, f))
    times = {}
    for st in obs:
        obs[st].sort()
        times[st] = [t for t, _ in obs[st]]

    def readings(st, day):
        if st not in obs:
            return None
        tz = tz_of[st]
        start, cut = lst_midnight(day, tz), clock(day, 14, 55, tz)
        i0, i1 = bisect.bisect_left(times[st], start), bisect.bisect_right(times[st], cut)
        if i1 <= i0:
            return None
        M = max(f for _, f in obs[st][i0:i1])
        t_last, C = obs[st][i1 - 1]
        return M, C, t_last >= cut - 90 * 60

    runs = defaultdict(list)
    for r in rows(D, "nbm_txn.csv.gz"):
        if not r["ftime"].strip().endswith("00:00:00"):
            continue
        v = num(r["txn"])
        if v is not None:
            runs[(r["station"], utc_epoch(r["ftime"]))].append((utc_epoch(r["runtime"]), v))

    def forecast(st, day):
        lim = clock(day, 13, 0, tz_of[st])
        valid = int(dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc).timestamp()) + 86400
        ok = [(t, v) for t, v in runs.get((st, valid), []) if t <= lim]
        return max(ok)[1] if ok else None

    high = {}
    for r in rows(D, "cli_high.csv.gz"):
        h = num(r["high"])
        if h is not None:
            high[(r["station"], r["date"][:10])] = h

    def group(M, C, F):
        g = M - C
        gg = 0 if g <= 0 else 1 if g <= 2 else 2
        u = F - M
        ug = 0 if u <= 0 else 1 if u <= 2 else 2 if u <= 4 else 3
        return (gg, ug)

    # every station-day's numbers
    first_event = min(m["_day"] for m in markets)
    last_event = max(m["_day"] for m in markets)
    day0 = max(dt.date(2024, 1, 1), first_event - dt.timedelta(days=365))
    info = {}
    train = []          # (day, group, R)
    for st in sorted(tz_of):
        day = day0
        while day <= last_event:
            rd = readings(st, day)
            F = forecast(st, day)
            info[(st, day)] = (rd, F)
            if rd and rd[2] and F is not None and (st, day.isoformat()) in high:
                train.append((day, group(rd[0], rd[1], F), int(high[(st, day.isoformat())] - rd[0])))
            day += dt.timedelta(days=1)
    train.sort()
    tdays = [d for d, _, _ in train]
    tables = {}

    def table(day):
        if day not in tables:
            i0 = bisect.bisect_left(tdays, day - dt.timedelta(days=365))
            i1 = bisect.bisect_left(tdays, day)
            cnt = defaultdict(Counter)
            for _, g, r in train[i0:i1]:
                cnt[g][r] += 1
            tables[day] = cnt
        return tables[day]

    quote = {}
    for r in rows(D, "candles15.csv.gz"):
        quote[(r["ticker"], int(float(r["end_ts"])))] = (num(r["yes_bid"]), num(r["yes_ask"]))

    bets = []
    for m in markets:
        st, day = m["station"], m["_day"]
        snap = clock(day, 15, 0, m["tz"])
        if (m["ticker"], snap) not in quote:
            continue
        rd, F = info.get((st, day), (None, None))
        if not rd or not rd[2]:
            continue
        M, C, _ = rd
        bid, ask = quote[(m["ticker"], snap)]
        won = m["result"] == "yes"
        # 3b
        if m["_dead"](M) and bid is not None and bid > 0 and 1 - bid <= 0.97 + 1e-9:
            c = 1 - bid
            bets.append((m["ticker"], "3b", "no", c, (0 if won else 1) - c - fee(c)))
        elif m["_won"](M) and ask is not None and ask < 1 and ask <= 0.97 + 1e-9:
            bets.append((m["ticker"], "3b", "yes", ask, (1 if won else 0) - ask - fee(ask)))
        # 3a
        if bid is None or ask is None or not (bid > 0 and ask < 1 and ask > bid and ask - bid <= 0.10 + 1e-9) or F is None:
            continue
        cnt = table(day).get(group(M, C, F))
        n = sum(cnt.values()) if cnt else 0
        if n < 50:
            continue
        q = sum(k for r, k in cnt.items() if m["_yes"](M + r)) / n
        no_cost = 1 - bid
        if q - ask - fee(ask) >= 0.05:
            bets.append((m["ticker"], "3a", "yes", ask, (1 if won else 0) - ask - fee(ask)))
        elif (1 - q) - no_cost - fee(no_cost) >= 0.05:
            bets.append((m["ticker"], "3a", "no", no_cost, (0 if won else 1) - no_cost - fee(no_cost)))

    mine = {(t, r, s): (c, p) for t, r, s, c, p in bets}
    theirs = {}
    with open(os.path.join(O, "study3_bets.csv"), newline="") as fh:
        for r in csv.DictReader(fh):
            theirs[(r["ticker"], r["rule"], r["side"])] = (float(r["cost"]), float(r["pnl"]))
    only_mine = sorted(set(mine) - set(theirs))
    only_theirs = sorted(set(theirs) - set(mine))
    diffs = [k for k in set(mine) & set(theirs) if abs(mine[k][0] - theirs[k][0]) > 1e-9 or abs(mine[k][1] - theirs[k][1]) > 1e-9]
    by_rule = defaultdict(list)
    for (t, r, s), (c, p) in mine.items():
        by_rule[r].append(p)
    print("rebuilt bets:", {r: len(v) for r, v in sorted(by_rule.items())},
          "means:", {r: round(statistics.fmean(v), 5) for r, v in sorted(by_rule.items()) if v})
    print(f"only in rebuild {len(only_mine)}, only in study3 {len(only_theirs)}, price/profit differences {len(diffs)}")
    for k in (only_mine[:5] + only_theirs[:5] + diffs[:5]):
        print("  ", k, mine.get(k), theirs.get(k))
    same = not only_mine and not only_theirs and not diffs
    print("MATCH" if same else "MISMATCH")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
