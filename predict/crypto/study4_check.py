"""Study 4 checks on made-up data, run before the real run.

  python predict/crypto/study4_check.py

Part 1: hand-built cases (hours in winter and summer, bars, z, the window, q, fee, both rules).
Part 2: two made-up worlds run through study4.main() and study4_verify.py:
        fair prices (nothing should pass) and planted mispricing (4a and 4b should pass).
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

s2 = s4.s2
FAILS = []
N = 0


def check(name, cond):
    global N
    N += 1
    if not cond:
        FAILS.append(name)
        print("FAIL", name)


def utc(y, mo, d, h):
    return int(dt.datetime(y, mo, d, h, tzinfo=dt.timezone.utc).timestamp())


# ---------------------------------------------------------------- part 1: hand cases
def hand_cases():
    check("12:00 ET in summer is 16Z", s4.ny_ts(dt.date(2025, 7, 15), 12) == utc(2025, 7, 15, 16))
    check("12:00 ET in winter is 17Z", s4.ny_ts(dt.date(2025, 1, 15), 12) == utc(2025, 1, 15, 17))
    check("17:00 ET in summer is 21Z", s4.ny_ts(dt.date(2025, 7, 15), 17) == utc(2025, 7, 15, 21))
    check("17:00 ET on the day DST ends is 22Z", s4.ny_ts(dt.date(2025, 11, 2), 17) == utc(2025, 11, 2, 22))
    series = {"BTC": {utc(2025, 7, 15, 15): 100.0, utc(2025, 7, 15, 16): 999.0}}
    check("bar ending at 12:00 ET is the one starting 11:00 ET", s4.bar_ending(series, "BTC", s4.ny_ts(dt.date(2025, 7, 15), 12)) == 100.0)
    check("missing bar", s4.bar_ending(series, "ETH", 0) is None)

    day = dt.date(2025, 7, 15)
    spot = {"BTC": {s4.ny_ts(day, 12) - 3600: 100.0, s4.ny_ts(day, 17) - 3600: 110.0}}
    dvol = {"BTC": {s4.ny_ts(day, 12) - 3600: 50.0}}
    d = s4.daily_inputs(spot, dvol, ["BTC"], day, day)
    check("z = ln(P17/S12) / v", math.isclose(d["z"].iloc[0], math.log(1.1) / 0.5) and d["S"].iloc[0] == 100.0 and d["v"].iloc[0] == 0.5)
    d0 = s4.daily_inputs(spot, {"BTC": {}}, ["BTC"], day, day)
    check("no DVOL, no z", d0["z"].isna().iloc[0] and d0["v"].isna().iloc[0])

    D = dt.date(2025, 6, 1)
    daily = pd.DataFrame([{"coin": "BTC", "date": D - dt.timedelta(days=b), "z": z} for b, z in
                          ((0, 9.0), (1, 1.0), (365, 2.0), (366, 7.0), (5, None))] + [{"coin": "ETH", "date": D - dt.timedelta(days=3), "z": 4.0}])
    check("window D-365..D-1, same coin, blanks skipped", sorted(s4.past_moves(daily, "BTC", D)) == [1.0, 2.0])

    z = np.array([-1.0, 0.0, 1.0, 2.0])
    check("q greater", math.isclose(s4.chance("greater", 100 * math.exp(0.25), None, 100.0, 0.5, z), 0.5))
    check("q greater is strict at the boundary", math.isclose(s4.chance("greater", 100 * math.exp(0.5), None, 100.0, 0.5, z), 0.25))
    check("q less", math.isclose(s4.chance("less", None, 100.0, 100.0, 0.5, z), 0.25))
    check("q between", math.isclose(s4.chance("between", 100.0, 100 * math.exp(0.5), 100.0, 0.5, z), 0.5))
    check("fee", math.isclose(s2.taker_fee(0.5), 0.0175))
    mm = pd.DataFrame([{"ticker": "KXBTCD-25FEB0217-T96499.99", "strike_type": np.nan, "floor_strike": np.nan, "cap_strike": np.nan},
                       {"ticker": "KXBTCD-25FEB0217-T96749.99", "strike_type": "greater", "floor_strike": 96749.99, "cap_strike": np.nan}])
    f, n = s4.fill_missing_strikes(mm)
    check("blank strike read from the ticker", n == 1 and f["strike_type"].tolist() == ["greater", "greater"]
          and math.isclose(f["floor_strike"].iloc[0], 96499.99) and math.isclose(f["floor_strike"].iloc[1], 96749.99))
    try:
        s4.fill_missing_strikes(pd.DataFrame([{"ticker": "KXBTC-25FEB0217-B96500", "strike_type": np.nan, "floor_strike": np.nan, "cap_strike": np.nan}]))
        check("a ticker without a strike is refused", False)
    except ValueError:
        check("a ticker without a strike is refused", True)

    base = {"coin": "BTC", "event_date": D, "yes_won": 1}
    m = pd.DataFrame([{**base, "ticker": "A", "q": 0.60, "yes_bid": 0.48, "yes_ask": 0.50},
                      {**base, "ticker": "B", "q": 0.30, "yes_bid": 0.40, "yes_ask": 0.42},
                      {**base, "ticker": "C", "q": 0.80, "yes_bid": 0.40, "yes_ask": 0.55},     # spread 15c: no 4a bet
                      {**base, "ticker": "D", "q": 0.50, "yes_bid": 0.47, "yes_ask": 0.49}])
    b = s4.rule_4a(m)
    check("4a YES at the ask", b[0]["ticker"] == "A" and b[0]["side"] == "yes" and math.isclose(b[0]["pnl"], 1 - 0.50 - 0.0175))
    check("4a NO at 1 - bid, loses", b[1]["ticker"] == "B" and b[1]["side"] == "no" and math.isclose(b[1]["pnl"], -0.60 - 0.07 * 0.6 * 0.4))
    check("4a skips wide spreads and small edges", len(b) == 2)
    m = pd.DataFrame([{**base, "ticker": "E", "q": 0.01, "yes_bid": 0.05, "yes_ask": 0.40, "yes_won": 0},
                      {**base, "ticker": "F", "q": 0.02, "yes_bid": 0.02, "yes_ask": 0.03, "yes_won": 0},
                      {**base, "ticker": "G", "q": 0.03, "yes_bid": 0.05, "yes_ask": 0.06, "yes_won": 0},
                      {**base, "ticker": "H", "q": 0.00, "yes_bid": 0.01, "yes_ask": 0.02, "yes_won": 0},
                      {**base, "ticker": "I", "q": 0.00, "yes_bid": 0.12, "yes_ask": 0.13, "yes_won": 1}])
    b = s4.rule_4b(m)
    check("4b sells far strikes at 90-98c, no spread limit", [x["ticker"] for x in b] == ["E", "F"])
    check("4b profit", math.isclose(b[0]["pnl"], 0.05 - 0.07 * 0.95 * 0.05) and math.isclose(b[1]["cost"], 0.98))


# ---------------------------------------------------------------- part 2: made-up worlds
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
SCALE, DOF = 0.8, 4


def gen_world(root: str, planted: bool, seed: int):
    rng = np.random.default_rng(seed)
    data = os.path.join(root, "data")
    os.makedirs(data, exist_ok=True)
    spot, dvol, markets, candles = [], [], [], []
    for coin, p0 in (("BTC", 60000.0), ("ETH", 3000.0)):
        price = p0
        day = dt.date(2024, 1, 1)
        while day <= dt.date(2025, 12, 31):
            price *= math.exp(rng.normal(0, 0.03))
            v = float(rng.uniform(0.4, 0.8))
            ztrue = float(rng.standard_t(DOF) * SCALE)
            s12 = round(price, 2)
            p17 = s12 * math.exp(v * ztrue)
            t12, t17 = s4.ny_ts(day, 12), s4.ny_ts(day, 17)
            spot += [[coin, t12 - 3600, s12], [coin, t17 - 3600, p17], [coin, t12, s12 * 1.2]]      # the 13:00 bar must not be used
            dvol += [[coin, t12 - 3600, v * 100], [coin, t12, 999.0]]
            if day.year == 2025:
                series = "KXBTCD" if coin == "BTC" else "KXETHD"
                ev = f"{series}-{day:%y}{MON[day.month - 1]}{day:%d}17"
                for x in np.arange(-3.0, 3.01, 0.25):
                    K = round(s12 * math.exp(v * x), 2)
                    q = float(student_t.sf(math.log(K / s12) / v / SCALE, DOF))
                    bid, ask = max(0.0, round(q - 0.01, 2)), min(1.0, round(q + 0.01, 2))
                    if planted and abs(x) <= 1.0 and day.toordinal() % 3 == 0:
                        bid, ask = round(min(q + 0.10, 0.97), 2), round(min(q + 0.12, 0.99), 2)
                    if planted and x >= 2.75 and day.toordinal() % 2 == 0:
                        bid, ask = 0.05, 0.08
                    tk = f"{ev}-T{K:.2f}"
                    candles += [[tk, t12, bid, ask, "", 1], [tk, t12 - 3600, 0.5, 0.52, "", 1]]   # the 11:00 candle must not be used
                    markets.append({"ticker": tk, "event_ticker": ev, "series": series, "coin": coin, "event_date": day.isoformat(),
                                    "strike_type": "greater", "floor_strike": K, "cap_strike": "", "open_time": "", "close_time": "",
                                    "result": "yes" if p17 > K else "no", "source": "historical", "volume": 1, "market_type": "binary"})
            day += dt.timedelta(days=1)

    def wgz(name, header, rows_):
        with gzip.open(os.path.join(data, name), "wt", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows_)
    wgz("spot.csv.gz", ["coin", "ts", "close"], spot)
    wgz("dvol.csv.gz", ["coin", "ts", "close"], dvol)
    wgz("candles12.csv.gz", ["ticker", "end_ts", "yes_bid", "yes_ask", "price_close", "volume"], candles)
    with open(os.path.join(data, "markets.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(markets[0].keys()))
        w.writeheader()
        w.writerows(markets)


def run_world(planted: bool, seed: int):
    root = tempfile.mkdtemp(prefix="s4world_")
    gen_world(root, planted, seed)
    data, out = os.path.join(root, "data"), os.path.join(root, "out")
    s4.DATA, s4.OUT = data, out
    s4.main()
    res = json.load(open(os.path.join(out, "study4_result.json")))
    v = subprocess.run([sys.executable, os.path.join(HERE, "study4_verify.py"), "--data", data, "--out", out], capture_output=True, text=True)
    print(v.stdout.strip().splitlines()[-3:] if v.stdout else v.stderr[-500:])
    return res, v.returncode == 0


def worlds():
    res, same = run_world(False, 21)
    a, b = res["rules"]["4a"], res["rules"]["4b"]
    check("fair world: rebuild matches", same)
    check("fair world: 4a fails and loses if it bets", a["verdict"] == "FAIL" and (a["bets"] == 0 or a["mean_per_contract"] < 0))
    check("fair world: 4b fails", b["verdict"] == "FAIL")
    check("fair world: every market kept has 300+ past days", res["funnel"]["with_300_past_days"] == res["funnel"]["with_price_and_dvol"])
    res, same = run_world(True, 22)
    a, b = res["rules"]["4a"], res["rules"]["4b"]
    check("planted world: rebuild matches", same)
    check("planted world: 4a finds the mispricing", a["verdict"] == "PASS" and a["mean_per_contract"] > 0.03)
    check("planted world: 4b finds the overpriced far strikes", b["verdict"] == "PASS" and b["mean_per_contract"] > 0)
    print("planted 4a:", {k: a[k] for k in ("bets", "mean_per_contract", "t_daily")}, "planted 4b:", {k: b[k] for k in ("bets", "mean_per_contract", "t_daily")})


if __name__ == "__main__":
    hand_cases()
    worlds()
    print(f"{N - len(FAILS)} of {N} checks passed")
    print("ALL OK" if not FAILS else f"FAILED: {FAILS}")
    sys.exit(1 if FAILS else 0)
