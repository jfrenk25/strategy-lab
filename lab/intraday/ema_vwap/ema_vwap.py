"""EMA + VWAP on Nasdaq futures: the posted rule and a 504-setting scan. Rules: RULES.md in this folder. One real run.

    python3 ema_vwap.py --check     hand-built days and a look-ahead test, made-up prices only
    python3 ema_vwap.py --dryrun    the posted rule and the scan on made-up prices with no edge
    python3 ema_vwap.py             the one real run; refuses to run twice
"""
import sys, os, json, itertools, datetime
import numpy as np, pandas as pd
from numba import njit
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.environ.get("LAB", os.path.join(HERE, "..", ".."))
sys.path.insert(0, LAB)
import costs
from tools import vwap as vw

NY = "America/New_York"
RATE = costs.COST["NAS100"]
EMAS, BARS, ANCHORS, CUTS, RULES = [5, 8, 11, 15, 21, 34, 50], [1, 2, 3, 5, 10, 15], ["rth", "session"], [720, 945], ["one_winner", "first_only", "no_limit"]
GRID = list(itertools.product(EMAS, BARS, ANCHORS, CUTS, RULES))
POSTED = (11, 3, "rth", 945, "one_winner")
START, SPLIT = np.datetime64("2021-05-03"), np.datetime64("2024-01-01")


@njit(cache=True)
def walk(c, e, v, nxt, last, k, cut, rule, rate, out):
    """Days x bars arrays at each bar's close. nxt = the next 1-minute open. Writes one row per trade, returns the count.
    Row: day, side, entry minute, exit minute, entry, exit, net %, gross %, net % at double cost."""
    n = 0
    nd, nb = c.shape
    for d in range(nd):
        pos, done, px, em = 0, False, 0.0, 0
        for i in range(nb):
            t = 570 + (i + 1) * k
            if i == nb - 1:
                if pos == 0:
                    break
                xp, leave = last[d], True
            else:
                xp, leave = nxt[d, i], pos != 0 and pos * (c[d, i] - e[d, i]) < 0
            if leave:
                g = pos * (xp - px); cst = rate * (px + xp)
                out[n] = np.array([d, pos, em, t, px, xp, 100 * (g - cst) / px, 100 * g / px, 100 * (g - 2 * cst) / px])
                n += 1
                pos = 0
                if rule == 1 or (rule == 0 and g - cst > 0):
                    done = True
            if i == nb - 1 or done:
                if done:
                    break
                continue
            if pos == 0 and t <= cut:
                if e[d, i] > v[d, i] and c[d, i] > e[d, i]:
                    pos = 1
                elif e[d, i] < v[d, i] and c[d, i] < e[d, i]:
                    pos = -1
                if pos != 0:
                    px, em = nxt[d, i], t
    return n


def prepare(m, skip_rolls=True):
    """Full 390-bar sessions as days x 390 arrays, plus a position lookup for the round-the-clock averages."""
    ny = m.index.tz_convert(NY); mins = np.asarray(ny.hour * 60 + ny.minute); day = np.asarray(ny.tz_localize(None).normalize()).astype("datetime64[D]")
    r = np.flatnonzero((mins >= 570) & (mins < 960))
    days, first, cnt = np.unique(day[r], return_index=True, return_counts=True)
    full = cnt == 390
    con = m["contract"].to_numpy() if "contract" in m else np.zeros(len(m))
    dc = con[r[first]]
    rolled = np.r_[False, dc[1:] != dc[:-1]]
    keep = full & ~(rolled & skip_rolls)
    idx = r[first[keep][:, None] + np.arange(390)]
    assert (mins[idx] == 570 + np.arange(390)).all()
    return dict(days=days[keep], idx=idx, o=m["open"].to_numpy(float)[idx], close=m["close"].to_numpy(float), m=m, info=dict(full=int(full.sum()), short=int((~full).sum()), rolled=int((full & rolled).sum())), cache={})


def series(P, ema, k, anchor):
    """Bar closes, EMA and VWAP at the close of each k-minute bar of each session, the next open and the 15:59 close."""
    C, m = P["cache"], P["m"]
    if ("v", anchor) not in C:
        C["v", anchor] = vw.anchored(m, anchor).to_numpy()
    if ("b", k) not in C:
        g = np.asarray(m.index.as_unit("ns").asi8) // (60_000_000_000 * k)
        C["b", k] = np.flatnonzero(np.r_[g[1:] != g[:-1], True])              # the last minute bar of every k-minute bar, round the clock
    ends = C["b", k]
    if ("e", ema, k) not in C:
        C["e", ema, k] = pd.Series(P["close"][ends]).ewm(span=ema, adjust=False).mean().to_numpy()
    at = P["idx"][:, k - 1::k]                                                # each session bar's last minute
    pos = np.searchsorted(ends, at)
    assert (ends[pos] == at).all()
    nxt = np.full(at.shape, np.nan); nxt[:, :-1] = P["o"][:, k::k]
    return P["close"][at], C["e", ema, k][pos], C["v", anchor][at], nxt, P["close"][P["idx"][:, -1]]


def trades(P, s, lo=None, hi=None, rate=RATE):
    ema, k, anchor, cut, rule = s
    sel = np.ones(len(P["days"]), bool)
    if lo is not None: sel &= P["days"] >= lo
    if hi is not None: sel &= P["days"] < hi
    c, e, v, nxt, last = (x[sel] for x in series(P, ema, k, anchor))
    out = np.empty((c.size + 1, 9))
    n = walk(np.ascontiguousarray(c), np.ascontiguousarray(e), np.ascontiguousarray(v), np.ascontiguousarray(nxt), np.ascontiguousarray(last), k, cut, RULES.index(rule), rate, out)
    t = pd.DataFrame(out[:n], columns=["d", "side", "entry_min", "exit_min", "entry", "exit", "net", "gross", "net2"])
    t["day"] = P["days"][sel][t.d.astype(int)]
    return t, P["days"][sel]


def tstat(x):
    x = np.asarray(x, float)
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else float("nan")


def pf(x):
    x = np.asarray(x, float); l = -x[x < 0].sum()
    return float(x[x > 0].sum() / l) if l > 0 else float("inf")


def stats(t):
    if len(t) < 3: return dict(trades=len(t), days=0, t=float("nan"), pf=float("nan"), day_avg=float("nan"), day_avg2=float("nan"))
    D = t.groupby("day")[["net", "gross", "net2"]].sum()
    yr = D.net.groupby(D.index.astype("datetime64[ns]").year).sum()
    usd = 2 * (t.side * (t.exit - t.entry) - RATE * (t.entry + t.exit)); cum = np.r_[0, usd.cumsum()]
    return dict(trades=len(t), days=len(D), win=float((t.net > 0).mean()), trade_avg=float(t.net.mean()), trade_avg_gross=float(t.gross.mean()), pf=pf(t.net), pf_gross=pf(t.gross),
                day_avg=float(D.net.mean()), t=tstat(D.net), t_gross=tstat(D.gross), day_avg2=float(D.net2.mean()), total=float(t.net.sum()), total_gross=float(t.gross.sum()),
                mnq_usd=float(usd.sum()), mnq_dd=float((np.maximum.accumulate(cum) - cum).max()), hold_min=float((t.exit_min - t.entry_min).median()), years={int(k): float(x) for k, x in yr.items()})


def full_stats(t):
    s = stats(t); s["buys"], s["sells"] = stats(t[t.side > 0]), stats(t[t.side < 0])
    return s


def scan(P, lo, hi, reps=2000, seed=20261216):
    rows, mat = [], []
    for s in GRID:
        t, days = trades(P, s, lo, hi)
        st = stats(t)
        rows.append(dict(ema=s[0], bar=s[1], vwap=s[2], cutoff=s[3], rule=s[4], **{k: st.get(k) for k in ("trades", "days", "win", "pf", "pf_gross", "day_avg", "t", "t_gross", "day_avg2", "total", "total_gross")}))
        mat.append(t.groupby("day").net.sum().reindex(days).to_numpy())       # NaN on a day without a trade
    R = pd.DataFrame(rows); T = {s: x for s, x in zip(GRID, R.t)}
    nb = []
    for s in GRID:
        i, j, z = EMAS.index(s[0]), BARS.index(s[1]), []
        for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
            if 0 <= a < len(EMAS) and 0 <= b < len(BARS): z.append(T[(EMAS[a], BARS[b]) + s[2:]])
        nb.append(np.mean(z))
    R["neighbours_t"] = nb
    R["through"] = (R.trades >= 150) & (R.t >= 2) & (R.pf >= 1.10) & (R.day_avg2 > 0) & (R.neighbours_t > 0)
    X = np.array(mat).T; on = ~np.isnan(X); X0 = np.where(on, X - np.nanmean(X, axis=0), 0.0)
    rng = np.random.default_rng(seed); best = []
    W = rng.multinomial(len(X), np.full(len(X), 1 / len(X)), size=reps).astype(float)
    n = W @ on; m1 = W @ X0 / n; m2 = W @ (X0 ** 2) / n
    best = (m1 / np.sqrt((m2 - m1 ** 2) * n / (n - 1)) * np.sqrt(n)).max(axis=1)
    luck = dict(best_t=float(R.t.max()), luck_beats_best=float((best >= R.t.max()).mean()), luck_median_best=float(np.median(best)), luck_95=float(np.quantile(best, .95)))
    return R, luck


def posted_checks(s, t):
    pre = t[t.day < np.datetime64("2023-01-01")].net.sum(); post = t[t.day >= np.datetime64("2023-01-01")].net.sum()
    return {"150 traded days": s["days"] >= 150, "average day above zero, t 2.33": s["day_avg"] > 0 and s["t"] >= 2.33, "profit factor 1.15": s["pf"] >= 1.15,
            "above zero at double cost": s["day_avg2"] > 0, "four of six years": sum(v > 0 for v in s["years"].values()) >= 4, "both before and from 2023": bool(pre > 0 and post > 0)}


def confirm_checks(s, bar):
    return {"100 trades": s["trades"] >= 100, f"t {bar:.2f}": s["t"] >= bar, "profit factor 1.15": s["pf"] >= 1.15, "above zero at double cost": s["day_avg2"] > 0, "two of three years": sum(v > 0 for v in s["years"].values()) >= 2}


def study(P):
    t, _ = trades(P, POSTED, START); s = full_stats(t); ch = posted_checks(s, t)
    out = dict(sessions=P["info"], posted=dict(stats=s, checks=ch, verdict="PASS" if all(ch.values()) else "FAIL", before_2023=stats(t[t.day < np.datetime64("2023-01-01")]), from_2023=stats(t[t.day >= np.datetime64("2023-01-01")])))
    R, luck = scan(P, START, SPLIT); out["luck"] = luck
    pick = R[R.through].sort_values("t", ascending=False).head(5); out["through"] = int(R.through.sum()); out["confirm"] = []
    bar = float(norm.ppf(1 - 0.01 / max(len(pick), 1)))
    for r in pick.itertuples():
        x = (r.ema, r.bar, r.vwap, r.cutoff, r.rule); q, _ = trades(P, x, SPLIT); z = full_stats(q); c = confirm_checks(z, bar)
        out["confirm"].append(dict(setting=x, scan_t=r.t, scan_pf=r.pf, stats=z, checks=c, verdict="PASS" if all(c.values()) else "FAIL"))
    return out, t, R


# ------------------------------------------------------------------ made-up prices and checks
def made_up(days=420, seed=1, sd=4.0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2021-04-21 18:00", periods=int(days * 1.45) * 1440, freq="1min", tz=NY)
    h, w = idx.hour, idx.dayofweek
    idx = idx[~((h == 17) | ((w == 4) & (h >= 17)) | (w == 5) | ((w == 6) & (h < 18)))]; n = len(idx)
    st = rng.normal(0, sd / np.sqrt(10), (n, 10)); p = 15000 + np.cumsum(st.ravel()).reshape(n, 10); o = np.r_[15000, p[:-1, -1]]
    return pd.DataFrame(dict(open=o, high=np.maximum(o, p.max(1)), low=np.minimum(o, p.min(1)), close=p[:, -1], volume=rng.integers(1, 400, n).astype(float), contract=1), index=idx.tz_convert("UTC"))


def check():
    def day(c, e, v, o, rule="one_winner", cut=945, k=3, last=100.0, rate=0.0):
        c, e, v, o = (np.array([x], float) for x in (c, e, v, o)); out = np.empty((50, 9))
        n = walk(c, e, v, o, np.array([last]), k, cut, RULES.index(rule), rate, out); return [tuple(r[[1, 2, 3, 4, 5]]) for r in out[:n]], out[:n]
    N = np.nan
    # a buy at the first close, out when a bar closes under the EMA: a winner, so nothing after it
    assert day([101, 102, 99, 103, 103], [100] * 5, [99] * 5, [101, 102, 105, 103, N])[0] == [(1, 573, 579, 101, 105)]
    # the same with no limit: a new buy at the 9:42 close, held to the end
    assert day([101, 102, 99, 103, 103], [100] * 5, [99] * 5, [101, 102, 105, 103, N], "no_limit", last=104)[0] == [(1, 573, 579, 101, 105), (1, 582, 585, 103, 104)]
    # a loser, then a second trade
    assert day([101, 102, 99, 103, 103], [100] * 5, [99] * 5, [101, 102, 98, 103, N], last=104)[0] == [(1, 573, 579, 101, 98), (1, 582, 585, 103, 104)]
    # first trade only
    assert day([101, 102, 99, 103, 103], [100] * 5, [99] * 5, [101, 102, 98, 103, N], "first_only", last=104)[0] == [(1, 573, 579, 101, 98)]
    # a sell; and a loser that flips straight into the other side at the same open
    assert day([99, 98, 101, 103, 103], [100] * 5, [101] * 5, [99, 98, 97, 103, N])[0] == [(-1, 573, 579, 99, 97)]
    assert day([101, 99, 98, 98, 98], [100] * 5, [99, 101, 101, 101, 101], [101, 98, 97, 97, N], last=95)[0] == [(1, 573, 576, 101, 98), (-1, 576, 585, 98, 95)]
    # EMA on the wrong side of VWAP: nothing. Entry cutoff. No entry on the last bar.
    assert day([101] * 5, [100] * 5, [102] * 5, [101] * 4 + [N])[0] == []
    assert day([99, 99, 99, 101, 101], [100] * 5, [99] * 5, [1, 1, 1, 101, N], cut=579)[0] == []
    assert day([99, 99, 99, 99, 101], [100] * 5, [99] * 5, [1, 1, 1, 1, N])[0] == []
    # costs: 101 to 105 at 0.005% a side, then double. A gross gain smaller than its cost is not a winner.
    r = day([101, 102, 99, 103, 103], [100] * 5, [99] * 5, [101, 102, 105, 103, N], rate=5e-5)[1][0]
    assert abs(r[6] - 100 * (4 - 5e-5 * 206) / 101) < 1e-12 and abs(r[8] - 100 * (4 - 1e-4 * 206) / 101) < 1e-12
    assert len(day([101, 102, 99, 103, 103], [100] * 5, [99] * 5, [101, 102, 101.001, 103, N], rate=5e-5)[0]) == 2
    # lines against slow versions; look-ahead on real-shaped made-up bars
    m = made_up(40, 5); P = prepare(m); rng = np.random.default_rng(3); ny = m.index.tz_convert(NY)
    for ema, k, anchor in ((11, 3, "rth"), (50, 15, "session"), (5, 1, "rth"), (21, 10, "session"), (8, 2, "rth"), (34, 5, "rth")):
        c, e, v, nxt, last = series(P, ema, k, anchor)
        for _ in range(6):
            d, i = rng.integers(5, len(P["days"])), rng.integers(0, 390 // k - 1); endmin = 570 + (i + 1) * k
            end = pd.Timestamp(P["days"][d]).tz_localize(NY) + pd.Timedelta(hours=endmin // 60, minutes=endmin % 60)
            past = m[ny < end]; b = past["close"].groupby(past.index.floor(f"{k}min")).last()
            a = 2 / (ema + 1); z = b.iloc[0]
            for x in b.iloc[1:]: z += a * (x - z)
            beg = pd.Timestamp(P["days"][d]).tz_localize(NY) + (pd.Timedelta(hours=9, minutes=30) if anchor == "rth" else pd.Timedelta(hours=-6))
            q = past[past.index >= beg]; tp = (q.high + q.low + q.close) / 3
            assert abs(c[d, i] - b.iloc[-1]) < 1e-9 and abs(e[d, i] - z) < 1e-6 and abs(v[d, i] - (tp * q.volume).sum() / q.volume.sum()) < 1e-6, (ema, k, anchor, d, i)
            assert nxt[d, i] == m["open"][m.index >= end].iloc[0]
    t, _ = trades(P, POSTED)
    for j in rng.choice(np.arange(20, len(t)), 12, replace=False):
        x = t.iloc[j]; cutat = pd.Timestamp(x.day).tz_localize(NY) + pd.Timedelta(hours=int(x.exit_min) // 60, minutes=int(x.exit_min) % 60)
        a = m.copy(); f = np.asarray(ny > cutat); a.loc[f, ["open", "high", "low", "close"]] += rng.normal(0, 80, (f.sum(), 1))
        t2, _ = trades(prepare(a), POSTED)
        assert (t2.iloc[:j + 1][["day", "side", "entry_min", "exit_min", "entry", "exit"]].values == t.iloc[:j + 1][["day", "side", "entry_min", "exit_min", "entry", "exit"]].values).all()
    print("CHECKS PASSED")


def dry():
    for seed in (1, 2, 3, 4):
        P = prepare(made_up(420, seed)); t, _ = trades(P, POSTED); s = stats(t); R, luck = scan(P, None, None, 500)
        print(f"seed {seed}: posted {s['trades']} trades, before costs t {s['t_gross']:+.2f}, after t {s['t']:+.2f} | scan: {(R.day_avg>0).sum()} of 504 above zero, through {R.through.sum()}, mean before-cost t {R.t_gross.mean():+.2f}, best t {luck['best_t']:.2f}, luck beats it {luck['luck_beats_best']:.0%}")


def cfd(name):
    f = pd.read_csv(f"{LAB}/data_1m/{name}_1m_full.csv.gz"); f.index = pd.to_datetime(f.pop("time"), unit="s", utc=True)
    t, _ = trades(prepare(f), POSTED, START); s = full_stats(t); s["from_2023"] = stats(t[t.day >= np.datetime64("2023-01-01")]); return s


if __name__ == "__main__":
    if "--check" in sys.argv: check()
    elif "--dryrun" in sys.argv: dry()
    else:
        res = os.path.join(HERE, "result.json")
        if os.path.exists(res): sys.exit("Already run: " + res)
        out, t, R = study(prepare(vw.load("NAS100")))
        out["cfd"] = {n: cfd(n) for n in ("SPX500", "NAS100")}
        t.to_csv(os.path.join(HERE, "posted_trades.csv.gz"), index=False); R.to_csv(os.path.join(HERE, "scan.csv.gz"), index=False)
        json.dump(out, open(res, "w"), indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)); print(json.dumps(out, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
