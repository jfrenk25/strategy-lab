"""Study 16: the overnight hold with a hard stop. Nasdaq future, 1-minute bars, from April 21, 2021. One rule, one run.

Run from the repo root:
    python lab/intraday/overnight_stop.py --check     # stop fills on hand-built nights, the stop distance against a slow version, look-ahead
    python lab/intraday/overnight_stop.py --dryrun    # the study on made-up prices with no edge; nothing is written
    python lab/intraday/overnight_stop.py             # the one real run; refuses to run a second time

The rules are in LAB_RULES.md under "Study 16". They were written and pushed before any stopped version ran.
"""
import sys, os, json, datetime
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.join(HERE, "..")
sys.path.insert(0, LAB)
import costs

RESULTS = os.path.join(HERE, "overnight_stop_results.json")
NY = "America/New_York"
JUDGED_FROM = "2021-04-21"
LOOKBACK, MAIN_K = 20, 1.0
NEED = dict(trades=100, t=1.645, pf=1.15)


def nights(df, minute):
    """One row per night: entry and exit prices, the bars in between, the contract check.
    minute=True: 1-minute bars, entry = open of the 16:00 bar, exit = open of the 09:00 bar.
    minute=False: hourly bars, entry = close of the 15:00 bar, exit = close of the 08:00 bar (study 14's prices)."""
    ny = df.index.tz_convert(NY).tz_localize(None)
    tt = ny.to_numpy()
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    con = df["contract"].to_numpy() if "contract" in df.columns else np.zeros(len(df), int)
    days = pd.DatetimeIndex(sorted(set(ny.normalize()[ny.dayofweek < 5])))
    def at(day, hour):
        """Index of the bar that opens at day hour:00, or -1."""
        i = np.searchsorted(tt, np.datetime64(day + pd.Timedelta(hours=hour)))
        return i if i < len(tt) and tt[i] == np.datetime64(day + pd.Timedelta(hours=hour)) else -1
    rows, prev = [], None
    ok_days = []
    for d in days:
        i16 = at(d, 16) if minute else at(d, 15)
        i09 = at(d, 9) if minute else at(d, 8)
        ok_days.append((d, i16, i09))
    for (a, i16, _), (b, _, i09) in zip(ok_days[:-1], ok_days[1:]):
        if i16 < 0 or i09 < 0 or (b - a).days > 4:
            continue
        if minute:
            first, last = i16, i09                       # bars i16 .. i09-1 are held; exit at the open of i09
            entry, exit_ = o[i16], o[i09]
        else:
            first, last = i16 + 1, i09 + 1               # entry at the close of the 15:00 bar; bars after it up to and including the 08:00 bar
            entry, exit_ = c[i16], c[i09]
        if last <= first or con[i16] != con[i09]:
            continue
        rows.append(dict(day=b, entry=entry, exit=exit_, first=first, last=last,
                         rng=(h[first:last].max() - l[first:last].min()) / entry))
    return pd.DataFrame(rows), (o, h, l)


def run(nt, bars, k, cost):
    """Apply a stop k times the average range of the 20 nights before. k=None: no stop (R still measured in the k=1 distance)."""
    o, h, l = bars
    dist = nt["rng"].rolling(LOOKBACK, min_periods=LOOKBACK).mean().shift(1).to_numpy()       # the 20 nights before this one
    out = []
    for i, row in enumerate(nt.itertuples(index=False)):
        if np.isnan(dist[i]):
            continue
        d = dist[i] * (k if k else MAIN_K)
        px, stopped = row.exit, False
        if k:
            stop = row.entry * (1 - d)
            for j in range(row.first, row.last):
                if o[j] <= stop:
                    px, stopped = o[j], True; break
                if l[j] <= stop:
                    px, stopped = stop, True; break
        gross = px / row.entry - 1
        fee = cost * (2 + (1 if stopped else 0))
        out.append(dict(day=row.day, r=(gross - fee) / d, r2=(gross - 2 * fee) / d, r0=gross / d, pct=gross - fee, dist=d, stopped=stopped))
    return pd.DataFrame(out)


def stats(t):
    if len(t) == 0:
        return dict(trades=0)
    r = t["r"].to_numpy()
    sd = r.std(ddof=1)
    run_ = np.cumsum(r)
    return dict(trades=int(len(r)), avg_r=float(r.mean()), t=float(r.mean() / sd * np.sqrt(len(r))) if sd > 0 else float("nan"),
                pf=float(r[r > 0].sum() / -r[r < 0].sum()) if (r < 0).any() else float("inf"), win_rate=float((r > 0).mean()),
                avg_r_before_costs=float(t["r0"].mean()), avg_r_double_cost=float(t["r2"].mean()), total_r=float(r.sum()),
                stopped_share=float(t["stopped"].mean()), worst_r=float(r.min()), largest_fall_r=float((run_ - np.maximum.accumulate(np.r_[0.0, run_])[1:]).min()),
                avg_pct=float(t["pct"].mean() * 100), avg_stop_distance_pct=float(t["dist"].mean() * 100))


def checks(st):
    ok = st["trades"] > 0
    return {f"at least {NEED['trades']} nights": st["trades"] >= NEED["trades"],
            f"average above zero with t-stat >= {NEED['t']}": ok and st["avg_r"] > 0 and st["t"] >= NEED["t"],
            f"profit factor >= {NEED['pf']}": ok and st["pf"] >= NEED["pf"],
            "average above zero at double cost": ok and st["avg_r_double_cost"] > 0}


def load_minute():
    return pd.read_csv(os.path.join(LAB, "data_fut", "NAS100_fut_1m.csv.gz"), parse_dates=["time"]).set_index("time")


def load_hourly(m):
    return pd.read_csv(os.path.join(LAB, "data_fut", f"{m}_fut_1h_long_adj.csv.gz"), parse_dates=["time"]).set_index("time")


def study(minute_df, hourly=None):
    cost = costs.COST["NAS100"]
    nt, bars = nights(minute_df, True)
    nt = nt[nt["day"] >= pd.Timestamp(JUDGED_FROM)].reset_index(drop=True)
    main = run(nt, bars, MAIN_K, cost)
    st = stats(main); ch = checks(st)
    out = dict(study=16, judged_from=JUDGED_FROM, last_night=str(main["day"].iloc[-1].date()) if len(main) else None, stats=st, checks=ch,
               verdict="PASS" if all(ch.values()) else "REJECT",
               years={str(y): {k: v for k, v in stats(g).items() if k in ("trades", "avg_r", "total_r", "stopped_share")} for y, g in main.groupby(main["day"].dt.year)},
               reported_only={f"stop x{k}" if k else "no stop": stats(run(nt, bars, k, cost)) for k in (0.5, 2.0, None)})
    series = {"nasdaq_2021_on": main[["day", "r", "stopped"]]}
    if hourly:
        rep = {}
        for m, df in hourly.items():
            n2, b2 = nights(df, False)
            n2 = n2[(n2["day"] >= pd.Timestamp("2010-06-07")) & (n2["day"] < pd.Timestamp("2021-04-21"))].reset_index(drop=True)
            t2 = run(n2, b2, MAIN_K, costs.COST[m]); rep[m] = stats(t2); series[m] = t2[["day", "r", "stopped"]]
            rep[m + " no stop"] = stats(run(n2, b2, None, costs.COST[m]))
        out["in_sample_2010_2021_hourly_reported_only"] = rep
    return out, series


# ---------------------------------------------------------------- challenge replay (reported only)

def replay(r, risk, model, days):
    """r: nightly results in R. Each night risks `risk` of the account. Returns pass / breach / out of time, % of start nights."""
    x = risk * r
    res = np.zeros(3); n = len(x) - days
    for s in range(n):
        bal = hi = best = 0.0; phase = 0; traded = 0; state = 2
        for k in range(s, s + days):
            start = bal
            if model == "1step":
                hi = max(hi, start); dlim = 0.03 * (1 + start); floor = hi - 0.10 * (1 + hi)
            else:
                dlim = 0.05; floor = -0.10
            bal = start + x[k]
            if start - bal >= dlim - 1e-12 or bal <= floor + 1e-12:
                state = 1; break
            traded += 1; best = max(best, bal - start)
            if model == "1step":
                if bal >= 0.10 and best <= 0.5 * bal:
                    state = 0; break
            elif phase == 0 and bal >= 0.10 and traded >= 4:
                phase, bal, traded = 1, 0.0, 0
            elif phase == 1 and bal >= 0.05 and traded >= 4:
                state = 0; break
        res[state] += 1
    return (res / n * 100).round(1).tolist()


def replay_table(r):
    out = {}
    for days in (21, 42, 63):
        for model in ("1step", "2step"):
            best = max(((replay(r, risk, model, days), risk) for risk in (0.0025, 0.005, 0.0075, 0.01, 0.015, 0.02, 0.025)), key=lambda z: z[0][0])
            out[f"{model} {days}d"] = dict(risk_per_night_pct=best[1] * 100, pass_breach_open=best[0])
    return out


# ---------------------------------------------------------------- made-up prices and checks

def made_up(days=400, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2022-01-03 00:00", periods=days * 1440, freq="1min", tz=NY)
    idx = idx[(idx.dayofweek < 5) & (idx.hour != 17)]
    c = 15000 * np.exp(np.cumsum(rng.normal(0, 0.0003, len(idx))))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame(dict(open=o, high=np.maximum(o, c) * 1.0001, low=np.minimum(o, c) * 0.9999, close=c, volume=1.0, contract=1), index=idx.tz_convert("UTC").rename("time"))


def check():
    # 1. stop fills on hand-built nights
    nt = pd.DataFrame(dict(day=pd.date_range("2024-01-01", periods=22, freq="D"), entry=100.0, exit=101.0, first=0, last=4, rng=0.02))
    def one(o, l, exit_=101.0):
        n2 = nt.copy(); n2.loc[21, "exit"] = exit_
        bars = (np.array(o, float), np.array(o, float) + 1, np.array(l, float))
        return run(n2, bars, 1.0, 0.0001).iloc[-1]
    a = one([100, 100.5, 100.2, 100.8], [99.5, 99.9, 99.0, 100.1])                 # never reaches 98: out at 101
    assert not a.stopped and abs(a.r - ((0.01 - 0.0002) / 0.02)) < 1e-12
    b = one([100, 99.5, 99.0, 99.2], [99.4, 98.5, 97.9, 99.0])                     # low reaches 98 in bar 3: out at the stop
    assert b.stopped and abs(b.r - ((-0.02 - 0.0003) / 0.02)) < 1e-12
    c = one([100, 99.5, 97.0, 99.2], [99.4, 98.5, 96.0, 99.0])                     # bar 3 opens under the stop: out at its open
    assert c.stopped and abs(c.r - ((-0.03 - 0.0003) / 0.02)) < 1e-12
    assert len(run(nt, (np.full(4, 100.0), np.full(4, 101.0), np.full(4, 99.5)), 1.0, 0.0)) == 2          # 20 nights are needed before the first trade

    # 2. times, the stop distance against a slow version, and no look-ahead
    m = made_up(100, 3)
    nt, bars = nights(m, True)
    ny = m.index.tz_convert(NY)
    assert len(nt) >= 50
    first_bar = ny[nt["first"].to_numpy()]; last_bar = ny[nt["last"].to_numpy()]
    assert (first_bar.hour == 16).all() and (first_bar.minute == 0).all() and (last_bar.hour == 9).all() and (last_bar.minute == 0).all()
    assert ((last_bar.normalize() - first_bar.normalize()).days >= 1).all()
    t = run(nt, bars, 1.0, 0.0)
    for i in (25, 31, 40):
        want = nt["rng"].iloc[i - 20:i].mean()
        got = t[t["day"] == nt["day"].iloc[i]]["dist"].iloc[0]
        assert abs(want - got) < 1e-12
    cut = m[m.index < m.index[len(m) * 2 // 3]]
    nt2, b2 = nights(cut, True); t2 = run(nt2, b2, 1.0, 0.0)
    assert t2["r"].round(12).tolist() == t["r"].round(12).tolist()[:len(t2)]
    print("OK: stop fills, night times, the stop distance, no look-ahead (made-up prices)")


def main():
    if "--check" in sys.argv:
        return check()
    if "--dryrun" in sys.argv:
        global JUDGED_FROM
        JUDGED_FROM = "2022-01-03"
        for seed in (1, 2, 3):
            out, _ = study(made_up(500, seed))
            s = out["stats"]; n = out["reported_only"]["no stop"]
            print(f"made-up prices, seed {seed}: {s['trades']} nights, average {s['avg_r']:+.3f}R ({s['avg_r_before_costs']:+.3f}R before costs), stopped {s['stopped_share']:.0%}, t {s['t']:+.2f}, {out['verdict']} | no stop: {n['avg_r']:+.3f}R")
        return
    if os.path.exists(RESULTS):
        sys.exit("Study 16 has already run. Its results are in " + RESULTS)
    out, series = study(load_minute(), {m: load_hourly(m) for m in ("NAS100", "SPX500", "USA30")})
    out["challenge_replay_reported_only"] = {"nasdaq_2021_on": replay_table(series["nasdaq_2021_on"]["r"].to_numpy())}
    avg = pd.concat([series[m].set_index("day")["r"] for m in ("NAS100", "SPX500", "USA30")], axis=1).mean(axis=1).dropna()
    out["challenge_replay_reported_only"]["three_indices_2010_2021_in_sample"] = replay_table(avg.to_numpy())
    out["run_on"] = str(datetime.date.today())
    json.dump(out, open(RESULTS, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
