"""Study 5a checks on made-up data, run before the real run.

  python predict/crypto/study5_check.py

Part 1: hand-built cases (range strikes read from tickers, q for a bracket and each tail, the rule).
Part 2: two made-up worlds of range markets, with blank strikes on winners, run through
        study5.main() and study5_verify.py: fair prices (nothing passes) and planted overpricing (passes).
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd
from scipy.stats import t as student_t

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import study4 as s4  # noqa: E402
import study5 as s5  # noqa: E402

FAILS = []
N = 0


def check(name, cond):
    global N
    N += 1
    if not cond:
        FAILS.append(name)
        print("FAIL", name)


def hand_cases():
    e = "KXBTC-25FEB0217"
    rows = [{"ticker": f"{e}-T95749.99", "event_ticker": e, "strike_type": "less", "floor_strike": np.nan, "cap_strike": 95749.99},
            {"ticker": f"{e}-B96000", "event_ticker": e, "strike_type": "between", "floor_strike": 95750.0, "cap_strike": 96249.99},
            {"ticker": f"{e}-B96500", "event_ticker": e, "strike_type": np.nan, "floor_strike": np.nan, "cap_strike": np.nan},
            {"ticker": f"{e}-B97000", "event_ticker": e, "strike_type": "between", "floor_strike": 96750.0, "cap_strike": 97249.99},
            {"ticker": f"{e}-T97249.99", "event_ticker": e, "strike_type": np.nan, "floor_strike": np.nan, "cap_strike": np.nan},
            {"ticker": f"{e}-T95749.98", "event_ticker": e, "strike_type": np.nan, "floor_strike": np.nan, "cap_strike": np.nan}]
    f, n = s5.fill_range_strikes(pd.DataFrame(rows))
    check("three blanks filled", n == 3)
    check("bracket from its centre and the event width", f.loc[2, "strike_type"] == "between" and math.isclose(f.loc[2, "floor_strike"], 96250.0)
          and math.isclose(f.loc[2, "cap_strike"], 96749.99))
    check("top tail", f.loc[4, "strike_type"] == "greater" and math.isclose(f.loc[4, "floor_strike"], 97249.99))
    check("bottom tail", f.loc[5, "strike_type"] == "less" and math.isclose(f.loc[5, "cap_strike"], 95749.98))
    check("strikes with fields untouched", f.loc[1, "floor_strike"] == 95750.0 and f.loc[0, "strike_type"] == "less")
    try:
        s5.fill_range_strikes(pd.DataFrame([{"ticker": "KXBTC-25FEB0217-X1", "event_ticker": "KXBTC-25FEB0217", "strike_type": np.nan,
                                             "floor_strike": np.nan, "cap_strike": np.nan}]))
        check("unreadable ticker refused", False)
    except ValueError:
        check("unreadable ticker refused", True)

    z = np.array([-1.0, 0.0, 0.5, 1.0, 2.0])
    S, v = 100.0, 0.5
    check("q bracket includes both ends", math.isclose(s4.chance("between", S, S * math.exp(0.5), S, v, z), 3 / 5))
    check("q bottom tail", math.isclose(s4.chance("less", None, S, S, v, z), 1 / 5))
    check("q top tail", math.isclose(s4.chance("greater", S * math.exp(0.5), None, S, v, z), 1 / 5))

    base = {"coin": "BTC", "event_date": dt.date(2025, 6, 1), "yes_won": 0}
    m = pd.DataFrame([{**base, "ticker": "A", "q": 0.01, "yes_bid": 0.04, "yes_ask": 0.30},
                      {**base, "ticker": "B", "q": 0.021, "yes_bid": 0.04, "yes_ask": 0.05},
                      {**base, "ticker": "C", "q": 0.0, "yes_bid": 0.01, "yes_ask": 0.02},
                      {**base, "ticker": "D", "q": 0.0, "yes_bid": 0.10, "yes_ask": 0.11, "yes_won": 1}])
    b = s5.rule_5a(m)
    check("5a takes q <= 2% at 90-98c NO, no spread limit", [x["ticker"] for x in b] == ["A", "D"])
    check("5a profit and loss", math.isclose(b[0]["pnl"], 0.04 - 0.07 * 0.96 * 0.04) and math.isclose(b[1]["pnl"], -0.90 - 0.07 * 0.9 * 0.1)
          and b[0]["rule"] == "5a")


MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
SCALE, DOF = 0.8 * math.sqrt(5 / 8760), 4      # 5-hour moves in units of annual DVOL, like the real data


def gen_world(root: str, planted: bool, seed: int):
    rng = np.random.default_rng(seed)
    d5, d4 = os.path.join(root, "data5"), os.path.join(root, "data")
    os.makedirs(d5, exist_ok=True)
    os.makedirs(d4, exist_ok=True)
    spot, dvol, markets, candles = [], [], [], []
    F = lambda x: float(student_t.cdf(x / SCALE, DOF))  # noqa: E731
    for coin, p0, w in (("BTC", 60000.0, 500.0), ("ETH", 3000.0, 25.0)):
        price, day = p0, dt.date(2024, 1, 1)
        while day <= dt.date(2025, 12, 31):
            price *= math.exp(rng.normal(0, 0.03))
            v = float(rng.uniform(0.4, 0.8))
            s12 = round(price, 2)
            p17 = s12 * math.exp(v * float(rng.standard_t(DOF) * SCALE))
            t12, t17 = s4.ny_ts(day, 12), s4.ny_ts(day, 17)
            spot += [[coin, t12 - 3600, s12], [coin, t17 - 3600, p17], [coin, t12, s12 * 1.3]]
            dvol += [[coin, t12 - 3600, v * 100], [coin, t12, 999.0]]
            if day.year == 2025:
                series = "KXBTC" if coin == "BTC" else "KXETH"
                ev = f"{series}-{day:%y}{MON[day.month - 1]}{day:%d}17"
                c0 = round(s12 / w) * w
                cs = [c0 + k * w for k in range(-12, 13)]
                specs = [("less", None, round(cs[0] - w / 2 - 0.01, 2), f"T{cs[0] - w / 2 - 0.01:.2f}")]
                specs += [("between", c - w / 2, round(c + w / 2 - 0.01, 2), f"B{c:g}") for c in cs]
                specs += [("greater", round(cs[-1] + w / 2 - 0.01, 2), None, f"T{cs[-1] + w / 2 - 0.01:.2f}")]
                blank_day = dt.date(2025, 1, 17) <= day <= dt.date(2025, 2, 9)
                for st, lo, hi, suffix in specs:
                    zl = math.log(lo / s12) / v if lo else None
                    zh = math.log(hi / s12) / v if hi else None
                    if st == "between":
                        q, yes = F(zh) - F(zl), lo <= p17 <= hi
                    elif st == "less":
                        q, yes = F(zh), p17 < hi
                    else:
                        q, yes = 1 - F(zl), p17 > lo
                    bid, ask = max(0.0, round(q - 0.01, 2)), min(1.0, round(q + 0.01, 2))
                    if planted and q < 0.005 and day.toordinal() % 2 == 0:
                        bid, ask = 0.05, 0.08
                    tk = f"{ev}-{suffix}"
                    candles += [[tk, t12, bid, ask, "", 1], [tk, t12 - 3600, 0.5, 0.52, "", 1]]
                    blank = blank_day and yes
                    markets.append({"ticker": tk, "event_ticker": ev, "series": series, "coin": coin, "event_date": day.isoformat(),
                                    "strike_type": "" if blank else st, "floor_strike": "" if blank or lo is None else lo,
                                    "cap_strike": "" if blank or hi is None else hi, "open_time": "", "close_time": "",
                                    "result": "yes" if yes else "no", "source": "historical", "volume": 1, "market_type": "binary"})
            day += dt.timedelta(days=1)

    def wgz(folder, name, header, rows_):
        with gzip.open(os.path.join(folder, name), "wt", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(header)
            wr.writerows(rows_)
    wgz(d4, "spot.csv.gz", ["coin", "ts", "close"], spot)
    wgz(d4, "dvol.csv.gz", ["coin", "ts", "close"], dvol)
    wgz(d5, "candles12.csv.gz", ["ticker", "end_ts", "yes_bid", "yes_ask", "price_close", "volume"], candles)
    with open(os.path.join(d5, "markets.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(markets[0].keys()))
        wr.writeheader()
        wr.writerows(markets)


def run_world(planted: bool, seed: int):
    root = tempfile.mkdtemp(prefix="s5world_")
    gen_world(root, planted, seed)
    s5.DATA5, s5.DATA, s5.OUT = os.path.join(root, "data5"), os.path.join(root, "data"), os.path.join(root, "out")
    s5.main()
    res = json.load(open(os.path.join(s5.OUT, "study5a_result.json")))
    v = subprocess.run([sys.executable, os.path.join(HERE, "study5_verify.py"), "--data5", s5.DATA5, "--data", s5.DATA, "--out", s5.OUT],
                       capture_output=True, text=True)
    print(v.stdout.strip().splitlines()[-3:] if v.stdout else v.stderr[-800:])
    return res, v.returncode == 0


def worlds():
    res, same = run_world(False, 31)
    r = res["rule"]
    check("fair world: rebuild matches", same)
    check("fair world: 5a fails", r["verdict"] == "FAIL")
    check("fair world: blank winners were filled", res["funnel"]["strikes_read_from_ticker"] > 0)
    res, same = run_world(True, 32)
    r = res["rule"]
    check("planted world: rebuild matches", same)
    check("planted world: 5a finds the overpriced far brackets", r["verdict"] == "PASS" and r["mean_per_contract"] > 0.02)
    print("planted 5a:", {k: r[k] for k in ("bets", "mean_per_contract", "t_daily")}, "filled:", res["funnel"]["strikes_read_from_ticker"])


if __name__ == "__main__":
    hand_cases()
    worlds()
    print(f"{N - len(FAILS)} of {N} checks passed")
    print("ALL OK" if not FAILS else f"FAILED: {FAILS}")
    sys.exit(1 if FAILS else 0)
