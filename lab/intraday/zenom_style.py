"""Study 14: a dip-buy and an overnight hold on index futures, June 2010 to April 2021. Two rules, one run.

Run from the repo root:
    python lab/intraday/zenom_style.py --check     # prices by clock time, the dip-buy against a plain loop, look-ahead; made-up prices only
    python lab/intraday/zenom_style.py --dryrun    # the whole study on made-up prices with no edge; nothing is written
    python lab/intraday/zenom_style.py             # the one real run; refuses to run a second time

The rules are in LAB_RULES.md under "Study 14". They were written and pushed before either rule ran on these bars.
"The price at hour h" (New York time) is the close of the hourly bar stamped h - 1.
"""
import sys, os, json, datetime
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.join(HERE, "..")
sys.path.insert(0, LAB)
import costs

RESULTS = os.path.join(HERE, "zenom_style_results.json")
NY = "America/New_York"
FIRST, LAST = "2010-06-07", "2021-04-21"
INDICES = ("NAS100", "SPX500", "USA30")
NEED = dict(trades=100, t=1.96, pf=1.15, beat=95.0)


def load(m, name="long_adj"):
    df = pd.read_csv(os.path.join(LAB, "data_fut", f"{m}_fut_1h_{name}.csv.gz" if name else f"{m}_fut_1h.csv.gz"), parse_dates=["time"]).set_index("time")
    return df


def clock_prices(df):
    """One row per New York weekday: the prices at 09:00, 10:00 and 16:00 (closes of the bars stamped 08:00, 09:00, 15:00), and the contract."""
    ny = df.index.tz_convert(NY)
    d = pd.DataFrame(dict(day=ny.tz_localize(None).normalize(), hour=ny.hour, close=df["close"].to_numpy(),
                          contract=df["contract"].to_numpy() if "contract" in df.columns else 0))
    d = d[(ny.dayofweek < 5)]
    out = pd.DataFrame(index=sorted(d["day"].unique()))
    for label, h in (("p09", 8), ("p10", 9), ("p16", 15)):
        s = d[d["hour"] == h].drop_duplicates("day", keep="last").set_index("day")
        out[label] = s["close"]
        if label == "p16":
            out["contract"] = s["contract"]
    return out


# ---------------------------------------------------------------- rule 1: dip-buy

def cutler_rsi(close, n=3):
    d = pd.Series(np.asarray(close, float)).diff()
    up, dn = d.clip(lower=0).rolling(n).sum(), (-d.clip(upper=0)).rolling(n).sum()
    tot = up + dn
    return np.where(tot > 0, 100 * up / tot, 50.0) + np.where(tot.isna(), np.nan, 0.0)


def dip_buy(days):
    """days: frame with p10 and p16 on days that have both. Returns one row per trade."""
    c, o, idx = days["p16"].to_numpy(), days["p10"].to_numpy(), days.index
    k = cutler_rsi(c, 3)
    rows, t, n = [], 4, len(c)
    while t < n - 2:
        if k[t] < 10:
            u = t + 1
            while u < n and not (c[u] > c[u - 1]):
                u += 1
            if u + 1 >= n:
                break
            rows.append(dict(entry=idx[t + 1], exit=idx[u + 1], gross=o[u + 1] / o[t + 1] - 1, held=u - t))
            t = u + 1
            continue
        t += 1
    return pd.DataFrame(rows)


def random_timing(days, trades, n=1000, seed=11):
    """Share of copies beaten: same number of trades and holding lengths, entries on random days."""
    o = days["p10"].to_numpy(); rng = np.random.default_rng(seed)
    held = trades["held"].to_numpy()
    actual = trades["gross"].sum()
    tot = np.empty(n)
    for i in range(n):
        e = rng.integers(0, len(o) - held.max() - 1, len(held))
        tot[i] = (o[e + held] / o[e] - 1).sum()
    return float((tot < actual).mean() * 100)


# ---------------------------------------------------------------- rule 2: overnight

def overnight(per_market, exit_col="p09"):
    """per_market: {market: clock-price frame}. Returns one row per night: the average over markets, plus each market's gross."""
    cols = {}
    for m, d in per_market.items():
        nxt = d[exit_col].shift(-1)
        same = (d["contract"].shift(-1) == d["contract"]) | (d["contract"] == 0)
        g = (nxt / d["p16"] - 1).where(same)
        g.index = d.index
        cols[m] = g
    g = pd.DataFrame(cols).dropna(how="all")
    cost = pd.Series({m: 2 * costs.COST[m] for m in per_market})
    net = g.sub(cost, axis=1)
    day = pd.DataFrame({m: (d["p16"] / d["p09"] - 1) for m, d in per_market.items()}).shift(-1)     # 09:00 to 16:00 on the day the night ends
    return pd.DataFrame(dict(gross=g.mean(axis=1), net=net.mean(axis=1), net2=g.sub(2 * cost, axis=1).mean(axis=1),
                             day_session=day.reindex(g.index).where(g.notna()).mean(axis=1))), g


def night_vs_day(night, day, n=1000, seed=13):
    """Does the night pay more per unit of risk than the day part? Mean over variance of each, and the share of
    resamples of days in which the night's is higher. A market that just drifts up gives about 50%, whatever the
    lengths of the two parts, because drift and variance both grow with time."""
    rng = np.random.default_rng(seed)
    ratio = lambda x: x.mean() / x.var(ddof=1)
    hits = 0
    for _ in range(n):
        i = rng.integers(0, len(night), len(night))
        hits += ratio(night[i]) > ratio(day[i])
    return (float(ratio(night)), float(ratio(day))), float(hits / n * 100)


# ---------------------------------------------------------------- statistics

def stats(net, gross, net2):
    r, r0, r2 = np.asarray(net, float), np.asarray(gross, float), np.asarray(net2, float)
    if len(r) == 0:
        return dict(trades=0)
    sd = r.std(ddof=1) if len(r) > 1 else float("nan")
    run = np.cumsum(r)
    return dict(trades=int(len(r)), avg_pct=float(r.mean() * 100), t=float(r.mean() / sd * np.sqrt(len(r))) if sd > 0 else float("nan"),
                pf=float(r[r > 0].sum() / -r[r < 0].sum()) if (r < 0).any() else float("inf"), win_rate=float((r > 0).mean()),
                avg_pct_before_costs=float(r0.mean() * 100), avg_pct_double_cost=float(r2.mean() * 100), total_pct=float(r.sum() * 100),
                worst_pct=float(r.min() * 100), largest_fall_pct=float((run - np.maximum.accumulate(np.r_[0.0, run])[1:]).min() * 100))


def by_year(index, net, gross, net2):
    df = pd.DataFrame(dict(net=np.asarray(net), gross=np.asarray(gross), net2=np.asarray(net2)), index=pd.DatetimeIndex(index))
    return {str(y): {k: v for k, v in stats(g["net"], g["gross"], g["net2"]).items() if k in ("trades", "avg_pct", "total_pct", "avg_pct_before_costs")}
            for y, g in df.groupby(df.index.year)}


def window(d):
    return d[(d.index >= pd.Timestamp(FIRST)) & (d.index < pd.Timestamp(LAST))]


def study(frames, recent=None):
    out = dict(study=14, period=f"{FIRST} to {LAST} (exclusive)")
    cp = {m: window(clock_prices(frames[m])) for m in INDICES}

    # rule 1
    d = cp["NAS100"].dropna(subset=["p10", "p16"])
    tr = dip_buy(d)
    c = costs.COST["NAS100"]
    net, net2 = tr["gross"] - 2 * c, tr["gross"] - 4 * c
    st = stats(net, tr["gross"], net2)
    st["avg_days_held"] = float(tr["held"].mean()); st["share_of_days_in_market"] = float(tr["held"].sum() / len(d))
    beat = random_timing(d, tr)
    ch = {f"at least {NEED['trades']} trades": st["trades"] >= NEED["trades"],
          f"average above zero with t-stat >= {NEED['t']}": st["avg_pct"] > 0 and st["t"] >= NEED["t"],
          f"profit factor >= {NEED['pf']}": st["pf"] >= NEED["pf"],
          "average above zero at double cost": st["avg_pct_double_cost"] > 0,
          "beats 95% of random-timing copies": beat >= NEED["beat"]}
    out["nq_dip_buy"] = dict(stats=st, beats_random_timing_pct=beat, checks=ch, verdict="PASS" if all(ch.values()) else "REJECT",
                             years=by_year(tr["exit"], net, tr["gross"], net2), index_change_pct=float((d["p16"].iloc[-1] / d["p16"].iloc[0] - 1) * 100))

    # rule 2
    on, each = overnight({m: cp[m].dropna(subset=["p16"]) for m in INDICES})
    on = on.dropna(subset=["gross"])
    st = stats(on["net"], on["gross"], on["net2"])
    both = on[["gross", "day_session"]].dropna()
    nd_stat, nd_share = night_vs_day(both["gross"].to_numpy(), both["day_session"].to_numpy())
    ch = {f"at least {NEED['trades']} nights": st["trades"] >= NEED["trades"],
          f"average above zero with t-stat >= {NEED['t']}": st["avg_pct"] > 0 and st["t"] >= NEED["t"],
          f"profit factor >= {NEED['pf']}": st["pf"] >= NEED["pf"],
          "average above zero at double cost": st["avg_pct_double_cost"] > 0,
          "night pays more per unit of risk than the day part (95% of resamples)": nd_share >= NEED["beat"]}
    on10, _ = overnight({m: cp[m].dropna(subset=["p16"]) for m in INDICES}, "p10")
    on10 = on10.dropna(subset=["gross"])
    out["overnight"] = dict(stats=st, night_vs_day=dict(share_of_resamples_night_better_pct=nd_share, night_mean_over_variance=nd_stat[0], day_mean_over_variance=nd_stat[1],
                                              avg_day_part_pct=float(both["day_session"].mean() * 100), avg_night_pct_before_costs=float(both["gross"].mean() * 100)),
                            checks=ch, verdict="PASS" if all(ch.values()) else "REJECT", years=by_year(on.index, on["net"], on["gross"], on["net2"]),
                            exit_at_1000_reported_only=stats(on10["net"], on10["gross"], on10["net2"]),
                            each_market_reported_only={m: stats(each[m].dropna() - 2 * costs.COST[m], each[m].dropna(), each[m].dropna() - 4 * costs.COST[m]) for m in INDICES})
    if recent is not None:
        r = clock_prices(recent)
        r = r[r.index >= pd.Timestamp("2021-04-21")]
        onr, _ = overnight({"NAS100": r.dropna(subset=["p16"])})
        onr = onr.dropna(subset=["gross"])
        out["overnight"]["nasdaq_from_2021_reported_only"] = dict(stats=stats(onr["net"], onr["gross"], onr["net2"]), years=by_year(onr.index, onr["net"], onr["gross"], onr["net2"]))
    return out


# ---------------------------------------------------------------- made-up prices and checks

def made_up(days=1500, seed=1, drift=0.0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2012-01-02 00:00", periods=days * 24, freq="1h", tz="UTC")
    c = 5000 * np.exp(np.cumsum(rng.normal(drift, 0.002, len(idx))))
    return pd.DataFrame(dict(open=np.r_[c[0], c[:-1]], high=c * 1.001, low=c * 0.999, close=c, volume=1.0, contract=1), index=idx.rename("time"))


def check():
    # 1. clock prices in winter and summer: a series whose close is its own bar number
    idx = pd.date_range("2015-01-01", periods=24 * 400, freq="1h", tz="UTC")
    df = pd.DataFrame(dict(close=np.arange(len(idx), dtype=float), contract=1), index=idx)
    cp = clock_prices(df)
    for day, utc16 in (("2015-01-14", 21), ("2015-07-15", 20)):                       # 16:00 New York is 21:00 UTC in winter, 20:00 in summer
        want = df.loc[pd.Timestamp(day, tz="UTC") + pd.Timedelta(hours=utc16 - 1), "close"]      # the bar stamped an hour before closes at 16:00
        assert cp.loc[pd.Timestamp(day), "p16"] == want, day
        assert cp.loc[pd.Timestamp(day), "p16"] - cp.loc[pd.Timestamp(day), "p10"] == 6 and cp.loc[pd.Timestamp(day), "p10"] - cp.loc[pd.Timestamp(day), "p09"] == 1
    assert (cp.index.dayofweek < 5).all()

    # 2. the dip-buy against a plain day-by-day loop, and no look-ahead
    m = made_up(900, 5)
    d = clock_prices(m).dropna(subset=["p10", "p16"])
    tr = dip_buy(d)
    c, o = d["p16"].to_numpy(), d["p10"].to_numpy()
    rows, pos, t = [], None, 4
    for t in range(4, len(c) - 1):
        ch = np.diff(c[t - 3:t + 1]); up = ch[ch > 0].sum(); dn = -ch[ch < 0].sum()
        rsi = 100 * up / (up + dn) if up + dn > 0 else 50.0
        if pos is None:
            if rsi < 10 and t + 1 < len(c) - 1:
                pos = dict(entry_i=t + 1, wait=True)
        if pos is not None and t >= pos["entry_i"] and c[t] > c[t - 1] and t + 1 < len(c):
            rows.append((pos["entry_i"], t + 1)); pos = None
    assert len(tr) >= 20 and [(d.index.get_loc(a), d.index.get_loc(b)) for a, b in zip(tr["entry"], tr["exit"])] == rows[:len(tr)], (len(tr), len(rows))
    cut = d.iloc[:len(d) * 2 // 3]
    tr_cut = dip_buy(cut)
    assert tr_cut.equals(tr.iloc[:len(tr_cut)].reset_index(drop=True))               # cutting the future off does not change earlier trades

    # 3. overnight: 16:00 to the next weekday's 09:00, Friday to Monday included, a roll night left out
    on, each = overnight({"NAS100": cp})
    fri = pd.Timestamp("2015-01-16")
    assert abs(each.loc[fri, "NAS100"] - (cp.loc[pd.Timestamp("2015-01-19"), "p09"] / cp.loc[fri, "p16"] - 1)) < 1e-15
    assert abs(on.loc[fri, "net"] - (on.loc[fri, "gross"] - 2 * costs.COST["NAS100"])) < 1e-15
    cp2 = cp.copy(); cp2.loc[cp2.index >= pd.Timestamp("2015-03-10"), "contract"] = 2
    _, e2 = overnight({"NAS100": cp2})
    assert pd.Timestamp("2015-03-09") not in e2.index and pd.Timestamp("2015-03-10") in e2.index       # the night across the roll is left out
    print("OK: clock prices in winter and summer, the dip-buy against a plain loop with no look-ahead, overnight nights and roll nights (made-up prices)")


def main():
    if "--check" in sys.argv:
        return check()
    if "--dryrun" in sys.argv:
        global FIRST, LAST
        FIRST, LAST = "2012-01-02", "2100-01-01"
        for seed, drift in ((1, 0.0), (2, 0.0), (3, 0.00003)):
            out = study({m: made_up(1800, seed + i, drift) for i, m in enumerate(INDICES)})
            a, b = out["nq_dip_buy"], out["overnight"]
            print(f"made-up prices (hourly drift {drift}): dip-buy {a['stats']['trades']} trades, avg {a['stats']['avg_pct']:+.3f}%, t {a['stats']['t']:+.2f}, beats {a['beats_random_timing_pct']:.0f}% of random timing, {a['verdict']} | "
                  f"overnight {b['stats']['trades']} nights, avg {b['stats']['avg_pct']:+.4f}%, t {b['stats']['t']:+.2f}, night better in {b['night_vs_day']['share_of_resamples_night_better_pct']:.0f}% of resamples, {b['verdict']}")
        return
    if os.path.exists(RESULTS):
        sys.exit("Study 14 has already run. Its results are in " + RESULTS)
    out = study({m: load(m) for m in INDICES}, recent=load("NAS100", name=""))
    out["run_on"] = str(datetime.date.today())
    json.dump(out, open(RESULTS, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
