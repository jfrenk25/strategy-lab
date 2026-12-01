"""Independent rebuild of Study 4 (written separately from study4.py, plain Python + csv).

Reads the same downloaded files, recomputes every bet from the rules text in predict/RULES.md,
and compares them with out/study4_bets.csv.

  python predict/crypto/study4_verify.py [--data DIR --out DIR]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import math
import os
import statistics
import sys
from collections import defaultdict
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
NEW_YORK = ZoneInfo("America/New_York")


def rows(folder, name):
    path = os.path.join(folder, name)
    op = gzip.open if name.endswith(".gz") else open
    with op(path, "rt", newline="") as f:
        yield from csv.DictReader(f)


def num(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def et_hour(day: dt.date, hour: int) -> int:
    local = dt.datetime.combine(day, dt.time(hour)).replace(tzinfo=NEW_YORK)
    return int(local.astimezone(dt.timezone.utc).timestamp())


def fee(p):
    return 0.07 * p * (1 - p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(HERE, "data"))
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    a = ap.parse_args()
    D, O = a.data, a.out

    closes = {}
    for name, key in (("spot.csv.gz", "spot"), ("dvol.csv.gz", "dvol")):
        for r in rows(D, name):
            v = num(r["close"])
            if v is not None:
                closes[(key, r["coin"], int(float(r["ts"])))] = v

    def ending(key, coin, t):
        return closes.get((key, coin, t - 3600))

    markets = list(rows(D, "markets.csv"))
    coins = sorted({m["coin"] for m in markets})
    days = sorted({dt.date.fromisoformat(m["event_date"]) for m in markets})
    start = days[0] - dt.timedelta(days=365)

    day_info = {}
    for coin in coins:
        d = start
        while d <= days[-1]:
            s = ending("spot", coin, et_hour(d, 12))
            p = ending("spot", coin, et_hour(d, 17))
            dv = ending("dvol", coin, et_hour(d, 12))
            v = dv / 100 if dv is not None and dv > 0 else None
            z = math.log(p / s) / v if s and p and v else None
            day_info[(coin, d)] = (s, v, z)
            d += dt.timedelta(days=1)

    def past(coin, day):
        out = []
        for back in range(1, 366):
            z = day_info.get((coin, day - dt.timedelta(days=back)), (None, None, None))[2]
            if z is not None:
                out.append(z)
        return out

    quote = {}
    for r in rows(D, "candles12.csv.gz"):
        quote[(r["ticker"], int(float(r["end_ts"])))] = (num(r["yes_bid"]), num(r["yes_ask"]))

    cache = {}
    bets = []
    for m in markets:
        day = dt.date.fromisoformat(m["event_date"])
        k = (m["ticker"], et_hour(day, 12))
        if k not in quote:
            continue
        s, v, _ = day_info.get((m["coin"], day), (None, None, None))
        if not s or not v:
            continue
        if (m["coin"], day) not in cache:
            cache[(m["coin"], day)] = past(m["coin"], day)
        zs = cache[(m["coin"], day)]
        if len(zs) < 300:
            continue
        st = m["strike_type"]
        if st == "greater":
            cut = math.log(float(m["floor_strike"]) / s) / v
            q = sum(1 for z in zs if z > cut) / len(zs)
        elif st == "less":
            cut = math.log(float(m["cap_strike"]) / s) / v
            q = sum(1 for z in zs if z < cut) / len(zs)
        else:
            lo, hi = math.log(float(m["floor_strike"]) / s) / v, math.log(float(m["cap_strike"]) / s) / v
            q = sum(1 for z in zs if lo <= z <= hi) / len(zs)
        bid, ask = quote[k]
        won = m["result"] == "yes"
        # 4b: far strikes, NO at 90-98c, no spread limit
        if bid is not None and q <= 0.02 and 0.90 - 1e-9 <= 1 - bid <= 0.98 + 1e-9:
            c = 1 - bid
            bets.append((m["ticker"], "4b", "no", c, (0 if won else 1) - c - fee(c)))
        # 4a
        if bid is None or ask is None or not (bid > 0 and ask < 1 and ask > bid and ask - bid <= 0.10 + 1e-9):
            continue
        if q - ask - fee(ask) >= 0.05:
            bets.append((m["ticker"], "4a", "yes", ask, (1 if won else 0) - ask - fee(ask)))
        elif (1 - q) - (1 - bid) - fee(1 - bid) >= 0.05:
            c = 1 - bid
            bets.append((m["ticker"], "4a", "no", c, (0 if won else 1) - c - fee(c)))

    mine = {(t, r, sd): (c, p) for t, r, sd, c, p in bets}
    theirs = {}
    with open(os.path.join(O, "study4_bets.csv"), newline="") as fh:
        for r in csv.DictReader(fh):
            theirs[(r["ticker"], r["rule"], r["side"])] = (float(r["cost"]), float(r["pnl"]))
    only_mine = sorted(set(mine) - set(theirs))
    only_theirs = sorted(set(theirs) - set(mine))
    diffs = [k for k in set(mine) & set(theirs) if abs(mine[k][0] - theirs[k][0]) > 1e-9 or abs(mine[k][1] - theirs[k][1]) > 1e-9]
    by_rule = defaultdict(list)
    for (t, r, sd), (c, p) in mine.items():
        by_rule[r].append(p)
    print("rebuilt bets:", {r: len(v) for r, v in sorted(by_rule.items())},
          "means:", {r: round(statistics.fmean(v), 5) for r, v in sorted(by_rule.items()) if v})
    print(f"only in rebuild {len(only_mine)}, only in study4 {len(only_theirs)}, price/profit differences {len(diffs)}")
    for k in (only_mine[:5] + only_theirs[:5] + diffs[:5]):
        print("  ", k, mine.get(k), theirs.get(k))
    same = not only_mine and not only_theirs and not diffs
    print("MATCH" if same else "MISMATCH")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
