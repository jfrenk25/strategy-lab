"""MadCharts "Baseline": the strategy as taught and a 4,800-setting scan per market. Rules: RULES.md in this folder. One real run.
    python3 baseline_study.py --check | --dryrun | (no argument: the one real run)"""
import sys, os, json, itertools
import numpy as np, pandas as pd
from scipy.stats import norm
import baseline_engine as E, baseline_data as data

HERE = os.path.dirname(os.path.abspath(__file__))
TF, KIND, LEN, PAIR, CTX, STOP, EXIT = [5, 15, 30, 60], ["ema", "sma"], [20, 50, 100, 200], list(E.PAIRS), E.CTXS, ["flip", "structure"], list(E.EXITS)
COLS = ["tf", "kind", "length", "fast", "context", "stop", "exit"]
GRID = list(itertools.product(TF, KIND, LEN, PAIR, CTX, STOP, EXIT))
TAUGHT = (15, "ema", 50, "9/18", "both", "flip", "his")
START, SPLIT = "2021-07-01", "2024-01-01"
OUT = ["entry", "exit", "side", "net", "gross", "net2", "risk", "how"]


def pf(x): l = -x[x < 0].sum(); return float(x[x > 0].sum() / l) if l > 0 else float("inf")
def tstat(x): return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else float("nan")


def daily(M, t, col=3):
    """R per trading day of entry."""
    d = M.day[t[:, 0].astype(int)]; u, inv = np.unique(d, return_inverse=True); return u, np.bincount(inv, t[:, col]) if len(t) else np.array([])


def stats(M, t):
    if len(t) < 3: return dict(trades=len(t), days=0, win=np.nan, pf=np.nan, pf_gross=np.nan, avg=np.nan, avg_gross=np.nan, t=np.nan, t_gross=np.nan, day2=np.nan, total=float(t[:, 3].sum()), total_gross=float(t[:, 4].sum()))
    _, n = daily(M, t); _, g = daily(M, t, 4); _, n2 = daily(M, t, 5)
    return dict(trades=len(t), days=len(n), win=float((t[:, 3] > 0).mean()), pf=pf(t[:, 3]), pf_gross=pf(t[:, 4]), avg=float(t[:, 3].mean()), avg_gross=float(t[:, 4].mean()),
                t=tstat(n), t_gross=tstat(g), day2=float(n2.mean()), total=float(t[:, 3].sum()), total_gross=float(t[:, 4].sum()))


def full(M, t):
    s = stats(M, t); y = M.t[t[:, 0].astype(int)].year; s["years"] = {int(k): float(t[y == k, 3].sum()) for k in np.unique(y)}
    s["buys"], s["sells"] = stats(M, t[t[:, 2] == 0]), stats(M, t[t[:, 2] == 1]); cum = np.r_[0, t[:, 3].cumsum()]; s["max_dd"] = float((np.maximum.accumulate(cum) - cum).max())
    s["hold_min_median"] = float(np.median(t[:, 1] - t[:, 0])); s["top10"] = float(np.sort(t[:, 3])[-10:].sum()); s["how"] = {k: float((t[:, 7] == i).mean()) for i, k in enumerate(("stop", "target", "rule", "time"))}
    return s


def at(M, day): return int(np.searchsorted(M.t, pd.Timestamp(day, tz="America/New_York").tz_convert("UTC")))


def one(M, s, lo, hi):
    tf, kind, n, pair, ctx, stop, ex = s
    return E.run(M, E.get_signals(M, tf, kind, n, pair, ctx), tf, kind, n, pair, stop, ex, lo, hi)


def scan(M, lo, hi, reps=2000, seed=20261216):
    days = np.unique(M.day[lo:hi]); rows, mat = [], np.full((len(days), len(GRID)), np.nan, np.float32); j = 0
    for tf, kind, n, pair, ctx in itertools.product(TF, KIND, LEN, PAIR, CTX):
        sig = E.get_signals(M, tf, kind, n, pair, ctx)
        for stop, ex in itertools.product(STOP, EXIT):
            t = E.run(M, sig, tf, kind, n, pair, stop, ex, lo, hi); rows.append(dict(zip(COLS, (tf, kind, n, pair, ctx, stop, ex))) | stats(M, t))
            u, v = daily(M, t); mat[np.searchsorted(days, u), j] = v; j += 1
    R = pd.DataFrame(rows); T = dict(zip(GRID, R.t)); nb = []
    for s in GRID:
        i, j = TF.index(s[0]), LEN.index(s[2])
        nb.append(np.mean([T[(TF[a], s[1], LEN[b]) + s[3:]] for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)) if 0 <= a < 4 and 0 <= b < 4]))
    R["neighbours_t"] = nb; R["through"] = (R.trades >= 150) & (R.t >= 2) & (R.pf >= 1.10) & (R.day2 > 0) & (R.neighbours_t > 0)
    use = (R.trades >= 150).to_numpy(); X = mat[:, use].astype(float); on = ~np.isnan(X); X0 = np.where(on, X - np.nanmean(X, 0), 0)
    W = np.random.default_rng(seed).multinomial(len(X), np.full(len(X), 1 / len(X)), size=reps).astype(float)
    k = W @ on; m1 = W @ X0 / k; m2 = W @ X0 ** 2 / k; best = np.nanmax(m1 / np.sqrt((m2 - m1 ** 2) / (k - 1)), axis=1); top = float(R.t[use].max())
    return R, dict(settings_150_trades=int(use.sum()), best_t=top, luck_beats_best=float((best >= top).mean()), luck_median=float(np.median(best)), luck_95=float(np.quantile(best, .95)))


def picks(R):
    got, seen = [], set()
    for r in R[R.through].sort_values("t", ascending=False).itertuples():
        if (r.tf, r.exit) in seen: continue
        seen.add((r.tf, r.exit)); got.append(r)
        if len(got) == 5: break
    return got


def checks(s, tbar, trades=None, days=None, years=4):
    c = {}
    if days: c[f"{days} traded days"] = s["days"] >= days
    if trades: c[f"{trades} trades"] = s["trades"] >= trades
    return c | {f"t {tbar:.2f}": s["t"] >= tbar, "profit factor 1.15": s["pf"] >= 1.15, "above zero at double cost": s["day2"] > 0, f"{years} positive years": sum(v > 0 for v in s["years"].values()) >= years,
                "buys and sells above zero": s["buys"]["total"] > 0 and s["sells"]["total"] > 0}


def real():
    res = os.path.join(HERE, "result.json")
    if os.path.exists(res): sys.exit("Already run: " + res)
    out, Ms, P = {}, {}, {}
    for name, f in (("gold", data.gold), ("nq", data.nq)):
        M = Ms[name] = E.Market(f(), E.RATE[name]); lo, mid, hi = at(M, START), at(M, SPLIT), len(M.t)
        t = one(M, TAUGHT, lo, hi); s = full(M, t); c = checks(s, 2.58, days=150)
        pd.DataFrame(t, columns=OUT).assign(time=M.t[t[:, 0].astype(int)], out=M.t[t[:, 1].astype(int)]).to_csv(os.path.join(HERE, f"taught_{name}.csv.gz"), index=False)
        R, luck = scan(M, lo, mid); R.to_csv(os.path.join(HERE, f"scan_{name}.csv.gz"), index=False); P[name] = picks(R)
        out[name] = dict(taught=s, checks=c, verdict="PASS" if all(c.values()) else "FAIL", luck=luck, through=int(R.through.sum()), confirm=[])
    k = sum(map(len, P.values())); bar = float(norm.ppf(1 - 0.01 / max(k, 1))); out["confirmed_settings"], out["confirm_t"] = k, bar
    for name, pk in P.items():
        M = Ms[name]
        for r in pk:
            x = tuple(getattr(r, c) for c in COLS); s = full(M, one(M, x, at(M, SPLIT), len(M.t))); c = checks(s, bar, trades=100, years=2)
            out[name]["confirm"].append(dict(setting=x, scan=dict(trades=r.trades, t=r.t, pf=r.pf, avg=r.avg), stats=s, checks=c, verdict="PASS" if all(c.values()) else "FAIL"))
    js = lambda x: x.item() if hasattr(x, "item") else str(x)
    json.dump(out, open(res, "w"), indent=1, default=js); print(json.dumps(out, indent=1, default=js))


# ------------------------------------------------------------------ made-up prices and checks
def made_up(days=700, seed=1, sd=0.6, steps=20, start=1800.0):
    rng = np.random.default_rng(seed); idx = pd.date_range("2021-01-03 18:00", periods=days * 1440, freq="1min", tz="America/New_York"); h, w = idx.hour, idx.dayofweek
    idx = idx[~((h == 17) | ((w == 4) & (h >= 17)) | (w == 5) | ((w == 6) & (h < 18)))]; n = len(idx)
    p = start + np.cumsum(rng.normal(0, sd / np.sqrt(steps), n * steps)).reshape(n, steps); o = np.r_[start, p[:-1, -1]]
    return pd.DataFrame(dict(open=o, high=np.maximum(o, p.max(1)), low=np.minimum(o, p.min(1)), close=p[:, -1], off=0.0), index=idx.tz_convert("UTC"))


def check():
    # exits on hand-built minutes: entry at minute 1 (price 100), stop 98, so 1R = 2. Bars of one minute, no costs unless said.
    def sim(bars, xk, side=0, hi0=np.nan, hi1=np.nan, trail=None, htf=None, rate=0.0, stop=98.0):
        a = np.array([[100, 100, 100, 100]] + bars, float); n = len(a); q = 1 if side == 0 else -1
        O, H, L, C = (np.stack([x, x]) for x in a.T); ctx = np.full((2, 5, n), np.nan); ctx[:, 0, :] = hi0; ctx[:, 1, :] = hi1; ids = np.arange(n)
        out = np.empty((3, 8)); k = E.simulate(np.array([[0, side, stop, stop]], float), 1, 0, xk, O, H, L, C, np.full(n, 0.0 if side == 0 else 0.0), ids, ids, O, L, C,
                                              np.full(n, -1e9) * q if trail is None else np.array(trail, float) * q, np.full(n, np.nan) if htf is None else np.array(htf, float) * q, ctx, rate, 0, n, out)
        return [tuple(np.round(r[[1, 4, 7]], 6)) for r in out[:k]], out[:k]
    F = [100, 101, 99, 100]
    assert sim([F, [100, 104, 99, 103]], 2)[0] == [(2, 2.0, 1)]                                  # 2R target
    assert sim([F, [100, 104, 98, 103]], 2)[0] == [(2, -1.0, 0)]                                 # both in one minute: the stop
    assert sim([F, [97, 99, 96, 98]], 2)[0] == [(2, -1.5, 0)]                                    # gap through the stop
    assert sim([F, [100, 103, 99, 101], [101, 102, 100, 101]], 5)[0] == [(3, 0.5, 3)]            # still open at the end of the data
    assert sim([F, [100, 103, 99, 101], [102, 105, 101, 104]], 9, trail=[0, 0, 102, 0])[0] == [(3, 1.0, 2)]   # bar closes under the line, out at the next open
    # his scale-out: 25% at 102, 25% at 104, then breakeven on the rest
    r = sim([F, [100, 102, 99, 102], [102, 104, 101, 103], [103, 103, 99, 100]], 0, hi0=102, hi1=104)[0]; assert r == [(4, 0.25 * 1 + 0.25 * 2, 0)], r
    # both levels behind the entry: all of it runs to the higher baseline test (touched at 104), then out under the first bearish bar's low
    r = sim([F, [100, 104, 100, 104], [104, 106, 103, 105], [105, 105, 103, 104], [104, 104, 102, 103]], 0, hi0=90, hi1=90, htf=[104] * 6)[0]; assert r == [(5, 1.5, 2)], r
    r = sim([F, [100, 103, 99, 102], [102, 103, 97, 98]], 0, hi0=90, hi1=90, htf=[101] * 4)[0]; assert r == [(3, -1.0, 0)], r   # a test below 1R does not count
    c = sim([F, [100, 104, 99, 103]], 2, rate=0.001)[1][0]; assert abs(c[3] - (4 - 0.2 - 0.0) / 2) < 0.06 and abs(c[4] - c[3] - 0.001 * 204 / 2) < 1e-9 and abs(c[4] - c[5] - 0.002 * 204 / 2) < 1e-9
    c = sim([F, [100, 101, 97, 98]], 2, rate=0.001)[1][0]; assert abs(c[4] - c[3] - 0.001 * (100 + 2 * 98) / 2) < 1e-9
    assert len(sim([F, [100, 104, 99, 103]], 2, rate=0.004)[0]) == 0                             # costs over a third of the risk: no trade
    # look-ahead: change every price after a trade's exit; nothing up to then may move. Upside-down prices: buys and sells swap.
    d = made_up(120, 4); M = E.Market(d, 5e-5); rng = np.random.default_rng(1)
    for s in (TAUGHT, (5, "sma", 20, "5/13", "slope", "structure", "trail"), (30, "ema", 100, "none", "sessions", "flip", "3R"), (60, "ema", 20, "9/18", "none", "structure", "his")):
        t = one(M, s, 0, len(d)); assert len(t) > 8, (s, len(t))
        for j in rng.choice(len(t) - 2, 3, replace=False):
            x = int(t[j, 1]); a = d.copy(); z = np.arange(len(a)) > x; a.loc[z, ["open", "high", "low", "close"]] += rng.normal(0, 8, (z.sum(), 1)); hi = a[["open", "high", "low", "close"]].max(axis=1); a["high"] = hi
            u = one(E.Market(a, 5e-5), s, 0, len(d)); assert np.allclose(u[:j + 1], t[:j + 1]), (s, j)
        f = pd.DataFrame(dict(open=3600 - d.open, high=3600 - d.low, low=3600 - d.high, close=3600 - d.close, off=0.0)); u = one(E.Market(f, 0.0), s, 0, len(d)); v = one(E.Market(d, 0.0), s, 0, len(d))
        assert len(u) == len(v) and np.allclose(u[:, [0, 1, 3]], v[:, [0, 1, 3]]) and (u[:, 2] == 1 - v[:, 2]).all(), s
    print("CHECKS PASSED")


def dry():
    for seed in (1, 2, 3):
        M = E.Market(made_up(700, seed), E.RATE["gold"]); lo = at(M, START); t = one(M, TAUGHT, lo, len(M.t)); s = stats(M, t); R, luck = scan(M, lo, len(M.t), 300); q = R[R.trades >= 150]
        print(f"seed {seed}: taught {s['trades']} trades, {s['avg_gross']:+.3f}R before costs, t {s['t_gross']:+.2f}; after {s['avg']:+.3f}R | scan: mean before-cost {q.avg_gross.mean():+.4f}R, mean t {q.t_gross.mean():+.2f}, through {R.through.sum()}, best t {luck['best_t']:.2f}, luck beats it {luck['luck_beats_best']:.0%}", flush=True)


if __name__ == "__main__":
    check() if "--check" in sys.argv else dry() if "--dryrun" in sys.argv else real()
