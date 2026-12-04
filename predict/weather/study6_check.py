"""Checks for Study 6 on made-up data only (no file in predict/weather/data is read).

  python predict/weather/study6_check.py

Hand-built cases for every piece of the rules, then two simulated worlds:
a fair one (the market knows the truth, the model is noisier) where nothing should pass,
and a planted one (the model knows the truth, the market is stale) where rule 6a should pass.
"""
from __future__ import annotations

import datetime as dt
import math
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study2 as s2  # noqa: E402
import study6 as s6  # noqa: E402

N = 0


def ok(cond, what):
    global N
    if not cond:
        raise AssertionError(what)
    N += 1


def utc(y, mo, d, h=0, mi=0):
    return int(dt.datetime(y, mo, d, h, mi, tzinfo=dt.timezone.utc).timestamp())


NY, PHX, CHI = "America/New_York", "America/Phoenix", "America/Chicago"


# ---------------------------------------------------------------- times
def check_times():
    ok(s6.snap_ts(dt.date(2025, 7, 15), NY, 9) == utc(2025, 7, 15, 13), "9:00 EDT is 13 UTC")
    ok(s6.snap_ts(dt.date(2025, 1, 15), NY, 9) == utc(2025, 1, 15, 14), "9:00 EST is 14 UTC")
    ok(s6.day_end(dt.date(2025, 7, 15), NY) == utc(2025, 7, 16, 5), "summer climate day ends 1 a.m. EDT (05 UTC)")
    ok(s6.day_end(dt.date(2025, 1, 15), NY) == utc(2025, 1, 16, 5), "winter climate day ends midnight EST (05 UTC)")
    ok(s6.day_end(dt.date(2025, 7, 15), PHX) == utc(2025, 7, 16, 7), "Phoenix day ends 07 UTC all year")
    ok(s6.max_fhour(utc(2025, 7, 15, 12)) == 48 and s6.max_fhour(utc(2025, 7, 15, 11)) == 18, "HRRR run lengths")


# ---------------------------------------------------------------- readings
def check_readings():
    st, day = "KTST", dt.date(2025, 7, 15)
    pts = [(utc(2025, 7, 15, 4, 51), 99),    # 00:51 EDT: before the climate day (starts 05 UTC)
           (utc(2025, 7, 15, 5, 51), 70),
           (utc(2025, 7, 15, 12, 51), 75),   # 08:51 EDT
           (utc(2025, 7, 15, 12, 56), 90),   # 08:56 EDT: after the 08:55 cutoff
           (utc(2025, 7, 15, 15, 51), 80)]   # 11:51 EDT
    rd = {st: (np.array([p[0] for p in pts], dtype=np.int64), np.array([p[1] for p in pts], dtype=np.int64))}
    ok(s6.readings_at(rd, st, day, NY, 9) == (75, 75, True), "9:00: M and C exclude the 08:56 report and the previous day")
    ok(s6.readings_at(rd, st, day, NY, 12) == (90, 80, True), "12:00: the 08:56 report counts")
    ok(s6.readings_at(rd, st, day, NY, 15) == (90, 80, False), "15:00: latest report 3 h old is not fresh")
    ok(s6.readings_at(rd, "KNONE", day, NY, 9) == (None, None, False), "no station")


# ---------------------------------------------------------------- HRRR
def check_hrrr():
    st, day = "KTST", dt.date(2025, 7, 15)
    init = utc(2025, 7, 15, 11)                     # 9:00 EDT snapshot = 13 UTC, run 2 h before
    a = np.full(49, np.nan)
    a[0:19] = 60.0 + np.arange(19)                  # f0..f18
    a[7] = 95.0                                     # the day's peak at f7
    hv = {(st, init): a}
    ok(s6.hrrr_pick(hv, st, day, NY, 9) == (95.0, 62.0, init, 2), "primary run: X = max of f2..f18, E = f2")
    b = a.copy()
    b[10] = np.nan
    hv2 = {(st, init): b, (st, init - 3600): a.copy(), (st, init - 7200): a.copy()}
    ok(s6.hrrr_pick(hv2, st, day, NY, 9) is None, "older runs can't reach 05 UTC (18 h runs), so none")
    a1 = a.copy()
    a1[1] = np.nan                                  # f1 is before the snapshot and not needed
    ok(s6.hrrr_pick({(st, init): a1}, st, day, NY, 9) is not None, "hours before the snapshot are not needed")
    # Phoenix 15:00 MST = 22 UTC; primary 20 UTC needs f2..f11 (to 07 UTC); fallback 19 UTC needs f3..f12
    p_init = utc(2025, 7, 15, 20)
    pa = np.full(49, np.nan)
    pa[2:12] = 100.0
    pa[5] = np.nan
    fb = np.full(49, np.nan)
    fb[3:13] = 90.0 + np.arange(10)
    hv3 = {(st, p_init): pa, (st, p_init - 3600): fb}
    ok(s6.hrrr_pick(hv3, st, day, PHX, 15) == (99.0, 90.0, p_init - 3600, 3), "fallback to the run 3 hours old")
    # winter 9:00 EST: 14 UTC, run 12 UTC (a 48 h run) needs f2..f17
    w_init = utc(2025, 1, 15, 12)
    wa = np.full(49, np.nan)
    wa[2:18] = 30.0
    wa[17] = 31.0
    ok(s6.hrrr_pick({(st, w_init): wa}, st, dt.date(2025, 1, 15), NY, 9) == (31.0, 30.0, w_init, 2), "winter needs f2..f17")
    wa2 = wa.copy()
    wa2[17] = np.nan
    ok(s6.hrrr_pick({(st, w_init): wa2}, st, dt.date(2025, 1, 15), NY, 9) is None, "missing the last hour: no forecast")


# ---------------------------------------------------------------- NBM
def nbm_station(runs):
    """runs: list of (run epoch, {ftime: tmp}, {ftime: txn})."""
    out = []
    for rt, tm, tx in sorted(runs):
        ft = np.array(sorted(tm), dtype=np.int64)
        out.append((rt, ft, np.array([tm[t] for t in ft], dtype=float), dict(tx)))
    return (np.array([r[0] for r in out], dtype=np.int64), out)


def make_run(rt, base):
    tm = {rt + 5 * 3600 + 3 * 3600 * i: base + i for i in range(23)}
    tx = {}
    for t in tm:
        if dt.datetime.fromtimestamp(t, dt.timezone.utc).hour == 0:
            tx[t] = base + 50
    return rt, tm, tx


def check_nbm():
    st, day = "KTST", dt.date(2025, 7, 15)
    runs = [make_run(utc(2025, 7, 14, 19), 10), make_run(utc(2025, 7, 15, 1), 20), make_run(utc(2025, 7, 15, 7), 30),
            make_run(utc(2025, 7, 15, 13), 40), make_run(utc(2025, 7, 15, 19), 50)]
    nb = {st: nbm_station(runs)}
    valid = utc(2025, 7, 16, 0)
    # noon EDT = 16 UTC: the 13 UTC run's first temperature is 18 UTC, so the 07 UTC run (12, 15, 18 UTC) is used
    x, e, rt = s6.nbm_pick(nb, st, day, NY, 12)
    r07 = dict(zip(*[runs[2][1].keys(), runs[2][1].values()]))
    want_e = r07[utc(2025, 7, 15, 15)] + (r07[utc(2025, 7, 15, 18)] - r07[utc(2025, 7, 15, 15)]) / 3
    ok(rt == utc(2025, 7, 15, 7) and abs(e - want_e) < 1e-12 and x == runs[2][2][valid], "noon EDT uses the 07 UTC run")
    # 15:00 EDT = 19 UTC: runs by 17 UTC; the 13 UTC run has 18 and 21 UTC around 19 UTC
    x, e, rt = s6.nbm_pick(nb, st, day, NY, 15)
    ok(rt == utc(2025, 7, 15, 13) and abs(e - (40 + 1 / 3)) < 1e-12 and x == 90, "15:00 EDT uses the 13 UTC run")
    # 9:00 EDT = 13 UTC: runs by 11 UTC; the 07 UTC run has 12 and 15 UTC
    x, e, rt = s6.nbm_pick(nb, st, day, NY, 9)
    ok(rt == utc(2025, 7, 15, 7) and abs(e - (30 + 1 / 3)) < 1e-12, "9:00 EDT uses the 07 UTC run")
    # a snapshot exactly on a 3-hourly time uses that value
    x, e, rt = s6.nbm_pick(nb, st, day, "America/Denver", 9)      # 15 UTC
    ok(rt == utc(2025, 7, 15, 7) and e == 31.0, "a temperature exactly at the snapshot")
    # amendment: a run without the day's max is passed over for an older one that has it
    rt07, tm07, tx07 = runs[2]
    runs_b = runs[:2] + [(rt07, tm07, {})] + runs[3:]
    x, e, rt = s6.nbm_pick({st: nbm_station(runs_b)}, st, day, NY, 12)
    ok(rt == utc(2025, 7, 15, 1) and abs(e - (23 + 1 / 3)) < 1e-12 and x == 70, "07 UTC run without the day's max: the 01 UTC run")
    # as in the real bulletins: the 13 UTC run lists no max for the same day, so 15:00 EDT uses the 07 UTC run
    rt13, tm13, tx13 = runs[3]
    runs_c = runs[:3] + [(rt13, tm13, {t: v for t, v in tx13.items() if t != valid})] + runs[4:]
    x, e, rt = s6.nbm_pick({st: nbm_station(runs_c)}, st, day, NY, 15)
    ok(rt == utc(2025, 7, 15, 7) and abs(e - (32 + 1 / 3)) < 1e-12 and x == 80, "13 UTC run without a same-day max: the 07 UTC run")
    runs_d = [(r, t, {}) for r, t, _ in runs]
    ok(s6.nbm_pick({st: nbm_station(runs_d)}, st, day, NY, 12) is None, "no run with the day's max: none")
    ok(s6.nbm_pick(nb, "KNONE", day, NY, 12) is None, "no station")


# ---------------------------------------------------------------- fitting
def check_fit():
    rng = np.random.default_rng(1)
    n = 90
    X = rng.uniform(70, 90, n)
    E = rng.uniform(60, 80, n)
    d = rng.integers(-3, 4, n).astype(float)
    C = E + d
    M = X - 10
    H = X + 0.5 * d - 1
    k, b, e = s6.fit_source(M, C, X, E, H)
    ok(k == 0.5 and abs(b - 1) < 1e-12 and e < 1e-20, "exact pace 0.5 and bias +1 recovered")
    k, b, e = s6.fit_source(M, E, X, E, X + 2)
    ok(k == 0.0 and abs(b + 2) < 1e-12, "no pace signal: tie goes to k = 0")
    H2 = X + 0.75 * d + rng.normal(0, 0.3, n)
    ok(s6.fit_source(M, C, X, E, H2)[0] == 0.75, "noisy pace 0.75 recovered")
    # M binding: the source's high can't be below M
    F = s6.source_high(np.array([80.0]), np.array([70.0]), np.array([75.0]), np.array([72.0]), 1.0)
    ok(F[0] == 80.0, "source high is at least M")
    # weights and the spread floor
    r = np.array([1.0, -1.0] * 45)
    Hs = rng.uniform(60, 90, n)
    win = {"M": Hs - 30, "C": np.zeros(n), "Xh": Hs - r, "Eh": np.zeros(n), "Xn": Hs + 2 * r, "En": np.zeros(n), "H": Hs}
    today = {"M": 50.0, "C": 0.0, "Xh": 80.0, "Eh": 0.0, "Xn": 70.0, "En": 0.0}
    mu, sigma, fits, w = s6.fit_and_forecast(win, today)
    ok(abs(w["h"] - 0.8) < 1e-9, "weights 1/e: errors 1 and 4 give 0.8 and 0.2")
    ok(abs(mu - (0.8 * 80 + 0.2 * 70)) < 1e-9, "blend centre")
    ok(sigma == 0.5, "spread floor 0.5 (blend errors are 0.4)")
    win2 = dict(win, Xh=Hs - 3 * r, Xn=Hs - 3 * r)
    mu2, sigma2, _, w2 = s6.fit_and_forecast(win2, today)
    ok(abs(sigma2 - 3) < 1e-9 and abs(w2["h"] - 0.5) < 1e-9, "spread is the blend's root mean square error")


def check_window():
    """fit_models uses only the 90 days before the event day, and only days with every input."""
    days = [dt.date(2025, 1, 1) + dt.timedelta(days=i) for i in range(160)]
    rng = np.random.default_rng(2)
    rows = []
    for i, d in enumerate(days):
        x = 60 + 10 * math.sin(i / 9)
        rows.append({"station": "KTST", "date": d, "hour": 12, "M": x - 20, "C": 0.0, "Eh": 0.0, "En": 0.0,
                     "Xh": x, "Xn": x + rng.normal(0, 2), "H": x + rng.normal(0, 1), "pred_ok": True, "train_ok": True})
    inp = pd.DataFrame(rows)
    ev = days[120]
    out = s6.fit_models(inp, {("KTST", ev, 12)})
    r = out.iloc[0]
    ok(r["n_window"] == 90 and r["win_first"] == days[30].toordinal() and r["win_last"] == days[119].toordinal(), "window D-90..D-1")
    inp2 = inp.copy()
    inp2.loc[inp2["date"] == ev, "H"] = 1000.0                       # the event day's own outcome must not matter
    inp2.loc[inp2["date"] > ev, "H"] = -1000.0                       # nor later days
    r2 = s6.fit_models(inp2, {("KTST", ev, 12)}).iloc[0]
    ok(r2["mu"] == r["mu"] and r2["sigma"] == r["sigma"], "no look-ahead: the event day and later outcomes don't change mu or sigma")
    inp3 = inp.copy()
    inp3.loc[(inp3["date"] >= days[61]) & (inp3["date"] < ev), "train_ok"] = False   # leaves 31 window days
    r3 = s6.fit_models(inp3, {("KTST", ev, 12)}).iloc[0]
    ok(r3["n_window"] == 31 and (pd.isna(r3.get("mu")) if "mu" in r3 else True), "fewer than 60 window days: no forecast")
    inp4 = inp.copy()
    inp4.loc[inp4["date"] == ev, "pred_ok"] = False
    ok(len(s6.fit_models(inp4, {("KTST", ev, 12)})) == 0, "no forecast when today's inputs are incomplete")


# ---------------------------------------------------------------- the chance
def check_dist():
    hs, p = s6.high_dist(75.3, 1.7, 60)
    ok(abs(p.sum() - 1) < 1e-12 and hs[0] == 60 and (p >= 0).all(), "chances add to 1 from M up")
    ref = norm.cdf((hs + 0.5 - 75.3) / 1.7) - norm.cdf((hs - 0.5 - 75.3) / 1.7)
    ok(np.abs(p - ref).max() < 1e-9, "far above M it is the plain rounded normal")
    hs, p = s6.high_dist(60.0, 1.0, 75)
    ok(hs[0] == 75 and p[0] == 1.0 and p.sum() == 1.0, "centre far below M: all weight on M")
    hs, p = s6.high_dist(75.0, 2.0, 76)
    want = (norm.cdf(0.75) - norm.cdf(0.25)) / (1 - norm.cdf(0.25))
    ok(abs(p[0] - want) < 1e-12 and abs(p.sum() - 1) < 1e-12, "truncated at M")
    # an event's brackets partition the outcomes: chances add to 1
    hs, p = s6.high_dist(73.4, 2.2, 70)
    br = [("less", None, 70), ("between", 70, 71), ("between", 72, 73), ("between", 74, 75), ("between", 76, 77), ("greater", 77, None)]
    tot = sum(s6.chance(t, f, c, hs, p) for t, f, c in br)
    ok(abs(tot - 1) < 1e-12 and s6.chance("less", None, 70, hs, p) == 0.0, "brackets add to 1; nothing below M")
    # agrees with the lab's YES rule for random strikes
    rng = np.random.default_rng(3)
    for _ in range(200):
        t = rng.choice(["less", "greater", "between"])
        lo = int(rng.integers(60, 90))
        f, c = (None, lo) if t == "less" else ((lo, None) if t == "greater" else (lo, lo + 1))
        q = s6.chance(t, f, c, hs, p)
        q2 = sum(pp for h, pp in zip(hs, p) if s2.yes_wins_from_high(t, f, c, int(h)))
        ok(abs(q - q2) < 1e-12, "chance matches yes_wins_from_high")


# ---------------------------------------------------------------- the rules
def mk(q, bid, ask, won, hour=12, city="KTST", day=dt.date(2025, 6, 1), ticker="T1"):
    return {"ticker": ticker, "city": city, "event_date": day, "hour": hour, "q": q, "yes_bid": bid, "yes_ask": ask,
            "yes_won": won, "M": 70, "mu": 72.0, "sigma": 1.5}


def check_rules():
    ok(abs(s2.taker_fee(0.4) - 0.0168) < 1e-15, "fee")
    b = s6.rule_6a(pd.DataFrame([mk(0.60, 0.48, 0.50, 1)]))
    ok(len(b) == 1 and b[0]["side"] == "yes" and b[0]["cost"] == 0.50 and abs(b[0]["pnl"] - (1 - 0.5 - 0.0175)) < 1e-12, "YES at the ask")
    b = s6.rule_6a(pd.DataFrame([mk(0.30, 0.48, 0.50, 1)]))
    ok(len(b) == 1 and b[0]["side"] == "no" and abs(b[0]["cost"] - 0.52) < 1e-12 and abs(b[0]["pnl"] - (-0.52 - 0.07 * 0.52 * 0.48)) < 1e-12, "NO at 1 - bid, loses when YES wins")
    ok(len(s6.rule_6a(pd.DataFrame([mk(0.53, 0.48, 0.50, 1)]))) == 0, "edge below 5 cents: no bet")
    edge_q = 0.50 + 0.07 * 0.5 * 0.5 + 0.05
    ok(len(s6.rule_6a(pd.DataFrame([mk(edge_q + 1e-12, 0.48, 0.50, 0)]))) == 1, "edge of exactly 5 cents bets")
    w = s6.rule_6a(pd.DataFrame([mk(0.60, 0.48, 0.50, 1)]))[0]
    ok(abs(w["pnl_worse"] - (1 - 0.51 - s2.taker_fee(0.51))) < 1e-12, "1 cent worse")
    a = pd.DataFrame(s6.rule_6a(pd.DataFrame([mk(0.45, 0.17, 0.19, 1, hour=12, ticker="A"),    # YES at 0.19: out of 6b
                                              mk(0.46, 0.18, 0.20, 1, hour=12, ticker="B"),    # YES at 0.20: in
                                              mk(0.80, 0.48, 0.50, 1, hour=15, ticker="C"),    # YES at 0.50: in
                                              mk(0.80, 0.49, 0.51, 1, hour=15, ticker="D"),    # YES at 0.51: out
                                              mk(0.80, 0.30, 0.31, 1, hour=9, ticker="E"),     # 9:00: out
                                              mk(0.30, 0.60, 0.61, 0, hour=12, ticker="F")])))  # NO at 0.40: in
    b6 = s6.rule_6b(a)
    ok(len(a) == 6 and sorted(b6["ticker"]) == ["B", "C", "F"] and set(b6["rule"]) == {"6b"}, "6b: 12:00 and 15:00 only, cost 20 to 50 cents")


# ---------------------------------------------------------------- simulated worlds
def world(planted: bool, seed: int):
    """300 days x 8 cities x 3 snapshots, 6 brackets each. Returns 6a's bets."""
    rng = np.random.default_rng(seed)
    rows = []
    d0 = dt.date(2025, 1, 1)
    for i in range(300):
        for c in range(8):
            mu_true = 70 + rng.normal(0, 8)
            sig = 1.8
            H = int(round(mu_true + rng.normal(0, sig)))
            for hour in (9, 12, 15):
                M = int(math.floor(mu_true - 6))
                lo = int(round(mu_true)) - 5
                br = [("less", None, lo)] + [("between", lo + 2 * j, lo + 2 * j + 1) for j in range(4)] + [("greater", lo + 7, None)]
                hs_t, p_t = s6.high_dist(mu_true, sig, M)
                if planted:
                    mu_model, mu_mkt = mu_true, mu_true + rng.normal(0, 2.5)
                else:
                    mu_model, mu_mkt = mu_true + rng.normal(0, 2.5), mu_true
                hs_m, p_m = s6.high_dist(mu_model, sig, M)
                hs_k, p_k = s6.high_dist(mu_mkt, sig, M)
                for t, f, cp in br:
                    q = s6.chance(t, f, cp, hs_m, p_m)
                    mid = s6.chance(t, f, cp, hs_k, p_k)
                    bid, ask = round(max(0.01, mid - 0.01), 2), round(min(0.99, mid + 0.01), 2)
                    if ask <= bid:
                        continue
                    won = int(s2.yes_wins_from_high(t, f, cp, H))
                    rows.append(mk(q, bid, ask, won, hour=hour, city=f"C{c}", day=d0 + dt.timedelta(days=i), ticker=f"{i}-{c}-{t}-{f}-{cp}"))
    m = pd.DataFrame(rows)
    return pd.DataFrame(s6.rule_6a(m))


def check_worlds():
    fair = world(False, 10)
    v = s6.verdict("6a", fair)
    ok(v["verdict"] == "FAIL" and v["mean_per_contract"] < 0, f"fair world: takers lose ({v['mean_per_contract']:.4f}) and nothing passes")
    planted = world(True, 11)
    v = s6.verdict("6a", planted)
    ok(v["verdict"] == "PASS", f"planted world: rule 6a finds the gap (t = {v['t_daily']:.1f}, {v['mean_per_contract']:.3f} a contract)")
    print(f"  fair world: {len(fair)} bets, {fair['pnl'].mean():+.4f} a contract; planted world: {len(planted)} bets, "
          f"{planted['pnl'].mean():+.4f} a contract, t = {v['t_daily']:.1f}")


def main():
    for f in (check_times, check_readings, check_hrrr, check_nbm, check_fit, check_window, check_dist, check_rules, check_worlds):
        f()
        print(f"{f.__name__}: ok", flush=True)
    print(f"ALL {N} CHECKS PASSED")


if __name__ == "__main__":
    sys.exit(main())
