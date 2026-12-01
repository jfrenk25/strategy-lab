"""Checks for Study 2 on made-up data only (run before the real run).

  python predict/weather/study2_check.py
"""
from __future__ import annotations

import datetime as dt
import math
import os
import random
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study2 as s2  # noqa: E402

ok = True


def check(name, cond, detail=""):
    global ok
    print(("OK   " if cond else "FAIL ") + name + (f"  ({detail})" if detail else ""))
    ok = ok and bool(cond)


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


# 1. strike types and their chances (centre 60, width 2)
c, w = 60.0, 2.0
check("less cap 57 = P(high <= 56)", abs(s2.bracket_prob("less", None, 57, c, w) - phi((56.5 - 60) / 2)) < 1e-12)
check("between 59-60", abs(s2.bracket_prob("between", 59, 60, c, w) - (phi(0.25) - phi(-0.75))) < 1e-12)
check("greater floor 64 = P(high >= 65)", abs(s2.bracket_prob("greater", 64, None, c, w) - (1 - phi(2.25))) < 1e-12)
part = s2.bracket_prob("less", None, 57, c, w) + sum(s2.bracket_prob("between", a, a + 1, c, w) for a in (57, 59, 61, 63)) + s2.bracket_prob("greater", 64, None, c, w)
check("six brackets of one event sum to 1", abs(part - 1) < 1e-12, f"{part:.12f}")
for st, fl, cp in (("less", None, 57), ("between", 57, 58), ("greater", 64, None)):
    hits = {h: s2.yes_wins_from_high(st, fl, cp, h) for h in (56, 57, 58, 64, 65)}
    exp = {"less": {56: True, 57: False, 58: False, 64: False, 65: False},
           "between": {56: False, 57: True, 58: True, 64: False, 65: False},
           "greater": {56: False, 57: False, 58: False, 64: False, 65: True}}[st]
    check(f"settlement wording {st}", hits == exp)

# 2. fee
check("taker fee at 50c = 1.75c", abs(s2.taker_fee(0.5) - 0.0175) < 1e-12)
check("taker fee at 95c", abs(s2.taker_fee(0.95) - 0.07 * 0.95 * 0.05) < 1e-12)

# 3. run choice (latest run issued at or before 10:00 local minus 2 h)
def ts(y, m, d, h):
    return int(dt.datetime(y, m, d, h, tzinfo=dt.timezone.utc).timestamp())

idx = {("KNYC", ts(2025, 1, 16, 0)): (np.array([ts(2025, 1, 15, 7), ts(2025, 1, 15, 13), ts(2025, 1, 15, 19)]), np.array([40.0, 41.0, 42.0])),
       ("KNYC", ts(2025, 7, 16, 0)): (np.array([ts(2025, 7, 15, 7), ts(2025, 7, 15, 13)]), np.array([90.0, 91.0])),
       ("KNYC", ts(2026, 7, 16, 0)): (np.array([ts(2026, 7, 15, 6), ts(2026, 7, 15, 12), ts(2026, 7, 15, 18)]), np.array([80.0, 81.0, 82.0])),
       ("KLAX", ts(2025, 7, 16, 0)): (np.array([ts(2025, 7, 15, 13), ts(2025, 7, 15, 19)]), np.array([75.0, 76.0]))}
f, run = s2.forecast_for(idx, "KNYC", dt.date(2025, 1, 15), "America/New_York")
check("winter NYC: 10 EST = 15Z, cutoff 13Z, uses the 13Z run", f == 41.0)
f, run = s2.forecast_for(idx, "KNYC", dt.date(2025, 7, 15), "America/New_York")
check("summer NYC old schedule: 10 EDT = 14Z, cutoff 12Z, uses 07Z", f == 90.0)
f, run = s2.forecast_for(idx, "KNYC", dt.date(2026, 7, 15), "America/New_York")
check("summer NYC new schedule: uses 12Z (issued exactly at the cutoff)", f == 81.0)
f, run = s2.forecast_for(idx, "KLAX", dt.date(2025, 7, 15), "America/Los_Angeles")
check("summer LA: 10 PDT = 17Z, cutoff 15Z, uses 13Z", f == 75.0)
f, run = s2.forecast_for(idx, "KNYC", dt.date(2025, 3, 1), "America/New_York")
check("no run for that day -> left out", f is None)

# 4. error window: D-365..D-1, at least 120 pairs
days = [dt.date(2024, 1, 1) + dt.timedelta(days=i) for i in range(500)]
rng = np.random.default_rng(3)
daily = pd.DataFrame({"station": "KNYC", "date": days, "f": 60.0, "run": 0})
cli = pd.DataFrame({"station": "KNYC", "date": days, "high": 60.0 + rng.normal(1.5, 2.0, len(days)).round()})
cli.loc[cli.index % 7 == 0, "high"] = np.nan          # some missing climate days
st = s2.error_stats(daily, cli)
D = dt.date(2025, 3, 10)
row = st[(st["date"] == D)].iloc[0]
win = cli[(cli["date"] >= D - dt.timedelta(days=365)) & (cli["date"] <= D - dt.timedelta(days=1))]["high"].dropna() - 60.0
check("bias over D-365..D-1", abs(row["bias"] - win.mean()) < 1e-9, f"{row['bias']:.3f} vs {win.mean():.3f}")
check("spread over D-365..D-1 (sample sd)", abs(row["spread"] - win.std(ddof=1)) < 1e-9)
check("event day itself not used", int(row["pairs"]) == len(win))
early = st[st["date"] == dt.date(2024, 3, 1)].iloc[0]
check("fewer than 120 past pairs -> no stats", math.isnan(early["bias"]), f"pairs {early['pairs']}")

# 5. rules on hand-built markets
snap, noon = 1000, 8200
def mk(**kw):
    base = dict(ticker="T", city="KNYC", event_date=dt.date(2025, 5, 1), snap=snap, noon=noon, yes_won=1)
    base.update(kw)
    return base

tr = pd.DataFrame([
    {"ticker": "M1", "ts": snap + 10, "side": "no", "yes_price": 0.31, "no_price": 0.69},
    {"ticker": "M1", "ts": snap + 20, "side": "no", "yes_price": 0.30, "no_price": 0.70},
    {"ticker": "M1", "ts": snap + 30, "side": "yes", "yes_price": 0.25, "no_price": 0.75},
    {"ticker": "M2", "ts": snap + 30, "side": "no", "yes_price": 0.29, "no_price": 0.71},
    {"ticker": "M3", "ts": noon, "side": "no", "yes_price": 0.10, "no_price": 0.90},
    {"ticker": "M3", "ts": snap - 1, "side": "no", "yes_price": 0.10, "no_price": 0.90},
    {"ticker": "M4", "ts": snap, "side": "yes", "yes_price": 0.61, "no_price": 0.39},
    {"ticker": "M5", "ts": snap + 5, "side": "no", "yes_price": 0.61, "no_price": 0.39},
])
cases = pd.DataFrame([
    mk(ticker="M1", q=0.35, yes_bid=0.33, yes_ask=0.36, yes_won=1),   # YES bid 0.30: trades at .31/.30 not through, .25 wrong side
    mk(ticker="M2", q=0.35, yes_bid=0.33, yes_ask=0.36, yes_won=0),   # YES bid 0.30: .29 by a seller -> fill
    mk(ticker="M3", q=0.35, yes_bid=0.33, yes_ask=0.36, yes_won=1),   # trades only outside the window
    mk(ticker="M4", q=0.55, yes_bid=0.57, yes_ask=0.60, yes_won=0),   # NO bid 0.40: NO price .39 by a YES buyer -> fill
    mk(ticker="M5", q=0.55, yes_bid=0.57, yes_ask=0.60, yes_won=0),   # NO price .39 but taker sold YES side 'no' -> no NO fill
    mk(ticker="A1", q=0.60, yes_bid=0.48, yes_ask=0.50, yes_won=1),   # 2a YES: .60-.50-.0175 = .0825
    mk(ticker="A2", q=0.40, yes_bid=0.50, yes_ask=0.52, yes_won=0),   # 2a NO at .50
    mk(ticker="A3", q=0.55, yes_bid=0.50, yes_ask=0.52, yes_won=1),   # no 2a bet
    mk(ticker="D1", q=0.01, yes_bid=0.05, yes_ask=0.07, yes_won=0),   # 2c: NO at .95
    mk(ticker="D2", q=0.03, yes_bid=0.05, yes_ask=0.07, yes_won=0),   # q too high for 2c
    mk(ticker="D3", q=0.01, yes_bid=0.01, yes_ask=0.03, yes_won=0),   # NO cost .99 > .98
])
b = s2.apply_rules(cases, tr)
def has(t, rule, side=None):
    s = b[(b["ticker"] == t) & (b["rule"] == rule)]
    return len(s) > 0 if side is None else (s["side"] == side).any()
check("2b YES bid: prints at or above the bid do not fill; wrong-side print does not fill", not has("M1", "2b", "yes"))
check("2b YES bid fills on a seller's print below it", has("M2", "2b", "yes"))
check("2b ignores trades at noon and before 10:00", not has("M3", "2b"))
check("2b NO bid fills on a YES buyer's print through it", has("M4", "2b", "no"))
check("2b NO bid ignores a YES seller's print", not has("M5", "2b", "no"))
r = b[(b["ticker"] == "M2") & (b["rule"] == "2b")].iloc[0]
check("2b YES fill price 0.30, lost", abs(r["cost"] - 0.30) < 1e-12 and abs(r["pnl"] + 0.30) < 1e-12)
check("2a YES taken", has("A1", "2a", "yes"))
r = b[(b["ticker"] == "A1") & (b["rule"] == "2a")].iloc[0]
check("2a YES profit = 1 - .50 - fee", abs(r["pnl"] - (1 - 0.5 - 0.0175)) < 1e-12)
check("2a NO taken", has("A2", "2a", "no"))
check("2a no edge -> no bet", not has("A3", "2a"))
check("2c dead bracket NO taken", has("D1", "2c", "no"))
check("2c needs q <= 0.02", not has("D2", "2c"))
check("2c needs NO cost <= 0.98", not has("D3", "2c"))

# 6. dry runs on made-up markets
def synth(n_days=400, cities=("KNYC", "KMDW", "KMIA", "KAUS"), shift=0.0, noise=0.08, seed=7):
    rnd = np.random.default_rng(seed)
    rows, trades = [], []
    start = dt.date(2025, 1, 1)
    for d in range(n_days):
        day = start + dt.timedelta(days=d)
        for city in cities:
            for k in range(6):
                p = float(rnd.uniform(0.03, 0.97))
                mid = min(max(p + shift, 0.02), 0.98)
                q = min(max(p + rnd.normal(0, noise), 0.001), 0.999)
                won = int(rnd.random() < p)
                t = f"{city}-{day}-{k}"
                rows.append(dict(ticker=t, city=city, event_date=day, snap=snap, noon=noon, q=q,
                                 yes_bid=round(mid - 0.01, 2), yes_ask=round(mid + 0.01, 2), yes_won=won))
                for _ in range(rnd.integers(0, 6)):
                    px = round(float(np.clip(mid + rnd.normal(0, 0.05), 0.01, 0.99)), 2)
                    trades.append(dict(ticker=t, ts=snap + int(rnd.integers(0, 7000)), side=("yes" if rnd.random() < 0.5 else "no"), yes_price=px, no_price=round(1 - px, 2)))
    return pd.DataFrame(rows), pd.DataFrame(trades)

m0, t0 = synth()
b0 = s2.apply_rules(m0, t0)
v = {r: s2.verdict(r, b0[b0["rule"] == r]) for r in ("2a", "2b", "2c")}
check("fair prices: 2a loses (about the fee and half the spread)", v["2a"]["bets"] > 300 and v["2a"]["mean_per_contract"] < 0,
      f"bets {v['2a']['bets']} mean {v['2a']['mean_per_contract']:.4f}")
check("fair prices: nothing passes", all(x["verdict"] == "FAIL" for x in v.values()), str({k: x['verdict'] for k, x in v.items()}))
m1, t1 = synth(shift=-0.10, noise=0.02, seed=11)
b1 = s2.apply_rules(m1, t1)
v1 = s2.verdict("2a", b1[b1["rule"] == "2a"])
check("planted mispricing (YES 10c cheap): 2a finds it and passes", v1["verdict"] == "PASS" and v1["mean_per_contract"] > 0.03,
      f"bets {v1['bets']} mean {v1['mean_per_contract']:.4f} t {v1['t_daily']:.1f}")

print("\nALL OK" if ok else "\nSOME CHECKS FAILED")
sys.exit(0 if ok else 1)
