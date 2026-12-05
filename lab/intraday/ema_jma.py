"""Study 18: the "EMA 8-13-21 + JMA 55" crossover indicator (TradingView script MbJmnHQ9 by osmnbayram), long only,
4-hour bars, the lab's fifteen markets. One rule at the script's defaults, one run.

Run from the repo root:
    python lab/intraday/ema_jma.py --check     # hand-built bars, the averages against bar-by-bar copies, the slide, look-ahead
    python lab/intraday/ema_jma.py --dryrun    # the study on made-up prices (no edge, drift only, planted trends); nothing is written
    python lab/intraday/ema_jma.py             # the one real run; refuses to run a second time

The rules are in LAB_RULES.md under "Study 18". They were written and pushed before this rule ran on any lab data.
"""
import sys, os, json, datetime
import numpy as np
import pandas as pd
from scipy.signal import lfilter

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.join(HERE, "..")
sys.path.insert(0, LAB)
import costs

RESULTS = os.path.join(HERE, "ema_jma_results.json")
TRADES = os.path.join(HERE, "ema_jma_trades.csv.gz")
NY = "America/New_York"
CUT = pd.Timestamp("2026-04-21", tz="UTC")           # the quarantine starts here; the judged run reads nothing from it
WARMUP = 300                                         # a market's signals count after its first 300 bars
LENS, JMA_LEN, JMA_PHASE, JMA_POWER, ATR_N = (8, 13, 21), 55, 50, 1, 14
NEED = dict(days=150, t=2.58, pf=1.15, markets=8, years=4, guard=95.0)
YEARS = tuple(range(2021, 2027))
N_SLIDE, SLIDE_DAYS, SEED = 1000, 20, 18
PER_DAY = {"1h": 24, "4h": 6, "1d": 1}
FIN_NIGHT = 0.0002                                   # assumed financing a night, reported only
MARKETS = tuple(costs.COST)                          # the fifteen


# ---------------------------------------------------------------- data and bars

def load_hourly(m, until=CUT):
    path = os.path.join(LAB, "data" if m in costs.SIX else "data_new", f"{m}_1h.csv.gz")
    h = pd.read_csv(path, parse_dates=["time"]).set_index("time")[["open", "high", "low", "close"]]
    h = h[h.index >= pd.Timestamp(costs.DATA_START, tz="UTC")]
    return h[h.index < until] if until is not None else h


def make_bars(h, tf):
    """Chart bars from hourly bars (UTC index). 4h: New York blocks from 17:00 (17, 21, 1, 5, 9, 13). 1d: New York days from 17:00
    with six or more hourly bars. Each bar keeps the UTC time of its first hourly bar (t_open) and the end of its last (t_end)."""
    if tf == "1h":
        b = h[["open", "high", "low", "close"]].copy()
        b["t_open"] = h.index; b["t_end"] = h.index + pd.Timedelta(hours=1)
        return b.reset_index(drop=True)
    local = h.index.tz_convert(NY).tz_localize(None) - pd.Timedelta(hours=17)
    key = local.floor("4h" if tf == "4h" else "D")
    g = h.assign(t=h.index).groupby(key.to_numpy(), sort=True)
    b = g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"),
              t_open=("t", "first"), t_last=("t", "last"), n=("close", "size"))
    if tf == "1d":
        b = b[b["n"] >= 6]
    b["t_end"] = b["t_last"] + pd.Timedelta(hours=1)
    return b.drop(columns=["t_last", "n"]).reset_index(drop=True)


# ---------------------------------------------------------------- the script's lines

def _seeded(x, n, a):
    """y = a x + (1 - a) y[-1], seeded with the simple average of the first n values (TradingView's ta.ema and ta.rma)."""
    x = np.asarray(x, float); out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    seed = x[:n].mean(); out[n - 1] = seed
    if len(x) > n:
        out[n:] = lfilter([a], [1.0, -(1 - a)], x[n:], zi=[(1 - a) * seed])[0]
    return out


def ema_tv(x, n):
    return _seeded(x, n, 2.0 / (n + 1))


def rma_tv(x, n):
    return _seeded(x, n, 1.0 / n)


def atr_tv(b, n=ATR_N):
    h, l, c = (b[k].to_numpy(float) for k in ("high", "low", "close"))
    pc = np.r_[np.nan, c[:-1]]
    tr = np.where(np.isnan(pc), h - l, np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc))))
    return rma_tv(tr, n)


def jma(x, n=JMA_LEN, phase=JMA_PHASE, power=JMA_POWER):
    """The script's Jurik-style average ("Guppy JMA"), every running value starting at 0 on the first bar.
    j0 and j1 are first-order filters; JMA = JMA + j2 with j2 = (target - JMA) (1 - a)^2 + a^2 j2 is the
    second-order filter JMA[i] = 2a JMA[i-1] - a^2 JMA[i-2] + (1 - a)^2 target[i]."""
    pr = 0.5 if phase < -100 else 2.5 if phase > 100 else phase / 100 + 1.5
    beta = 0.45 * (n - 1) / (0.45 * (n - 1) + 2); a = beta ** power
    x = np.asarray(x, float)
    j0 = lfilter([1 - a], [1.0, -a], x)
    j1 = lfilter([1 - beta], [1.0, -beta], x - j0)
    return lfilter([(1 - a) ** 2], [1.0, -2 * a, a * a], j0 + pr * j1)


# ---------------------------------------------------------------- signals

def crossunder(a, b):
    """TradingView's ta.crossunder: below now, at or above on the bar before. False where a value is missing."""
    return (a < b) & np.r_[False, a[:-1] >= b[:-1]]


def state_machine(buy, sell):
    """The script's state, 0 at the start: a buy signal when the buy edge fires and the state is not 1; otherwise a sell
    signal when the sell condition holds and the state is not -1."""
    n = len(buy); bs = np.zeros(n, bool); ss = np.zeros(n, bool); state = 0
    for i in range(n):
        if buy[i] and state != 1:
            bs[i] = True; state = 1
        elif sell[i] and state != -1:
            ss[i] = True; state = -1
    return bs, ss


def signals(close):
    close = np.asarray(close, float)
    e1, e2, e3 = (ema_tv(close, n) for n in LENS)
    j = jma(close)
    full = (e1 > e2) & (e2 > e3) & (e1 > j)                         # NaN compares False, as a missing value does in Pine v6
    buy = full & ~np.r_[False, full[:-1]]
    sell = crossunder(e1, j) | crossunder(e2, j) | crossunder(e3, j)
    return state_machine(buy, sell)


# ---------------------------------------------------------------- trades

def night_index(t):
    """Number of the New York trading day (17:00 to 17:00) that holds time t."""
    x = pd.DatetimeIndex(t).tz_convert(NY).tz_localize(None) - pd.Timedelta(hours=17)
    return (x.floor("D").as_unit("ns").asi8 // 86_400_000_000_000).astype(np.int64)      # as_unit: pandas 3 reads times in microseconds


def trades(b, bs, ss, m, side, start=WARMUP):
    """side +1: long from the open after a buy signal to the open after the next sell signal. side -1: the mirror.
    Only signals after the first `start` bars count. A trade still open on the last bar is closed at that bar's close."""
    o, c = b["open"].to_numpy(float), b["close"].to_numpy(float); atr = atr_tv(b)
    t_open, t_end = pd.DatetimeIndex(b["t_open"]), pd.DatetimeIndex(b["t_end"])
    n = len(b); ent = np.flatnonzero(bs if side == 1 else ss); ext = np.flatnonzero(ss if side == 1 else bs)
    rows = []
    for i in ent:
        if i < start or i + 1 >= n:
            continue
        k = np.searchsorted(ext, i, side="right")
        if k < len(ext) and ext[k] + 1 < n:
            j = ext[k] + 1; px, t_x, at_end, last = o[j], t_open[j], False, j - 1
        else:
            px, t_x, at_end, last = c[n - 1], t_end[n - 1], True, n - 1
        e, A, cost = o[i + 1], atr[i], costs.COST[m]
        gross, fee = side * (px - e), cost * (e + px)
        rows.append(dict(market=m, side=side, sig=int(i), entry_bar=int(i + 1), last_bar=int(last), t_entry=t_open[i + 1], t_exit=t_x,
                         entry=e, exit=px, atr=A, r=(gross - fee) / A, r2=(gross - 2 * fee) / A, r0=gross / A,
                         pct=side * (px / e - 1) - cost * (1 + px / e), bars=int(last - i), at_end=at_end))
    tr = pd.DataFrame(rows)
    if len(tr):
        tr["nights"] = night_index(tr["t_exit"]) - night_index(tr["t_entry"])
        tr["fin_r"] = -FIN_NIGHT * tr["entry"] * tr["nights"] / tr["atr"]
        tr["day"] = pd.DatetimeIndex(tr["t_entry"]).tz_convert(NY).tz_localize(None).normalize()
    return tr


# ---------------------------------------------------------------- statistics and checks

def stats(tr):
    if len(tr) == 0:
        return dict(trades=0, entry_days=0)
    by = tr.groupby("day")
    d, d2, d0 = by["r"].mean(), by["r2"].mean(), by["r0"].mean()
    df = (tr["r"] + tr["fin_r"]).groupby(tr["day"]).mean()
    r = tr["r"].to_numpy(); sd = d.std(ddof=1)
    run = np.cumsum(d.to_numpy())
    return dict(trades=int(len(tr)), entry_days=int(len(d)), avg_day_r=float(d.mean()),
                t=float(d.mean() / sd * np.sqrt(len(d))) if len(d) > 2 and sd > 0 else float("nan"),
                pf=float(r[r > 0].sum() / -r[r < 0].sum()) if (r < 0).any() else float("inf"), win_rate=float((r > 0).mean()),
                avg_trade_r=float(r.mean()), avg_day_r_double_cost=float(d2.mean()), avg_day_r_before_costs=float(d0.mean()),
                avg_day_r_after_financing=float(df.mean()), total_r=float(d.sum()),
                largest_fall_r=float((run - np.maximum.accumulate(np.r_[0.0, run])[1:]).min()),
                avg_bars_held=float(tr["bars"].mean()), median_bars_held=float(tr["bars"].median()),
                avg_trade_pct=float(tr["pct"].mean() * 100), avg_nights=float(tr["nights"].mean()), closed_at_end=int(tr["at_end"].sum()))


def by_year(tr):
    if len(tr) == 0:
        return {}
    d = tr.groupby("day")["r"].mean()
    return {int(y): dict(entry_days=int(len(g)), total_r=float(g.sum()), avg_day_r=float(g.mean())) for y, g in d.groupby(d.index.year)}


def moves(b, start):
    """Open-to-open move of each bar from `start` on (the last bar: open to close), in units of their own standard deviation."""
    o, c = b["open"].to_numpy(float), b["close"].to_numpy(float)
    mv = np.r_[o[1:] / o[:-1] - 1, c[-1] / o[-1] - 1][start:]
    return mv / mv.std(ddof=1)


def holding(tr, n, start, side_sign=True):
    """+1 (or -1 for a short) on every bar from `start` on that a counted trade holds."""
    w = np.zeros(n - start)
    for row in tr.itertuples(index=False):
        w[row.entry_bar - start: row.last_bar - start + 1] = row.side if side_sign else 1.0
    return w


def slide_guard(pos, z, per_day, n=N_SLIDE, seed=SEED):
    """Share (%) of slid copies the real total beats. Every market's pattern moves forward by the same share of its own bar count,
    at least SLIDE_DAYS days of bars, wrapping at the end. The circular sums for all lags come from one FFT per market."""
    u = np.random.default_rng(seed).random(n)
    real, copies = 0.0, np.zeros(n)
    for m in pos:
        p, x = pos[m], z[m]; N = len(x); K = SLIDE_DAYS * per_day
        if N <= 2 * K or not p.any():
            continue
        cc = np.fft.irfft(np.conj(np.fft.rfft(p)) * np.fft.rfft(x), n=N)          # cc[L] = sum_t p[t - L] x[t]
        real += float(p @ x)
        copies += cc[K + np.floor(u * (N - 2 * K)).astype(int)]
    return float((copies < real).mean() * 100), real, copies


def checks(st, yrs, mk, guard):
    ok = st.get("trades", 0) > 0
    pos_mk = sum(1 for v in mk.values() if v["trades"] and v["avg_trade_r"] > 0)
    pos_yr = sum(1 for y in YEARS if yrs.get(y, {}).get("total_r", 0) > 0)
    return {f"at least {NEED['days']} entry days": ok and st["entry_days"] >= NEED["days"],
            f"average above zero with t-stat >= {NEED['t']}": ok and st["avg_day_r"] > 0 and st["t"] >= NEED["t"],
            f"profit factor >= {NEED['pf']}": ok and st["pf"] >= NEED["pf"],
            "average above zero at double cost": ok and st["avg_day_r_double_cost"] > 0,
            f"average trade above zero on >= {NEED['markets']} of 15 markets ({pos_mk})": pos_mk >= NEED["markets"],
            f"positive total in >= {NEED['years']} of the 6 years 2021-2026 ({pos_yr})": pos_yr >= NEED["years"],
            f"timing guard: beats >= {NEED['guard']:.0f}% of slid copies ({guard:.1f}%)": guard >= NEED["guard"]}


# ---------------------------------------------------------------- one chart, all markets

def run_chart(hourly, tf, sides=(1,)):
    """Every market on one chart timeframe. Returns stats, checks and guard per side (+1, -1, and 0 for both)."""
    per = {}
    for m, h in hourly.items():
        b = make_bars(h, tf); bs, ss = signals(b["close"])
        per[m] = dict(b=b, n=len(b), tr={s: trades(b, bs, ss, m, s) for s in sides if s != 0})
    out, all_tr = {}, []
    for s in sides:
        trs = {m: (pd.concat([per[m]["tr"][1], per[m]["tr"][-1]]) if s == 0 else per[m]["tr"][s]) for m in per}
        tr = pd.concat([t for t in trs.values() if len(t)], ignore_index=True) if any(len(t) for t in trs.values()) else pd.DataFrame()
        pos = {m: holding(trs[m], per[m]["n"], WARMUP) for m in per if per[m]["n"] > WARMUP + 2}
        z = {m: moves(per[m]["b"], WARMUP) for m in pos}
        guard, real, copies = slide_guard(pos, z, PER_DAY[tf])
        st, yrs = stats(tr), by_year(tr)
        mk = {}
        for m in per:
            t, b = trs[m], per[m]["b"]
            o0 = b["open"].iloc[WARMUP] if len(b) > WARMUP else np.nan
            mk[m] = dict(trades=int(len(t)), avg_trade_r=float(t["r"].mean()) if len(t) else float("nan"),
                         total_pct=float(t["pct"].sum() * 100) if len(t) else 0.0,
                         market_change_pct=float((b["close"].iloc[-1] / o0 - 1) * 100) if len(b) > WARMUP else float("nan"),
                         time_in_market=float(np.abs(pos[m]).mean()) if m in pos else float("nan"),
                         counting_from=str(pd.Timestamp(b["t_open"].iloc[WARMUP]).date()) if len(b) > WARMUP else None)
        ch = checks(st, yrs, mk, guard)
        out[{1: "long", -1: "short", 0: "both"}[s]] = dict(stats=st, years=yrs, markets=mk, guard_pct=guard, guard_real=real,
                                                           guard_copies_median=float(np.median(copies)), checks=ch,
                                                           verdict="PASS" if all(ch.values()) else "FAIL")
        if s != 0 and len(tr):
            all_tr.append(tr.assign(tf=tf))
    return out, (pd.concat(all_tr, ignore_index=True) if all_tr else pd.DataFrame())


def quarantine(markets):
    """Only after a pass: the 4-hour long rule on the bars from April 21, 2026 to the end of the files. Signals before the cut do not count."""
    rows = []
    for m in markets:
        b = make_bars(load_hourly(m, until=None), "4h"); bs, ss = signals(b["close"])
        start = int(np.searchsorted(pd.DatetimeIndex(b["t_open"]).as_unit("ns").asi8, CUT.as_unit("ns").value))
        rows.append(trades(b, bs, ss, m, 1, start=start))
    tr = pd.concat([t for t in rows if len(t)], ignore_index=True)
    st = stats(tr)
    return dict(stats=st, verdict="CANDIDATE" if st["trades"] >= 20 and st["pf"] > 1.0 else "FAILED QUARANTINE")


def study(hourly):
    four, tr4 = run_chart(hourly, "4h", sides=(1, -1, 0))
    one, _ = run_chart(hourly, "1h")
    day, _ = run_chart(hourly, "1d")
    out = dict(study=18, rule="EMA 8-13-21 + JMA 55 crossover, long only, 4-hour bars, script defaults",
               verdict=four["long"]["verdict"], judged=four["long"],
               reported_only=dict(short_4h=four["short"], both_sides_4h=four["both"], long_1h=one["long"], long_1d=day["long"]))
    return out, tr4


# ---------------------------------------------------------------- made-up prices and checks

def made_up(markets=MARKETS, seed=1, kind="none", start="2021-04-21", end="2026-04-21", vol=0.004):
    """Hourly bars around the clock. kind: none (no drift: the expected price change is zero), drift (rises about 15% a year),
    trend (drift that flips sign in stretches of about 30 days). Log steps carry -vol^2/2 so that 'none' has no upward drift in price."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end, freq="1h", tz="UTC", inclusive="left")
    out = {}
    for m in markets:
        mu = np.zeros(len(idx))
        if kind == "drift":
            mu[:] = 0.15 / (365 * 24)
        elif kind == "trend":
            sgn, i = 1.0, 0
            while i < len(idx):
                k = int(rng.exponential(30 * 24)) + 24; mu[i:i + k] = sgn * 1.2 / (365 * 24); sgn = -sgn; i += k
        lr = mu - vol * vol / 2 + rng.normal(0, vol, len(idx))
        c = 100 * np.exp(np.cumsum(lr)); o = np.r_[100.0, c[:-1]]
        wig = np.abs(rng.normal(0, vol / 2, len(idx)))
        out[m] = pd.DataFrame(dict(open=o, high=np.maximum(o, c) * (1 + wig), low=np.minimum(o, c) * (1 - wig), close=c), index=idx.rename("time"))
    return out


def _slow_lines(close):
    """Bar-by-bar copies of the script's formulas."""
    out = {}
    for n in LENS:
        e = np.full(len(close), np.nan); a = 2 / (n + 1)
        for i in range(len(close)):
            if i == n - 1: e[i] = np.mean(close[:n])
            elif i >= n: e[i] = a * close[i] + (1 - a) * e[i - 1]
        out[n] = e
    beta = 0.45 * 54 / (0.45 * 54 + 2); al = beta; pr = 2.0
    j0 = j1 = j2 = jv = 0.0; j = np.empty(len(close))
    for i, s in enumerate(close):
        j0 = (1 - al) * s + al * j0
        j1 = (s - j0) * (1 - beta) + beta * j1
        j2 = (j0 + pr * j1 - jv) * (1 - al) ** 2 + al ** 2 * j2
        jv = j2 + jv; j[i] = jv
    out["jma"] = j
    return out


def check():
    rng = np.random.default_rng(5)
    # 1. the lines against bar-by-bar copies, and the JMA's start from zero
    x = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, 3000)))
    slow = _slow_lines(x)
    for n in LENS:
        assert np.allclose(ema_tv(x, n), slow[n], rtol=1e-12, atol=1e-9, equal_nan=True)
    assert np.allclose(jma(x), slow["jma"], rtol=1e-12, atol=1e-9)
    late = jma(x[2500:]); assert (np.abs(late[300:] - jma(x)[2800:]) / x[2800:]).max() < 2e-7
    tr_ = np.abs(rng.normal(1, 0.2, 50)); r_slow = np.full(50, np.nan); r_slow[13] = tr_[:14].mean()
    for i in range(14, 50): r_slow[i] = (r_slow[i - 1] * 13 + tr_[i]) / 14
    assert np.allclose(rma_tv(tr_, 14), r_slow, equal_nan=True)

    # 2. hand-built signals: buy edge, crossunder, the state machine
    full = np.array([0, 1, 1, 0, 1], bool)
    assert (full & ~np.r_[False, full[:-1]]).tolist() == [False, True, False, False, True]
    assert crossunder(np.array([2, 1, 1, 0.5]), np.ones(4)).tolist() == [False, False, False, True]
    assert crossunder(np.array([np.nan, 2, 0.5]), np.ones(3)).tolist() == [False, False, True]
    assert crossunder(np.array([np.nan, 0.5]), np.ones(2)).tolist() == [False, False]
    bs, ss = state_machine(np.array([0, 1, 0, 1, 0, 0, 1], bool), np.array([1, 0, 1, 0, 1, 1, 1], bool))
    assert bs.tolist() == [False, True, False, True, False, False, True] and ss.tolist() == [True, False, True, False, True, False, False]
    bs, ss = state_machine(np.array([1, 1], bool), np.array([0, 1], bool))          # bought, then a buy edge and a sell on one bar: sell
    assert bs.tolist() == [True, False] and ss.tolist() == [False, True]

    # 3. hand-built trades: next-open fills, the end of the data, warm-up, cost and R
    n = 40; o = 100 + np.arange(n, dtype=float) + np.sin(np.arange(n)); c = o + 0.5
    t0 = pd.date_range("2024-01-02 14:00", periods=n, freq="4h", tz="UTC")
    b = pd.DataFrame(dict(open=o, high=o + 1, low=o - 1, close=c, t_open=t0, t_end=t0 + pd.Timedelta(hours=4)))
    bs = np.zeros(n, bool); ss = np.zeros(n, bool); bs[[3, 18, 30]] = True; ss[[7, 22]] = True
    A = atr_tv(b); cost = costs.COST["XAUUSD"]
    t = trades(b, bs, ss, "XAUUSD", 1, start=10)                                   # the buy at bar 3 is in the warm-up
    assert len(t) == 2
    a, z = t.iloc[0], t.iloc[1]
    assert a.entry == o[19] and a.exit == o[23] and a.last_bar == 22 and not a.at_end and a.bars == 4
    assert abs(a.r - ((o[23] - o[19] - cost * (o[19] + o[23])) / A[18])) < 1e-12
    assert abs(a.r2 - ((o[23] - o[19] - 2 * cost * (o[19] + o[23])) / A[18])) < 1e-12
    assert z.entry == o[31] and z.exit == c[-1] and z.at_end and z.last_bar == n - 1
    s = trades(b, bs, ss, "XAUUSD", -1, start=0)                                   # shorts: sell at 7 and 22, covered after 18 and 30
    assert s["entry"].tolist() == [o[8], o[23]] and s["exit"].tolist() == [o[19], o[31]]
    assert abs(s.iloc[1].r - ((o[23] - o[31] - cost * (o[23] + o[31])) / A[22])) < 1e-12
    assert np.isnan(s.iloc[0].r)                                                   # no ATR yet at bar 7: a real run starts after 300 bars
    assert night_index(pd.DatetimeIndex(["2024-01-05 21:00", "2024-01-08 21:00"], tz="UTC").as_unit("us")).tolist()[1] - \
        night_index(pd.DatetimeIndex(["2024-01-05 21:00"], tz="UTC").as_unit("s")).tolist()[0] == 3     # Friday 16:00 to Monday 16:00 New York
    bs2 = np.zeros(n, bool); bs2[n - 1] = True
    assert len(trades(b, bs2, np.zeros(n, bool), "XAUUSD", 1, start=0)) == 0        # a signal on the last bar cannot be filled

    # 4. 4-hour blocks and days across both daylight-saving changes
    h = made_up(("XAUUSD",), 3, start="2024-02-20", end="2024-12-01")["XAUUSD"]
    b4 = make_bars(h, "4h"); ny = pd.DatetimeIndex(b4["t_open"]).tz_convert(NY)
    assert set(ny.hour[1:]) <= {17, 21, 1, 5, 9, 13}                                  # the first block starts mid-way (data start)
    k = 200; lo, hi = b4["t_open"].iloc[k], b4["t_open"].iloc[k + 1]; blk = h[(h.index >= lo) & (h.index < hi)]
    assert b4["open"].iloc[k] == blk["open"].iloc[0] and b4["close"].iloc[k] == blk["close"].iloc[-1]
    assert b4["high"].iloc[k] == blk["high"].max() and b4["low"].iloc[k] == blk["low"].min()
    sizes = (pd.DatetimeIndex(b4["t_end"]) - pd.DatetimeIndex(b4["t_open"]))[1:-1]
    odd = ny[1:-1][sizes != pd.Timedelta(hours=4)]
    assert sorted(set(sizes)) == [pd.Timedelta(hours=k) for k in (3, 4, 5)] and len(odd) == 2   # 3 and 5 hours, once each
    assert {str(d.date()) for d in odd} == {"2024-03-10", "2024-11-03"}
    bd = make_bars(h, "1d"); assert set(pd.DatetimeIndex(bd["t_open"][1:]).tz_convert(NY).hour) == {17}

    # 5. the fast slide against a direct one
    p = (rng.random(500) < 0.4).astype(float); xz = rng.normal(0, 1, 500)
    cc = np.fft.irfft(np.conj(np.fft.rfft(p)) * np.fft.rfft(xz), n=500)
    for L in (0, 1, 37, 250, 499):
        assert abs(cc[L] - float(np.roll(p, L) @ xz)) < 1e-9

    # 6. look-ahead: a cut-off copy gives the same trades up to the cut
    hh = made_up(("NAS100", "BTCUSD", "EURUSD"), 7, kind="trend")
    for m, hm in hh.items():
        for tf in ("4h", "1h", "1d"):
            full_b = make_bars(hm, tf); f = trades(full_b, *signals(full_b["close"]), m, 1)
            cut_h = hm[hm.index < hm.index[len(hm) * 2 // 3]]; cb = make_bars(cut_h, tf)
            g = trades(cb, *signals(cb["close"]), m, 1); g = g[~g["at_end"]]          # a partial last bar can only end the open trade
            cols = ["entry_bar", "last_bar", "entry", "exit", "r"]
            assert len(g) > 3, (m, tf)
            assert np.allclose(f[cols].iloc[:len(g)].to_numpy(float), g[cols].to_numpy(float), rtol=1e-9), (m, tf)
    print("OK: lines match bar-by-bar copies, JMA start from zero within 2e-7 after 300 bars, signals, state machine, fills, costs, "
          "4-hour blocks and days across DST, fast slide, no look-ahead")


def dryrun():
    def one(kind, seed):
        out, _ = study_light(made_up(MARKETS, seed, kind))
        j = out["long"]; s = j["stats"]
        return j, s
    for kind, seeds in (("none", range(1, 9)), ("drift", range(1, 9)), ("trend", range(1, 4))):
        passed = 0
        for seed in seeds:
            j, s = one(kind, seed)
            passed += j["guard_pct"] >= 95
            print(f"made-up {kind:5s} seed {seed}: {s['trades']} trades, {s['entry_days']} days, {s['avg_day_r']:+.3f}R a day "
                  f"(before costs {s['avg_day_r_before_costs']:+.3f}), t {s['t']:+.2f}, pf {s['pf']:.2f}, guard {j['guard_pct']:5.1f}%, {j['verdict']}")
        print(f"  {kind}: guard passed {passed} of {len(seeds)}")


def study_light(hourly):
    return run_chart(hourly, "4h", sides=(1,))


def main():
    if "--check" in sys.argv:
        return check()
    if "--dryrun" in sys.argv:
        return dryrun()
    if os.path.exists(RESULTS):
        sys.exit("Study 18 has already run. Its results are in lab/intraday/ema_jma_results.json and the journal. It runs once.")
    hourly = {m: load_hourly(m) for m in MARKETS}
    assert all(h.index.max() < CUT for h in hourly.values())
    out, tr4 = study(hourly)
    if out["verdict"] == "PASS":
        out["quarantine"] = quarantine(MARKETS)
    out["run_on"] = str(datetime.date.today())
    out["data_last_bar"] = str(max(h.index.max() for h in hourly.values()))
    json.dump(out, open(RESULTS, "w"), indent=1, default=str)
    tr4.drop(columns=["day"]).to_csv(TRADES, index=False, float_format="%.10g")
    j = out["judged"]; s = j["stats"]
    print(f"VERDICT: {out['verdict']}")
    print(f"long, 4h: {s['trades']} trades on {s['entry_days']} days, {s['avg_day_r']:+.4f}R a day, t {s['t']:.2f}, pf {s['pf']:.3f}, "
          f"double cost {s['avg_day_r_double_cost']:+.4f}R, guard {j['guard_pct']:.1f}%")
    for k, v in j["checks"].items():
        print(f"  {'ok  ' if v else 'MISS'} {k}")


if __name__ == "__main__":
    main()
