"""Independent rebuild of Study 5a (written separately from study5.py, plain Python + csv).

  python predict/crypto/study5_verify.py [--data5 DIR --data DIR --out DIR]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import math
import os
import re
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


def et_hour(day, hour):
    return int(dt.datetime.combine(day, dt.time(hour)).replace(tzinfo=NEW_YORK).astimezone(dt.timezone.utc).timestamp())


def fee(p):
    return 0.07 * p * (1 - p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data5", default=os.path.join(HERE, "data5"))
    ap.add_argument("--data", default=os.path.join(HERE, "data"))
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    a = ap.parse_args()

    closes = {}
    for name, key in (("spot.csv.gz", "spot"), ("dvol.csv.gz", "dvol")):
        for r in rows(a.data, name):
            v = num(r["close"])
            if v is not None:
                closes[(key, r["coin"], int(float(r["ts"])))] = v

    markets = list(rows(a.data5, "markets.csv"))
    # bracket width per event from the spacing of its B centres; tails by position
    centres = defaultdict(list)
    for m in markets:
        mm = re.search(r"-([BT])(\d+(?:\.\d+)?)$", m["ticker"])
        m["_k"], m["_v"] = mm.group(1), float(mm.group(2))
        if m["_k"] == "B":
            centres[m["event_ticker"]].append(m["_v"])
    for m in markets:
        lo, hi = num(m["floor_strike"]), num(m["cap_strike"])
        st = m["strike_type"]
        if not st or (lo is None and hi is None):
            cs = sorted(set(centres[m["event_ticker"]]))
            if m["_k"] == "B":
                w = min(b - a_ for a_, b in zip(cs, cs[1:]))
                st, lo, hi = "between", round(m["_v"] - w / 2, 2), round(m["_v"] + w / 2 - 0.01, 2)
            elif m["_v"] > cs[-1]:
                st, lo, hi = "greater", m["_v"], None
            else:
                st, lo, hi = "less", None, m["_v"]
        m["_st"], m["_lo"], m["_hi"] = st, lo, hi

    coins = sorted({m["coin"] for m in markets})
    days = sorted({dt.date.fromisoformat(m["event_date"]) for m in markets})
    info = {}
    for coin in coins:
        d = days[0] - dt.timedelta(days=365)
        while d <= days[-1]:
            s = closes.get(("spot", coin, et_hour(d, 12) - 3600))
            p = closes.get(("spot", coin, et_hour(d, 17) - 3600))
            dv = closes.get(("dvol", coin, et_hour(d, 12) - 3600))
            v = dv / 100 if dv is not None and dv > 0 else None
            info[(coin, d)] = (s, v, math.log(p / s) / v if s and p and v else None)
            d += dt.timedelta(days=1)

    quote = {}
    for r in rows(a.data5, "candles12.csv.gz"):
        quote[(r["ticker"], int(float(r["end_ts"])))] = (num(r["yes_bid"]), num(r["yes_ask"]))

    cache, bets = {}, []
    for m in markets:
        day = dt.date.fromisoformat(m["event_date"])
        k = (m["ticker"], et_hour(day, 12))
        if k not in quote:
            continue
        s, v, _ = info.get((m["coin"], day), (None, None, None))
        if not s or not v:
            continue
        if (m["coin"], day) not in cache:
            cache[(m["coin"], day)] = [z for back in range(1, 366)
                                       for z in [info.get((m["coin"], day - dt.timedelta(days=back)), (None, None, None))[2]] if z is not None]
        zs = cache[(m["coin"], day)]
        if len(zs) < 300:
            continue
        if m["_st"] == "greater":
            q = sum(z > math.log(m["_lo"] / s) / v for z in zs) / len(zs)
        elif m["_st"] == "less":
            q = sum(z < math.log(m["_hi"] / s) / v for z in zs) / len(zs)
        else:
            lo, hi = math.log(m["_lo"] / s) / v, math.log(m["_hi"] / s) / v
            q = sum(lo <= z <= hi for z in zs) / len(zs)
        bid = quote[k][0]
        if bid is not None and q <= 0.02 and 0.90 - 1e-9 <= 1 - bid <= 0.98 + 1e-9:
            c = 1 - bid
            bets.append((m["ticker"], "5a", "no", c, (0 if m["result"] == "yes" else 1) - c - fee(c)))

    mine = {(t, r, sd): (c, p) for t, r, sd, c, p in bets}
    theirs = {}
    with open(os.path.join(a.out, "study5a_bets.csv"), newline="") as fh:
        for r in csv.DictReader(fh):
            theirs[(r["ticker"], r["rule"], r["side"])] = (float(r["cost"]), float(r["pnl"]))
    only_mine, only_theirs = sorted(set(mine) - set(theirs)), sorted(set(theirs) - set(mine))
    diffs = [k for k in set(mine) & set(theirs) if abs(mine[k][0] - theirs[k][0]) > 1e-9 or abs(mine[k][1] - theirs[k][1]) > 1e-9]
    ps = [p for c, p in mine.values()]
    print("rebuilt bets:", len(mine), "mean:", round(statistics.fmean(ps), 5) if ps else None)
    print(f"only in rebuild {len(only_mine)}, only in study5 {len(only_theirs)}, price/profit differences {len(diffs)}")
    for k in (only_mine[:5] + only_theirs[:5] + diffs[:5]):
        print("  ", k, mine.get(k), theirs.get(k))
    same = not only_mine and not only_theirs and not diffs
    print("MATCH" if same else "MISMATCH")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
