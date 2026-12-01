"""Independent rebuild of Study 2 (written separately from study2.py, plain Python + csv).

Reads the same downloaded files, recomputes every bet and fill from the rules text in
predict/RULES.md, and compares them with predict/weather/out/study2_bets.csv.

  python predict/weather/study2_verify.py
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import math
import os
import statistics
import sys
from collections import defaultdict
from zoneinfo import ZoneInfo

from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "out")


def rows(name):
    path = os.path.join(DATA, name)
    op = gzip.open if name.endswith(".gz") else open
    with op(path, "rt", newline="") as f:
        yield from csv.DictReader(f)


def utc_epoch(s: str) -> int:
    s = s.strip().replace("T", " ").replace("Z", "")
    s = s.split("+")[0]
    fmt = "%Y-%m-%d %H:%M:%S" if s.count(":") == 2 else "%Y-%m-%d %H:%M"
    return int(dt.datetime.strptime(s, fmt).replace(tzinfo=dt.timezone.utc).timestamp())


def at_local(day: dt.date, hour: int, tz: str) -> int:
    return int(dt.datetime(day.year, day.month, day.day, hour, tzinfo=ZoneInfo(tz)).timestamp())


def num(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def main():
    markets = list(rows("markets.csv"))
    tz_of = {m["station"]: m["tz"] for m in markets}

    # every strike read from the ticker alone (some archived markets have blank strike fields)
    values = defaultdict(list)
    for m in markets:
        tail = m["ticker"].split("-")[-1]
        m["_kind"], m["_v"] = tail[0], float(tail[1:])
        values[m["event_ticker"]].append(m["_v"])
    for m in markets:
        v, vals = m["_v"], values[m["event_ticker"]]
        if m["_kind"] == "B":
            m["_st"], m["_lo"], m["_hi"] = "between", v - 0.5, v + 0.5
        elif v == max(vals):
            m["_st"], m["_lo"], m["_hi"] = "greater", v, None
        elif v == min(vals):
            m["_st"], m["_lo"], m["_hi"] = "less", None, v
        else:
            raise ValueError(f"cannot read the strike of {m['ticker']}")

    # forecasts: (station, valid 00Z epoch) -> list of (runtime, txn)
    fc = defaultdict(list)
    for r in rows("nbm_txn.csv.gz"):
        ft = utc_epoch(r["ftime"])
        if ft % 86400 != 0:
            continue
        v = num(r["txn"])
        if v is None:
            continue
        fc[(r["station"], ft)].append((utc_epoch(r["runtime"]), v))

    def forecast(station, day):
        cutoff = at_local(day, 10, tz_of[station]) - 7200
        valid = int(dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc).timestamp()) + 86400
        best = None
        for run, v in fc.get((station, valid), []):
            if run <= cutoff and (best is None or run > best[0]):
                best = (run, v)
        return None if best is None else best[1]

    high = {}
    for r in rows("cli_high.csv.gz"):
        v = num(r["high"])
        if v is not None:
            high[(r["station"], r["date"][:10])] = v

    f_cache = {}

    def f_of(station, day):
        k = (station, day)
        if k not in f_cache:
            f_cache[k] = forecast(station, day)
        return f_cache[k]

    stat_cache = {}

    def bias_spread(station, day):
        k = (station, day)
        if k in stat_cache:
            return stat_cache[k]
        errs = []
        for back in range(1, 366):
            d = day - dt.timedelta(days=back)
            f = f_of(station, d)
            h = high.get((station, d.isoformat()))
            if f is not None and h is not None:
                errs.append(h - f)
        res = (statistics.fmean(errs), statistics.stdev(errs)) if len(errs) >= 120 else None
        stat_cache[k] = res
        return res

    quote = {}
    for r in rows("candles.csv.gz"):
        quote[(r["ticker"], int(float(r["end_ts"])))] = (num(r["yes_bid"]), num(r["yes_ask"]))

    trades = defaultdict(list)
    for r in rows("trades.csv.gz"):
        side = r.get("taker_outcome_side") or r.get("taker_side")
        trades[r["ticker"]].append((utc_epoch(r["created_time"][:19]), side, num(r["yes_price"]), num(r["no_price"])))

    def chance(m, centre, width):
        st = m["_st"]
        if st == "less":
            top = math.ceil(m["_hi"]) - 1
            return norm.cdf((top + 0.5 - centre) / width)
        if st == "greater":
            bottom = math.floor(m["_lo"]) + 1
            return norm.sf((bottom - 0.5 - centre) / width)
        lo, hi = math.ceil(m["_lo"]), math.floor(m["_hi"])
        return norm.cdf((hi + 0.5 - centre) / width) - norm.cdf((lo - 0.5 - centre) / width)

    def fee(p):
        return 0.07 * p * (1 - p)

    def cents_down(x):
        return math.floor(round(x * 100, 6)) / 100

    bets = []
    for m in markets:
        day = dt.date.fromisoformat(m["event_date"])
        snap = at_local(day, 10, m["tz"])
        noon = at_local(day, 12, m["tz"])
        q2 = quote.get((m["ticker"], snap))
        if not q2 or q2[0] is None or q2[1] is None:
            continue
        bid, ask = q2
        if not (bid > 0 and ask < 1 and ask > bid and ask - bid <= 0.10 + 1e-9):
            continue
        f = f_of(m["station"], day)
        bs = bias_spread(m["station"], day)
        if f is None or bs is None:
            continue
        q = chance(m, f + bs[0], max(bs[1], 1.0))
        won = m["result"] == "yes"
        no_cost = 1 - bid
        if q - ask - fee(ask) >= 0.05:
            bets.append((m["ticker"], "2a", "yes", ask, (1 if won else 0) - ask - fee(ask)))
        elif (1 - q) - no_cost - fee(no_cost) >= 0.05:
            bets.append((m["ticker"], "2a", "no", no_cost, (0 if won else 1) - no_cost - fee(no_cost)))
        if q <= 0.02 and 0.90 <= no_cost <= 0.98:
            bets.append((m["ticker"], "2c", "no", no_cost, (0 if won else 1) - no_cost - fee(no_cost)))
        window = [t for t in trades.get(m["ticker"], []) if snap <= t[0] < noon]
        by = cents_down(q - 0.05)
        if by >= 0.01 and by < ask and any(s == "no" and yp is not None and yp < by - 1e-9 for _, s, yp, _ in window):
            bets.append((m["ticker"], "2b", "yes", by, (1 if won else 0) - by))
        bn = cents_down((1 - q) - 0.05)
        if bn >= 0.01 and bn < no_cost and any(s == "yes" and npx is not None and npx < bn - 1e-9 for _, s, _, npx in window):
            bets.append((m["ticker"], "2b", "no", bn, (0 if won else 1) - bn))

    mine = {(t, r, s): (c, p) for t, r, s, c, p in bets}
    theirs = {}
    with open(os.path.join(OUT, "study2_bets.csv"), newline="") as fh:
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
    print(f"only in rebuild {len(only_mine)}, only in study2 {len(only_theirs)}, price/profit differences {len(diffs)}")
    for k in (only_mine[:5] + only_theirs[:5] + diffs[:5]):
        print("  ", k, mine.get(k), theirs.get(k))
    same = not only_mine and not only_theirs and not diffs
    print("MATCH" if same else "MISMATCH")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
