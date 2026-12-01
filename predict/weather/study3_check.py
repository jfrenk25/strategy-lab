"""Study 3 checks on made-up data, run before the real run.

  python predict/weather/study3_check.py

Part 1: hand-built cases (T-group, climate day, cutoff, freshness, groups, window, strikes,
        decided brackets, fees, the 3a and 3b decisions).
Part 2: two made-up worlds run through study3.main() and study3_verify.py:
        fair prices (nothing should pass) and planted mispricing (3a and 3b should pass).
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import json
import math
import os
import random
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fetch_study3 as f3  # noqa: E402
import study2 as s2  # noqa: E402
import study3 as s3  # noqa: E402

FAILS = []
N = 0


def check(name, cond):
    global N
    N += 1
    if not cond:
        FAILS.append(name)
        print("FAIL", name)


def utc(y, mo, d, h, mi=0):
    return int(dt.datetime(y, mo, d, h, mi, tzinfo=dt.timezone.utc).timestamp())


# ---------------------------------------------------------------- part 1: hand cases
def hand_cases():
    # T-group and conversion (ties round up)
    check("tgroup plain", f3.t_group_c10("KNYC 011851Z 20005KT 10SM CLR 26/18 A3001 RMK AO2 SLP163 T02560178") == 256)
    check("tgroup negative, '=' end", f3.t_group_c10("KMDW 011951Z 00000KT M02/M06 A3001 RMK AO2 T10221061=") == -22)
    check("tgroup temp only", f3.t_group_c10("KDEN 011951Z 00000KT M02/ A3001 RMK AO2 T1022") == -22)
    check("no tgroup, TSNO not read", f3.t_group_c10("KDEN 012005Z 1SM BR OVC002 A3001 RMK AO2 TSNO") is None)
    check("no RMK", f3.t_group_c10("KDEN 012005Z 1SM BR OVC002 A3001") is None)
    for c10, f in ((256, 78), (-22, 28), (-183, -1), (-178, 0), (25, 37), (-25, 28), (0, 32), (378, 100)):
        check(f"c10_to_f {c10}", s3.c10_to_f(c10) == f and f3.c10_to_f(c10) == f)
    # every whole degree F survives the trip through tenths of a degree C
    check("F -> C tenths -> F", all(s3.c10_to_f(round((f - 32) * 50 / 9)) == f for f in range(-40, 131)))

    # climate day starts at midnight standard time
    check("day start NY winter", s3.climate_day_start(dt.date(2025, 1, 15), "America/New_York") == utc(2025, 1, 15, 5))
    check("day start NY summer", s3.climate_day_start(dt.date(2025, 7, 15), "America/New_York") == utc(2025, 7, 15, 5))
    check("day start Chicago summer", s3.climate_day_start(dt.date(2025, 7, 15), "America/Chicago") == utc(2025, 7, 15, 6))
    check("day start Phoenix", s3.climate_day_start(dt.date(2025, 7, 15), "America/Phoenix") == utc(2025, 7, 15, 7))
    check("day start LA summer", s3.climate_day_start(dt.date(2025, 7, 15), "America/Los_Angeles") == utc(2025, 7, 15, 8))
    check("day start Louisville", s3.climate_day_start(dt.date(2025, 3, 20), "America/Kentucky/Louisville") == utc(2025, 3, 20, 5))
    check("snapshot NY summer", s3.snap_ts(dt.date(2025, 7, 15), "America/New_York") == utc(2025, 7, 15, 19))
    check("snapshot NY winter", s3.snap_ts(dt.date(2025, 1, 15), "America/New_York") == utc(2025, 1, 15, 20))

    # readings: day start, cutoff at 14:55, freshness 90 minutes
    d, tz = dt.date(2025, 7, 15), "America/New_York"           # EDT: day starts 05Z, cutoff 18:55Z
    ts = np.array([utc(2025, 7, 15, 4, 51), utc(2025, 7, 15, 5, 0), utc(2025, 7, 15, 16, 51),
                   utc(2025, 7, 15, 17, 51), utc(2025, 7, 15, 18, 55), utc(2025, 7, 15, 18, 56)], dtype=np.int64)
    tf = np.array([99, 70, 85, 88, 86, 95], dtype=np.int64)
    M, C, fresh = s3.readings_for({"KNYC": (ts, tf)}, "KNYC", d, tz)
    check("M ignores the previous climate day and readings after 14:55", M == 88)
    check("C is the reading at exactly 14:55", C == 86 and fresh)
    ts2 = np.array([utc(2025, 7, 15, 12, 0), utc(2025, 7, 15, 17, 25)], dtype=np.int64)
    M, C, fresh = s3.readings_for({"KNYC": (ts2, np.array([80, 84]))}, "KNYC", d, tz)
    check("fresh at exactly 90 minutes", fresh and M == 84 and C == 84)
    ts3 = np.array([utc(2025, 7, 15, 12, 0), utc(2025, 7, 15, 17, 24)], dtype=np.int64)
    check("stale at 91 minutes", s3.readings_for({"KNYC": (ts3, np.array([80, 84]))}, "KNYC", d, tz)[2] is False)
    check("no readings", s3.readings_for({}, "KNYC", d, tz) == (None, None, False))

    # duplicate times keep the highest reading
    tmp = tempfile.mkdtemp()
    p = os.path.join(tmp, "a.csv.gz")
    with gzip.open(p, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["station", "valid", "tmpf", "tc10", "speci"])
        w.writerow(["KNYC", "2025-07-15 17:51", "", "256", 0])
        w.writerow(["KNYC", "2025-07-15 17:51", "", "267", 1])
        w.writerow(["KNYC", "2025-07-15 18:51", "", "", 0])
    rd = s3.load_readings(p)
    check("duplicate time keeps highest, blank T-group skipped", list(rd["KNYC"][1]) == [80])

    # groups
    check("g groups", [s3.g_group(g) for g in (0, 1, 2, 3, 7)] == [0, 1, 1, 2, 2])
    check("u groups", [s3.u_group(u) for u in (-3, 0, 1, 2, 3, 4, 5, 9)] == [0, 0, 1, 1, 2, 2, 3, 3])

    # forecast run: latest run by 13:00 local that gives the event day's max
    idx = {("KNYC", utc(2025, 1, 16, 0)): (np.array([utc(2025, 1, 15, 7), utc(2025, 1, 15, 12), utc(2025, 1, 15, 18, 1)]), np.array([40.0, 42.0, 50.0]))}
    check("forecast run by 13:00 EST", s3.forecast_for(idx, "KNYC", dt.date(2025, 1, 15), "America/New_York") == (42.0, utc(2025, 1, 15, 12)))
    idx2 = {("KNYC", utc(2025, 7, 16, 0)): (np.array([utc(2025, 7, 15, 7), utc(2025, 7, 15, 17), utc(2025, 7, 15, 17, 1)]), np.array([80.0, 82.0, 90.0]))}
    check("forecast run by 13:00 EDT (17Z)", s3.forecast_for(idx2, "KNYC", dt.date(2025, 7, 15), "America/New_York") == (82.0, utc(2025, 7, 15, 17)))

    # 365-day window, all stations, strictly before the event day
    D = dt.date(2025, 6, 1)
    rows = []
    for back, cell, r in ((0, 1, 9), (1, 1, 1), (365, 1, 2), (366, 1, 7), (10, 2, 3)):
        rows.append({"station": "KNYC", "date": D - dt.timedelta(days=back), "cell": cell, "R": r})
    rows.append({"station": "KMDW", "date": D - dt.timedelta(days=5), "cell": 1, "R": 1})
    tab = s3.rise_tables(pd.DataFrame(rows), [D])[D]
    check("window D-365..D-1 at all stations", tab[1][0] == 3 and tab[1][1] == {1: 2 / 3, 2: 1 / 3} and tab[2] == (1, {3: 1.0}))

    # strikes: less 'cap 64' = 63 or below; between 70-71; greater 'floor 71' = 72 or above
    dist = {0: 0.5, 1: 0.3, 3: 0.2}
    check("chance less", math.isclose(s3.chance("less", np.nan, 64, 62, dist), 0.8))
    check("chance between", math.isclose(s3.chance("between", 70, 71, 70, dist), 0.8))
    check("chance greater", math.isclose(s3.chance("greater", 71, np.nan, 70, dist), 0.2))
    event = [("less", np.nan, 64), ("between", 64, 65), ("between", 66, 67), ("between", 68, 69), ("between", 70, 71), ("greater", 71, np.nan)]
    for M in (60, 64, 66, 69, 72, 80):
        dist2 = {-1: 0.05, 0: 0.4, 1: 0.25, 2: 0.15, 4: 0.1, 7: 0.05}
        check(f"chances add to 1 at M={M}", math.isclose(sum(s3.chance(s, fl, cp, M, dist2) for s, fl, cp in event), 1.0))

    # decided brackets
    check("less dead when M >= cap", s3.decided("less", np.nan, 64, 64) == "no" and s3.decided("less", np.nan, 64, 63) is None)
    check("between dead when M > cap", s3.decided("between", 70, 71, 72) == "no" and s3.decided("between", 70, 71, 71) is None)
    check("greater won when M > floor", s3.decided("greater", 71, np.nan, 72) == "yes" and s3.decided("greater", 71, np.nan, 71) is None)

    # fees and the bets
    check("fee", math.isclose(s2.taker_fee(0.5), 0.0175))
    base = {"ticker": "T", "city": "KNYC", "event_date": D, "M": 70}
    m = pd.DataFrame([{**base, "q": 0.60, "yes_bid": 0.48, "yes_ask": 0.50, "yes_won": 1},
                      {**base, "ticker": "U", "q": 0.30, "yes_bid": 0.40, "yes_ask": 0.42, "yes_won": 1},
                      {**base, "ticker": "V", "q": 0.50, "yes_bid": 0.47, "yes_ask": 0.49, "yes_won": 0}])
    b = s3.rule_3a(m)
    check("3a buys YES at the ask", b[0]["side"] == "yes" and math.isclose(b[0]["pnl"], 1 - 0.50 - 0.0175))
    check("3a buys NO at 1 - bid and loses", b[1]["side"] == "no" and math.isclose(b[1]["pnl"], -0.60 - 0.07 * 0.6 * 0.4))
    check("3a no bet inside the edge", len(b) == 2)
    m = pd.DataFrame([{**base, "decided": "no", "yes_bid": 0.03, "yes_ask": 0.20, "yes_won": 0},
                      {**base, "ticker": "U", "decided": "no", "yes_bid": 0.02, "yes_ask": 0.03, "yes_won": 0},
                      {**base, "ticker": "V", "decided": "yes", "yes_bid": 0.90, "yes_ask": 0.97, "yes_won": 1},
                      {**base, "ticker": "W", "decided": "yes", "yes_bid": 0.97, "yes_ask": 0.98, "yes_won": 1},
                      {**base, "ticker": "X", "decided": None, "yes_bid": 0.30, "yes_ask": 0.31, "yes_won": 1}])
    b = s3.rule_3b(m)
    check("3b sells a dead bracket at a 3c bid, no spread limit", b[0]["ticker"] == "T" and math.isclose(b[0]["cost"], 0.97))
    check("3b buys a won bracket at 97c", b[1]["ticker"] == "V" and b[1]["side"] == "yes" and math.isclose(b[1]["pnl"], 0.03 - 0.07 * 0.97 * 0.03))
    check("3b skips 2c bids, 98c asks and undecided", len(b) == 2)


# ---------------------------------------------------------------- part 2: made-up worlds
STATIONS = {"KNYC": "America/New_York", "KMDW": "America/Chicago", "KDEN": "America/Denver",
            "KPHX": "America/Phoenix", "KLAX": "America/Los_Angeles", "KSDF": "America/Kentucky/Louisville"}
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def true_dist(g: int, u: int) -> dict:
    rho = min(0.85, [0.55, 0.35, 0.15][s3.g_group(g)] * [0.6, 0.9, 1.1, 1.3][s3.u_group(u)])
    w = np.array([rho ** r for r in range(9)])
    return {r: float(p) for r, p in enumerate(w / w.sum())}


def gen_world(root: str, planted: bool, seed: int):
    rng = random.Random(seed)
    data = os.path.join(root, "data")
    os.makedirs(data, exist_ok=True)
    asos, nbm, cli, markets, candles = [], [], [], [], []
    day0, day1 = dt.date(2024, 1, 1), dt.date(2025, 12, 31)
    for st, tz in STATIONS.items():
        day = day0
        while day <= day1:
            doy = day.timetuple().tm_yday
            M = round(60 + 20 * math.sin(2 * math.pi * (doy - 105) / 365) + rng.gauss(0, 5))
            g = rng.choices([0, rng.choice([1, 2]), rng.choice([3, 4, 5])], [0.4, 0.35, 0.25])[0]
            u = rng.choices([rng.choice([-3, -2, -1, 0]), rng.choice([1, 2]), rng.choice([3, 4]), rng.choice([5, 6, 7])], [0.4, 0.3, 0.2, 0.1])[0]
            C, F = M - g, M + u
            dist = true_dist(g, u)
            R = rng.choices(list(dist), list(dist.values()))[0]
            H = M + R
            # readings each hour at :51 standard time; the last one at or before 14:55 local is C, the one before it M
            start = s3.climate_day_start(day, tz)
            cutoff = s3.snap_ts(day, tz) - s3.CUTOFF_S
            times = [start + k * 3600 + 51 * 60 for k in range(24)]
            k_last = max(k for k, t in enumerate(times) if t <= cutoff)
            for k, t in enumerate(times):
                if k < k_last - 1:
                    v = M - 1 - (k_last - 1 - k) // 2
                elif k == k_last - 1:
                    v = M
                elif k == k_last:
                    v = C
                elif k == k_last + 1:
                    v = H + 3          # a reading after the cutoff that must not count
                else:
                    v = M - 4
                c10 = round((v - 32) * 50 / 9)
                assert s3.c10_to_f(c10) == v
                asos.append([st, dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "", c10, 0])
            # forecast: a 12Z run with the day's max; a 13Z run without it
            nbm.append([st, f"{day} 12:00:00", f"{day + dt.timedelta(days=1)} 00:00:00", F, ""])
            nbm.append([st, f"{day} 13:00:00", f"{day + dt.timedelta(days=2)} 00:00:00", F + 30, ""])
            cli.append([st, day.isoformat(), H])
            if day.year == 2025:
                K = M + rng.randint(-5, 3)
                ev = f"KXHIGHT{st[1:]}-{day:%y}{MON[day.month - 1]}{day:%d}"
                brackets = [("less", "", K - 4, f"T{K - 4}")]
                brackets += [("between", lo, lo + 1, f"B{lo + 0.5}") for lo in (K - 4, K - 2, K, K + 2)]
                brackets += [("greater", K + 3, "", f"T{K + 3}")]
                snap = s3.snap_ts(day, tz)
                for stype, fl, cp, suffix in brackets:
                    tk = f"{ev}-{suffix}"
                    yes = s2.yes_wins_from_high(stype, fl if fl != "" else np.nan, cp if cp != "" else np.nan, H)
                    q = sum(p for r, p in dist.items() if s2.yes_wins_from_high(stype, fl if fl != "" else np.nan, cp if cp != "" else np.nan, M + r))
                    dec = s3.decided(stype, fl if fl != "" else np.nan, cp if cp != "" else np.nan, M)
                    bid, ask = max(0.0, round(q - 0.01, 2)), min(1.0, round(q + 0.01, 2))
                    if planted and dec is None and 0.15 <= q <= 0.85 and day.toordinal() % 3 == 0:
                        bid, ask = round(min(q + 0.10, 0.97), 2), round(min(q + 0.12, 0.99), 2)
                    if planted and dec == "no" and day.toordinal() % 2 == 0:
                        bid, ask = 0.05, 0.07
                    if planted and dec == "yes" and day.toordinal() % 2 == 0:
                        bid, ask = 0.91, 0.93
                    candles.append([tk, snap, bid, ask, "", 1])
                    candles.append([tk, snap - 3600, 0.5, 0.52, "", 1])     # the 14:00 candle must not be used
                    markets.append({"ticker": tk, "event_ticker": ev, "series": ev.split("-")[0], "station": st,
                                    "station_from": "rules_code", "place": "", "tz": tz, "event_date": day.isoformat(),
                                    "strike_type": stype, "floor_strike": fl, "cap_strike": cp, "open_time": "", "close_time": "",
                                    "result": "yes" if yes else "no", "source": "historical", "volume": 1,
                                    "market_type": "binary", "settle_source": "nws"})
            day += dt.timedelta(days=1)

    def wgz(name, header, rows):
        with gzip.open(os.path.join(data, name), "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
    wgz("asos_temps.csv.gz", ["station", "valid", "tmpf", "tc10", "speci"], asos)
    wgz("nbm_txn.csv.gz", ["station", "runtime", "ftime", "txn", "xnd"], nbm)
    wgz("cli_high.csv.gz", ["station", "date", "high"], cli)
    wgz("candles15.csv.gz", ["ticker", "end_ts", "yes_bid", "yes_ask", "price_close", "volume"], candles)
    with open(os.path.join(data, "markets.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(markets[0].keys()))
        w.writeheader()
        w.writerows(markets)


def run_world(planted: bool, seed: int):
    root = tempfile.mkdtemp(prefix="s3world_")
    gen_world(root, planted, seed)
    data, out = os.path.join(root, "data"), os.path.join(root, "out")
    s3.DATA = s2.DATA = data
    s3.OUT = s2.OUT = out
    s3.main()
    res = json.load(open(os.path.join(out, "study3_result.json")))
    v = subprocess.run([sys.executable, os.path.join(HERE, "study3_verify.py"), "--data", data, "--out", out],
                       capture_output=True, text=True)
    print(v.stdout.strip().splitlines()[-3:] if v.stdout else v.stderr[-500:])
    return res, v.returncode == 0


def worlds():
    res, same = run_world(False, 11)
    a, b = res["rules"]["3a"], res["rules"]["3b"]
    check("fair world: rebuild matches", same)
    check("fair world: 3a fails", a["verdict"] == "FAIL")
    check("fair world: 3a loses money if it bets", a["bets"] == 0 or a["mean_per_contract"] < 0)
    check("fair world: 3b finds nothing", b["bets"] == 0 and b["verdict"] == "FAIL")
    check("fair world: no reading after 14:55 used (no decided bracket ever settles against M)",
          res["decided_at_15h"]["settled_against_readings"] == 0)
    res, same = run_world(True, 12)
    a, b = res["rules"]["3a"], res["rules"]["3b"]
    check("planted world: rebuild matches", same)
    check("planted world: 3a finds the overpriced brackets", a["verdict"] == "PASS" and a["mean_per_contract"] > 0.03)
    check("planted world: 3b finds the stale prices", b["verdict"] == "PASS" and b["win_rate"] == 1.0)
    print("planted 3a:", {k: v for k, v in a.items() if k in ("bets", "mean_per_contract", "t_daily")},
          "planted 3b:", {k: v for k, v in b.items() if k in ("bets", "mean_per_contract", "t_daily")})


if __name__ == "__main__":
    hand_cases()
    worlds()
    print(f"{N - len(FAILS)} of {N} checks passed")
    print("ALL OK" if not FAILS else f"FAILED: {FAILS}")
    sys.exit(1 if FAILS else 0)
