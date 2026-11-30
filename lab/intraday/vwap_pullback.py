"""Study 12: pullback to VWAP and two 200-bar averages on Nasdaq futures. One registered rule, three reported variants. One run.

Run from the repo root:
    python lab/intraday/vwap_pullback.py --check     # exit rules on hand-built bars, the lines against a slow version, a look-ahead test; made-up prices only
    python lab/intraday/vwap_pullback.py --dryrun    # the whole study on made-up prices with no edge; nothing is written
    python lab/intraday/vwap_pullback.py             # the one real run; refuses to run a second time

The rules are in LAB_RULES.md under "Study 12". They were written and pushed before this rule was run on any lab data.
Source: a post by @1MINUTETIP on X and Grok's summary of the method under it (screenshots from Jeff, November 29, 2026).
"""
import sys, os, json, datetime
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.join(HERE, "..")
sys.path.insert(0, LAB)
import costs
from tools import vwap as vw

RESULTS = os.path.join(HERE, "vwap_pullback_results.json")
NY = "America/New_York"
START, SPLIT = datetime.date(2021, 5, 3), datetime.date(2024, 1, 1)
SIG_FROM, SIG_TO, FLAT = 10 * 60, 15 * 60 + 29, 15 * 60 + 55      # signal bars open 10:00 to 15:29; flat at the 15:55 open
RTH_FROM, RTH_TO, RTH_MIN = 9 * 60 + 30, 15 * 60 + 54, 370        # a day needs 370 of the 385 bars from 9:30 to 15:54
RATE = costs.COST["NAS100"]
MAIN = dict(name="main", anchor="session", stop=20.0, target=40.0)
VARIANTS = [dict(name="A_vwap_from_0930", anchor="rth", stop=20.0, target=40.0),
            dict(name="B_no_target", anchor="session", stop=20.0, target=None),
            dict(name="C_stop15_target30", anchor="session", stop=15.0, target=30.0)]


# ---------------------------------------------------------------- lines

def lines(m1, anchor):
    """U and D at the close of every minute bar: the highest and lowest of VWAP, EMA 1 and EMA 5."""
    c = m1["close"]
    ema1 = c.ewm(span=200, adjust=False).mean()
    start5 = m1.index.floor("5min")
    c5 = c.groupby(start5).last()                                  # 5-minute closes, indexed by the bar's start
    e5 = c5.ewm(span=200, adjust=False).mean()
    # at the close of minute t the last 5-minute bar that has fully closed started at floor5(t + 1 minute) - 5 minutes
    last_done = (m1.index + pd.Timedelta(minutes=1)).floor("5min") - pd.Timedelta(minutes=5)
    pos = e5.index.searchsorted(last_done, side="right") - 1        # the latest 5-minute bar starting at or before that
    ema5 = pd.Series(np.where(pos >= 0, e5.to_numpy()[np.clip(pos, 0, None)], np.nan), index=m1.index)
    v = vw.anchored(m1, anchor)
    allthree = pd.concat([v, ema1, ema5], axis=1)
    ok = allthree.notna().all(axis=1)
    return allthree.max(axis=1).where(ok), allthree.min(axis=1).where(ok), dict(vwap=v, ema1=ema1, ema5=ema5)


# ---------------------------------------------------------------- one trade

def simulate(o, h, l, c, mins, e, side, stop_pts, target_pts):
    """Entry at the open of bar e. Returns (exit price, how it ended, stopped). Bars are one day's, in order."""
    entry = o[e]
    stop = entry - side * stop_pts
    tgt = entry + side * target_pts if target_pts else None
    for i in range(e, len(o)):
        if mins[i] >= FLAT:
            return o[i], "time", False
        if side * (o[i] - stop) <= 0:
            return o[i], "stop", True                               # opened beyond the stop: out at the open
        if tgt is not None and side * (o[i] - tgt) >= 0:
            return o[i], "target", False
        if (l[i] <= stop) if side > 0 else (h[i] >= stop):
            return stop, "stop", True                               # a bar that reaches both counts as a stop
        if tgt is not None and ((h[i] >= tgt) if side > 0 else (l[i] <= tgt)):
            return tgt, "target", False
    return c[-1], "time", False                                     # the 15:55 bar is missing


def r_of(entry, exit_px, side, stopped, stop_pts, cost_mult):
    cost = cost_mult * RATE * (entry + exit_px + (exit_px if stopped else 0.0))
    return (side * (exit_px - entry) - cost) / stop_pts


# ---------------------------------------------------------------- the study

def run(m1, v, first_day, last_day):
    """Every trade of one variant between two dates (inclusive start, exclusive end)."""
    U, D, _ = lines(m1, v["anchor"])
    ny = m1.index.tz_convert(NY)
    day = np.asarray(ny.tz_localize(None).normalize())
    mins = np.asarray(ny.hour * 60 + ny.minute)
    o, h, l, c = (m1[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    con = m1["contract"].to_numpy()
    Up, Dp = U.shift(1).to_numpy(), D.shift(1).to_numpy()          # the levels known when the bar before closed
    cp = np.r_[np.nan, c[:-1]]
    long_sig = (cp > Up) & (l <= Up) & (c > Up)
    short_sig = (cp < Dp) & (h >= Dp) & (c < Dp)
    trades, skipped = [], dict(short_day=0, roll_day=0, no_signal=0, no_entry_bar=0)
    days, starts = np.unique(day, return_index=True)
    ends = np.r_[starts[1:], len(day)]
    prev_con = None
    for d, a, b in zip(days, starts, ends):
        dd = pd.Timestamp(d).date()
        rth = (mins[a:b] >= RTH_FROM) & (mins[a:b] <= RTH_TO)
        if rth.sum() < RTH_MIN:
            if rth.any():
                skipped["short_day"] += dd >= first_day and dd < last_day
                prev_con = con[a:b][rth][0]
            continue
        day_con = con[a:b][rth][0]
        rolled = prev_con is not None and day_con != prev_con
        prev_con = day_con
        if dd < first_day or dd >= last_day:
            continue
        if rolled:
            skipped["roll_day"] += 1
            continue
        win = np.flatnonzero((mins[a:b] >= SIG_FROM) & (mins[a:b] <= SIG_TO) & (long_sig[a:b] | short_sig[a:b]))
        if len(win) == 0:
            skipped["no_signal"] += 1
            continue
        s = a + win[0]
        side = 1 if long_sig[s] else -1                             # a bar cannot be both: U is never below D
        e = s + 1
        if e >= b or mins[e] >= FLAT:
            skipped["no_entry_bar"] += 1
            continue
        px, how, stopped = simulate(o[a:b], h[a:b], l[a:b], c[a:b], mins[a:b], e - a, side, v["stop"], v["target"])
        trades.append(dict(day=str(dd), side=side, signal_min=int(mins[s]), entry=float(o[e]), exit=float(px), how=how,
                           r=r_of(o[e], px, side, stopped, v["stop"], 1.0), r2=r_of(o[e], px, side, stopped, v["stop"], 2.0),
                           r0=r_of(o[e], px, side, stopped, v["stop"], 0.0)))
    return trades, {k: int(x) for k, x in skipped.items()}


def stats(trades):
    if not trades:
        return dict(trades=0)
    r = np.array([t["r"] for t in trades]); r2 = np.array([t["r2"] for t in trades]); r0 = np.array([t["r0"] for t in trades])
    sd = r.std(ddof=1) if len(r) > 1 else float("nan")
    wins, losses = r[r > 0].sum(), -r[r < 0].sum()
    how = pd.Series([t["how"] for t in trades]).value_counts().to_dict()
    return dict(trades=len(r), avg_r=float(r.mean()), t=float(r.mean() / sd * np.sqrt(len(r))) if sd > 0 else float("nan"),
                pf=float(wins / losses) if losses > 0 else float("inf"), win_rate=float((r > 0).mean()),
                avg_r_before_costs=float(r0.mean()), avg_r_double_cost=float(r2.mean()), total_r=float(r.sum()),
                longs=int(sum(t["side"] > 0 for t in trades)), ended={k: int(x) for k, x in how.items()})


def by(trades, key):
    out = {}
    for t in trades:
        out.setdefault(key(t), []).append(t)
    return {str(k): stats(x) for k, x in sorted(out.items())}


def first_checks(st):
    return {"at least 150 trades": st["trades"] >= 150,
            "average above zero with t-stat >= 1.65": st["trades"] > 0 and st["avg_r"] > 0 and st["t"] >= 1.65,
            "profit factor >= 1.10": st["trades"] > 0 and st["pf"] >= 1.10,
            "average above zero at double cost": st["trades"] > 0 and st["avg_r_double_cost"] > 0}


def second_checks(st, years):
    pos = sum(1 for y in ("2024", "2025", "2026") if years.get(y, {}).get("trades", 0) > 0 and years[y]["avg_r"] > 0)
    return {"at least 100 trades": st["trades"] >= 100, "profit factor >= 1.15": st["trades"] > 0 and st["pf"] >= 1.15,
            "t-stat >= 2.33": st["trades"] > 0 and st["t"] >= 2.33,
            "average above zero at double cost": st["trades"] > 0 and st["avg_r_double_cost"] > 0,
            "average above zero in two of 2024, 2025, 2026": pos >= 2}


def study(m1):
    last = m1.index[-1].tz_convert(NY).date() + datetime.timedelta(days=1)
    out = dict(study=12, data_first=str(m1.index[0]), data_last=str(m1.index[-1]), cost_per_side=RATE)
    tr, sk = run(m1, MAIN, START, SPLIT)
    st = stats(tr); ch = first_checks(st)
    out["first_part"] = dict(period=f"{START} to {SPLIT} (exclusive)", stats=st, skipped=sk, checks=ch, passed=all(ch.values()),
                             longs=stats([t for t in tr if t["side"] > 0]), shorts=stats([t for t in tr if t["side"] < 0]),
                             years=by(tr, lambda t: t["day"][:4]))
    out["variants_first_part"] = {v["name"]: stats(run(m1, v, START, SPLIT)[0]) for v in VARIANTS}
    if out["first_part"]["passed"]:
        tr2, sk2 = run(m1, MAIN, SPLIT, last)
        st2 = stats(tr2); yrs = by(tr2, lambda t: t["day"][:4]); ch2 = second_checks(st2, yrs)
        out["second_part"] = dict(period=f"{SPLIT} to {last} (exclusive)", stats=st2, skipped=sk2, checks=ch2, passed=all(ch2.values()), years=yrs)
        out["verdict"] = "PASS" if all(ch2.values()) else "REJECT"
    else:
        out["second_part"] = "not computed: the first part did not pass"
        out["verdict"] = "REJECT"
    return out


# ---------------------------------------------------------------- made-up prices

def made_up(days=260, seed=1, drift=0.0):
    """Minute bars with no edge, round the clock on weekdays from 18:00 the evening before, with two contracts."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2022-01-02 18:00", periods=days * 1440, freq="1min", tz=NY)
    hr, dow = idx.hour, idx.dayofweek
    keep = ~((hr == 17) | ((dow == 4) & (hr >= 17)) | (dow == 5) | ((dow == 6) & (hr < 18)))
    idx = idx[keep]
    idx = idx[rng.random(len(idx)) > 0.02]                          # a few minutes with no trade
    n = len(idx)
    c = 15000 + np.cumsum(rng.normal(drift, 4.0, n))
    o = np.r_[c[0], c[:-1]] + rng.normal(0, 0.5, n)
    h = np.maximum(o, c) + np.abs(rng.normal(0, 2.0, n)); l = np.minimum(o, c) - np.abs(rng.normal(0, 2.0, n))
    con = np.where(np.arange(n) < n // 2, 1, 2)
    c = c + np.where(con == 2, 150.0, 0.0); o = o + np.where(con == 2, 150.0, 0.0); h = h + np.where(con == 2, 150.0, 0.0); l = l + np.where(con == 2, 150.0, 0.0)
    o[n // 2] = c[n // 2 - 1] + 150.0
    return pd.DataFrame(dict(open=o, high=h, low=l, close=c, volume=rng.integers(1, 400, n).astype(float), contract=con), index=idx.tz_convert("UTC"))


def check():
    # 1. exit rules on hand-built bars (long from 100, stop 20, target 40; minutes far from 15:55)
    m = np.array([600, 601, 602, 603])
    def sim(o, h, l, c, side=1, tgt=40.0, mins=m):
        return simulate(np.array(o, float), np.array(h, float), np.array(l, float), np.array(c, float), mins, 0, side, 20.0, tgt)
    assert sim([100, 101, 102, 103], [105, 110, 141, 150], [95, 99, 100, 101], [101, 102, 140, 149]) == (140.0, "target", False)
    assert sim([100, 101, 102, 103], [105, 141, 141, 150], [95, 79, 100, 101], [101, 102, 140, 149]) == (80.0, "stop", True)      # both in one bar: stop
    assert sim([100, 70, 102, 103], [105, 75, 141, 150], [95, 60, 100, 101], [101, 72, 140, 149]) == (70.0, "stop", True)          # gap through the stop
    assert sim([100, 150, 102, 103], [105, 155, 141, 150], [95, 149, 100, 101], [101, 152, 140, 149]) == (150.0, "target", False)  # gap through the target
    assert sim([100, 101, 102, 103], [105, 110, 111, 112], [95, 99, 100, 101], [101, 102, 103, 104], mins=np.array([953, 954, 955, 956])) == (102.0, "time", False)
    assert sim([100, 101, 102, 103], [105, 110, 190, 195], [95, 99, 100, 101], [101, 102, 180, 104], tgt=None) == (104.0, "time", False)
    assert sim([100, 101, 102, 103], [105, 110, 121, 150], [95, 99, 59, 101], [101, 102, 60, 149], side=-1) == (120.0, "stop", True)
    assert sim([100, 101, 102, 103], [105, 110, 111, 112], [95, 99, 60, 101], [101, 102, 61, 104], side=-1) == (60.0, "target", False)
    assert abs(r_of(100.0, 140.0, 1, False, 20.0, 0.0) - 2.0) < 1e-12 and abs(r_of(100.0, 80.0, 1, True, 20.0, 1.0) - (-1 - RATE * 260 / 20)) < 1e-12

    # 2. the three lines against a slow version that only ever sees bars up to the minute in question
    m1 = made_up(days=12, seed=3)
    for anchor in ("session", "rth"):
        U, D, parts = lines(m1, anchor)
        rng = np.random.default_rng(5)
        for k in rng.integers(3000, len(m1), 25):
            past = m1.iloc[:k + 1]
            t = past.index[-1]
            e1 = past["close"].ewm(span=200, adjust=False).mean().iloc[-1]
            done = past[past.index.floor("5min") + pd.Timedelta(minutes=5) <= t + pd.Timedelta(minutes=1)]
            e5 = done["close"].groupby(done.index.floor("5min")).last().ewm(span=200, adjust=False).mean().iloc[-1]
            vv = vw.anchored(past, anchor).iloc[-1]
            assert abs(parts["ema1"].iloc[k] - e1) < 1e-6 and abs(parts["ema5"].iloc[k] - e5) < 1e-6, (anchor, k)
            assert (np.isnan(vv) and np.isnan(parts["vwap"].iloc[k])) or abs(parts["vwap"].iloc[k] - vv) < 1e-6, (anchor, k)

    # 3. look-ahead: change every price after a trade's entry bar; the signal and the entry must not move
    m1 = made_up(days=60, seed=11)
    first = pd.Timestamp(m1.index[0]).tz_convert(NY).date() + datetime.timedelta(days=7)
    tr, _ = run(m1, MAIN, first, datetime.date(2100, 1, 1))
    assert len(tr) >= 20, len(tr)
    ny = m1.index.tz_convert(NY)
    rng = np.random.default_rng(2)
    for t in [tr[i] for i in rng.choice(len(tr), 12, replace=False)]:
        d = datetime.date.fromisoformat(t["day"])
        entry_i = np.flatnonzero((ny.date == d) & (ny.hour * 60 + ny.minute > t["signal_min"]))[0]
        alt = m1.copy()
        bump = rng.normal(0, 60, len(alt) - entry_i - 1)
        for col in ("open", "high", "low", "close"):
            alt.iloc[entry_i + 1:, alt.columns.get_loc(col)] = alt[col].to_numpy()[entry_i + 1:] + bump
        tr2, _ = run(alt, MAIN, d, d + datetime.timedelta(days=1))
        assert len(tr2) == 1 and tr2[0]["signal_min"] == t["signal_min"] and tr2[0]["side"] == t["side"] and tr2[0]["entry"] == t["entry"], t
    # 4. the roll day is skipped
    _, sk = run(m1, MAIN, first, datetime.date(2100, 1, 1))
    assert sk["roll_day"] == 1, sk
    print("OK: exit rules, the three lines, no look-ahead, roll day skipped (made-up prices)")


def main():
    if "--check" in sys.argv:
        return check()
    if "--dryrun" in sys.argv:
        global START, SPLIT
        START, SPLIT = datetime.date(2022, 1, 12), datetime.date(2100, 1, 1)
        for seed in (1, 2, 3):
            out = study(made_up(days=400, seed=seed))
            s = out["first_part"]["stats"]
            print(f"made-up prices, seed {seed}: {s['trades']} trades, average {s['avg_r']:+.3f}R ({s['avg_r_before_costs']:+.3f}R before costs), "
                  f"win rate {s['win_rate']:.0%}, t {s['t']:+.2f}, verdict of the first part: {'pass' if out['first_part']['passed'] else 'fail'}")
        return
    if os.path.exists(RESULTS):
        sys.exit("Study 12 has already run. Its results are in " + RESULTS)
    out = study(vw.load("NAS100"))
    out["run_on"] = str(datetime.date.today())
    json.dump(out, open(RESULTS, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
