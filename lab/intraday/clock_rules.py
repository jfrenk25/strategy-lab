"""Study 13: five clock rules from the lab's paper files, each with its source's own entry and exit times. One run.

Run from the repo root:
    python lab/intraday/clock_rules.py --check     # times, the volatility flag and the session positions against slow versions; made-up prices only
    python lab/intraday/clock_rules.py --dryrun    # the whole study on made-up prices with no edge; nothing is written
    python lab/intraday/clock_rules.py             # the one real run; refuses to run a second time

The rules are in LAB_RULES.md under "Study 13". They were written and pushed before any of these rules ran on lab data.
A bar is stamped with the time it opens; "the price at hour h" is the open of the bar stamped h.
"""
import sys, os, json, datetime
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.join(HERE, "..")
sys.path.insert(0, LAB)
import costs

RESULTS = os.path.join(HERE, "clock_rules_results.json")
NY = "America/New_York"
H = pd.Timedelta(hours=1)
RULES = [dict(name="btc_2123", market="BTCUSD", judged_from="2022-02-19", source="quantpedia_btc_intraday_anomalies"),
         dict(name="btc_2123_highvol", market="BTCUSD", judged_from="2023-09-14", source="quantpedia_btc_seasonality_2023"),
         dict(name="spx_lunch", market="SPX500", judged_from="2024-08-22", source="quantpedia_lunch_effect"),
         dict(name="btc_sessions", market="BTCUSD", judged_from="2026-01-01", source="jrfm_19_9_692"),
         dict(name="eth_sessions", market="ETHUSD", judged_from="2026-01-01", source="jrfm_19_9_692")]
NEED = dict(trades=100, t=2.33, pf=1.15)


def load(m):
    d = "data" if m in costs.SIX else "data_new"
    df = pd.read_csv(os.path.join(LAB, d, f"{m}_1h.csv.gz"), parse_dates=["time"]).set_index("time")
    return df[df.index >= pd.Timestamp(costs.DATA_START, tz="UTC")]


# ---------------------------------------------------------------- the rules: each returns one row per trade

def fixed_trades(df, entries, exits, side):
    """Trades from entry times to exit times (UTC), at the opens of the bars stamped with those times."""
    o = df["open"]
    e, x = o.reindex(entries).to_numpy(), o.reindex(exits).to_numpy()
    ok = ~(np.isnan(e) | np.isnan(x))
    return pd.DataFrame(dict(entry=pd.DatetimeIndex(entries)[ok], exit=pd.DatetimeIndex(exits)[ok], side=side, gross=side * (x[ok] / e[ok] - 1), sides=2.0))


def btc_2123(df):
    days = pd.date_range(df.index[0].normalize(), df.index[-1].normalize(), freq="D")
    return fixed_trades(df, days + 21 * H, days + 23 * H, 1)


def highvol_flag(df):
    """True for a UTC day when the 720 hourly returns before 00:00 are more volatile than the median of that figure over the 365 days before."""
    r = df["close"].pct_change()
    v = r.rolling(720, min_periods=720).std()
    at_midnight = v[v.index.hour == 23]                                   # the bar stamped 23:00 closes at 00:00
    vd = pd.Series(at_midnight.to_numpy(), index=at_midnight.index.normalize() + pd.Timedelta(days=1))    # V(d), known at 00:00 of day d
    vd = vd.asfreq("D")
    med = vd.rolling(365, min_periods=365).median().shift(1)              # the 365 days before d, not d itself
    return (vd > med) & med.notna() & vd.notna()


def btc_2123_highvol(df):
    t = btc_2123(df)
    flag = highvol_flag(df)
    return t[flag.reindex(t["entry"].dt.normalize()).fillna(False).to_numpy()].reset_index(drop=True)


def spx_lunch(df):
    ny_days = pd.date_range(df.index[0].tz_convert(NY).normalize(), df.index[-1].tz_convert(NY).normalize(), freq="D")
    # ny_days are New York midnights; an hour on the wall clock is added before the time zone, so clock-change days come out right
    naive = ny_days.tz_localize(None)
    at = lambda h: (naive + pd.Timedelta(hours=h)).tz_localize(NY, ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")
    short = fixed_trades(df, at(11), at(12), -1)
    long_ = fixed_trades(df, at(12), at(14), 1)
    return pd.concat([short, long_]).sort_values("entry").reset_index(drop=True)


def sessions(df, start_hour, night_rule, day_rule, cost):
    """12-hour sessions. Day sessions start at start_hour UTC, night sessions 12 hours later. One row per session held.
    Rules: "long" or "reversal" (against the sign of the same session type one date earlier)."""
    o = df["open"]
    first = df.index[0].normalize() + start_hour * H
    starts = pd.date_range(first, df.index[-1] - 12 * H, freq="12h")
    p0, p1 = o.reindex(starts).to_numpy(), o.reindex(starts + 12 * H).to_numpy()
    R = p1 / p0 - 1
    is_day = np.asarray(starts.hour == start_hour)
    lag = np.r_[np.nan, np.nan, R[:-2]]                                    # the same session type, one date earlier
    rev = np.where(np.isnan(lag), 0.0, -np.sign(lag))
    z = np.where(is_day, 1.0 if day_rule == "long" else rev, 1.0 if night_rule == "long" else rev)
    z = np.where(np.isnan(R), 0.0, z)                                      # a session with a missing bar is not held
    q = np.abs(z - np.r_[0.0, z[:-1]])
    Rz = np.nan_to_num(R)
    return pd.DataFrame(dict(entry=starts, exit=starts + 12 * H, side=z, gross=z * Rz, sides=q, raw=Rz))[z != 0].reset_index(drop=True)


def trades_of(rule, df):
    c = costs.COST[rule["market"]]
    if rule["name"] == "btc_2123":
        return btc_2123(df)
    if rule["name"] == "btc_2123_highvol":
        return btc_2123_highvol(df)
    if rule["name"] == "spx_lunch":
        return spx_lunch(df)
    if rule["name"] == "btc_sessions":
        return sessions(df, 8, "reversal", "reversal", c)
    if rule["name"] == "eth_sessions":
        return sessions(df, 5, "long", "reversal", c)
    raise ValueError(rule["name"])


def net(t, cost, mult=1.0):
    """Return after costs. Fixed trades pay two sides. Sessions pay the paper's way: (1 + z R)(1 - c Q) - 1."""
    if "raw" in t.columns:
        return (1 + t["gross"]) * (1 - mult * cost * t["sides"]) - 1
    return t["gross"] - mult * cost * t["sides"]


# ---------------------------------------------------------------- statistics

def stats(t, cost):
    if len(t) == 0:
        return dict(trades=0)
    r, r2, r0 = net(t, cost).to_numpy(), net(t, cost, 2.0).to_numpy(), t["gross"].to_numpy()
    sd = r.std(ddof=1) if len(r) > 1 else float("nan")
    wins, losses = r[r > 0].sum(), -r[r < 0].sum()
    return dict(trades=int(len(r)), avg_pct=float(r.mean() * 100), t=float(r.mean() / sd * np.sqrt(len(r))) if sd > 0 else float("nan"),
                pf=float(wins / losses) if losses > 0 else float("inf"), win_rate=float((r > 0).mean()),
                avg_pct_before_costs=float(r0.mean() * 100), t_before_costs=float(r0.mean() / r0.std(ddof=1) * np.sqrt(len(r0))) if len(r0) > 1 and r0.std(ddof=1) > 0 else float("nan"),
                avg_pct_double_cost=float(r2.mean() * 100), total_pct=float(r.sum() * 100), first=str(t["entry"].iloc[0]), last=str(t["entry"].iloc[-1]))


def checks(st):
    ok = st["trades"] > 0
    return {f"at least {NEED['trades']} trades": st["trades"] >= NEED["trades"],
            f"average above zero with t-stat >= {NEED['t']}": ok and st["avg_pct"] > 0 and st["t"] >= NEED["t"],
            f"profit factor >= {NEED['pf']}": ok and st["pf"] >= NEED["pf"],
            "average above zero at double cost": ok and st["avg_pct_double_cost"] > 0}


def study(frames):
    out = dict(study=13, rules=[])
    for rule in RULES:
        df = frames[rule["market"]]
        cost = costs.COST[rule["market"]]
        t = trades_of(rule, df)
        cut = pd.Timestamp(rule["judged_from"], tz="UTC")
        after, before = t[t["entry"] >= cut], t[t["entry"] < cut]
        st = stats(after, cost); ch = checks(st)
        years = {str(y): stats(g, cost) for y, g in after.groupby(after["entry"].dt.year)}
        out["rules"].append(dict(name=rule["name"], market=rule["market"], source=rule["source"], judged_from=rule["judged_from"], cost_per_side=cost,
                                 after=st, checks=ch, verdict="PASS" if all(ch.values()) else "REJECT", years=years,
                                 before_publication_reported_only=stats(before, cost)))
    return out


# ---------------------------------------------------------------- made-up prices and checks

def made_up(start, days, seed, weekdays_only=False):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, periods=days * 24, freq="1h", tz="UTC")
    if weekdays_only:
        idx = idx[idx.dayofweek < 5]
    c = 1000 * np.exp(np.cumsum(rng.normal(0, 0.004, len(idx))))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame(dict(open=o, high=np.maximum(o, c) * 1.001, low=np.minimum(o, c) * 0.999, close=c, volume=1.0), index=idx.rename("time"))


def check():
    # 1. times: prices that spell out their own bar time, so a wrong bar shows at once
    idx = pd.date_range("2025-01-01", periods=24 * 400, freq="1h", tz="UTC")
    clock = pd.DataFrame(dict(open=1000.0 + np.arange(len(idx))), index=idx)
    clock["close"] = clock["open"] + 1.0                                    # open of bar k is 1000 + k hours
    t = btc_2123(clock)
    assert (t["entry"].dt.hour == 21).all() and (t["exit"].dt.hour == 23).all() and np.allclose((t["gross"] + 1) * (1000 + 21 + 24 * np.arange(len(t))), 1000 + 23 + 24 * np.arange(len(t)))
    s = spx_lunch(clock)
    eny, xny = s["entry"].dt.tz_convert(NY), s["exit"].dt.tz_convert(NY)
    sh, lg = s["side"] < 0, s["side"] > 0
    assert (eny[sh].dt.hour == 11).all() and (xny[sh].dt.hour == 12).all() and (eny[lg].dt.hour == 12).all() and (xny[lg].dt.hour == 14).all()
    jan = s[(s["entry"].dt.date == datetime.date(2025, 1, 15)) & sh]; jul = s[(s["entry"].dt.date == datetime.date(2025, 7, 15)) & sh]
    assert jan["entry"].dt.hour.iloc[0] == 16 and jul["entry"].dt.hour.iloc[0] == 15          # 11:00 New York is 16:00 UTC in winter, 15:00 in summer
    assert abs(net(jan, 0.001).iloc[0] - (jan["gross"].iloc[0] - 0.002)) < 1e-15 and jan["gross"].iloc[0] < 0   # a short loses when price rises; two sides of cost

    # 2. the high-volatility flag against a slow version that sees only bars before 00:00 of the day
    m = made_up("2021-04-21", 900, 3)
    flag = highvol_flag(m)
    r = m["close"].pct_change()
    def v_slow(day):
        past = r[r.index < day]                                              # returns of bars that have closed by 00:00
        return past.iloc[-720:].std() if len(past) >= 720 else np.nan
    for day in pd.date_range("2022-08-01", periods=30, freq="9D", tz="UTC"):
        prev = [v_slow(day - pd.Timedelta(days=k)) for k in range(1, 366)]
        want = (not np.isnan(prev).any()) and v_slow(day) > np.median(prev)
        assert bool(flag.get(day, False)) == bool(want), day
    cut = m[m.index < pd.Timestamp("2023-01-10", tz="UTC")]
    assert highvol_flag(cut).equals(flag[flag.index <= cut.index[-1].normalize() + pd.Timedelta(days=1)].astype(bool)) or \
        (highvol_flag(cut) == flag.reindex(highvol_flag(cut).index)).all()                                   # later bars do not change earlier flags

    # 3. sessions against a plain loop, and the paper's cost formula
    for hour, nr, dr in ((8, "reversal", "reversal"), (5, "long", "reversal")):
        s = sessions(m, hour, nr, dr, 0.0005)
        o = m["open"]; rows = []; prev_z = 0.0; hist = {}
        k0 = m.index[0].normalize() + hour * H; k = 0
        while k0 + 12 * H * (k + 1) <= m.index[-1]:
            a = k0 + 12 * H * k; b = a + 12 * H
            R = o.get(b, np.nan) / o.get(a, np.nan) - 1
            day = a.hour == hour
            lagR = hist.get(k - 2, np.nan)
            rule = dr if day else nr
            z = 1.0 if rule == "long" else (0.0 if np.isnan(lagR) else -np.sign(lagR))
            if np.isnan(R): z = 0.0
            if z != 0: rows.append((a, z, z * R, abs(z - prev_z)))
            prev_z = z; hist[k] = R; k += 1
        assert len(rows) == len(s), (len(rows), len(s))
        assert all(s["entry"].iloc[i] == rows[i][0] and s["side"].iloc[i] == rows[i][1] and abs(s["gross"].iloc[i] - rows[i][2]) < 1e-12 and s["sides"].iloc[i] == rows[i][3] for i in range(len(rows)))
        n = net(s, 0.0005)
        assert abs(n.iloc[5] - ((1 + s["gross"].iloc[5]) * (1 - 0.0005 * s["sides"].iloc[5]) - 1)) < 1e-15
        later = m.copy(); later.iloc[len(m) // 2:, later.columns.get_loc("open")] *= 1.37                    # change the future
        s2 = sessions(later, hour, nr, dr, 0.0005)
        early = s["exit"] <= m.index[len(m) // 2 - 1]
        assert (s2["side"].to_numpy()[:early.sum()] == s["side"].to_numpy()[:early.sum()]).all()
    print("OK: bar times in winter and summer, the volatility flag, the session positions and costs (made-up prices)")


def main():
    if "--check" in sys.argv:
        return check()
    if "--dryrun" in sys.argv:
        frames = {"BTCUSD": made_up("2021-04-21", 2040, 1), "ETHUSD": made_up("2021-04-21", 2040, 2), "SPX500": made_up("2021-04-21", 2040, 3, weekdays_only=True)}
        for r in study(frames)["rules"]:
            a = r["after"]
            print(f"made-up prices: {r['name']:17s} {a['trades']:5d} trades, average {a['avg_pct']:+.4f}% ({a['avg_pct_before_costs']:+.4f}% before costs), t {a['t']:+.2f}, {r['verdict']}")
        return
    if os.path.exists(RESULTS):
        sys.exit("Study 13 has already run. Its results are in " + RESULTS)
    out = study({m: load(m) for m in ("BTCUSD", "ETHUSD", "SPX500")})
    out["run_on"] = str(datetime.date.today())
    json.dump(out, open(RESULTS, "w"), indent=1)
    for r in out["rules"]:
        a, b = r["after"], r["before_publication_reported_only"]
        print(f"{r['verdict']:6s} {r['name']:17s} after {r['judged_from']}: {a['trades']} trades, average {a['avg_pct']:+.4f}% ({a['avg_pct_before_costs']:+.4f}% before costs, t {a['t_before_costs']:+.2f}), "
              f"PF {a['pf']:.2f}, t {a['t']:+.2f}, double cost {a['avg_pct_double_cost']:+.4f}% | before: {b.get('trades', 0)} trades, {b.get('avg_pct_before_costs', float('nan')):+.4f}% before costs")
        print("        years:", {y: (s["trades"], round(s["avg_pct"], 4), round(s["avg_pct_before_costs"], 4)) for y, s in r["years"].items()})


if __name__ == "__main__":
    main()
