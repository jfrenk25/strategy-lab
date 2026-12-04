"""Volrix study (LAB_RULES.md, "Volrix study"). Three parts, each run once.

    python lab/volrix/volrix_study.py review --raw DIR   # V1: Volrix's own trades (DIR holds meta.json and trades_days.txt)
    python lab/volrix/volrix_study.py ports              # V2: fourteen price rules, position mode, futures 2010-2021 + CFD 2021-2026
    python lab/volrix/volrix_study.py btst               # V3: the two buy-today-sell-tomorrow families on index futures 2010-2021
    python lab/volrix/volrix_study.py dryrun             # made-up prices only: checks that the code finds a planted edge and no edge in noise

The Volrix trade lists are not in this repo (they are Volrix's published data). README.md in this folder says how they were copied.
"""
import os, sys, json, math, argparse
from statistics import NormalDist
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
sys.path.insert(0, LAB)
import costs  # noqa: E402
import position_mode as pm  # noqa: E402

OUT = os.path.join(HERE, "results")
SEBI = pd.Timestamp("2024-11-20")
N_V1 = 105
ATTEMPTS_V2 = 118
QUARANTINE = 2026


# ----------------------------------------------------------------------------------------------------------------- V1
def load_volrix(raw):
    meta = json.load(open(os.path.join(raw, "meta.json")))
    lines = open(os.path.join(raw, "trades_days.txt")).read().split("\n")
    scales = {int(k): v for k, v in json.loads(lines[0])["scales"].items()}
    base_min, base_day = pd.Timestamp("2018-01-01"), pd.Timestamp("2018-01-01")
    trades, days, cur, kind, acc = {}, {}, None, None, 0
    for ln in lines[1:]:
        if not ln: continue
        if ln.startswith("#T"):
            cur, kind, acc = int(ln[2:]), "T", 0; trades[cur] = []; continue
        if ln.startswith("#D"):
            cur, kind, acc = int(ln[2:]), "D", 0; days[cur] = []; continue
        d, p = ln.split(","); acc += int(d)
        if kind == "T": trades[cur].append((acc, int(p) / scales[cur]))
        else: days[cur].append((acc, int(p) / scales[cur]))
    out = []
    for m in meta:
        i = m["i"]
        t = pd.DataFrame(trades.get(i, []), columns=["min", "pnl"])
        t["time"] = base_min + pd.to_timedelta(t["min"], unit="min")
        d = pd.DataFrame(days.get(i, []), columns=["day", "pnl"])
        d["date"] = base_day + pd.to_timedelta(d["day"], unit="D")
        out.append((m, t[["time", "pnl"]], d[["date", "pnl"]]))
    return out


def t_stat(x):
    x = np.asarray(x, dtype=float)
    if len(x) < 3 or x.std(ddof=1) == 0: return float("nan")
    return float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))))


def pf(x):
    x = np.asarray(x, dtype=float); g = x[x > 0].sum(); l = -x[x < 0].sum()
    return float(g / l) if l > 0 else float("inf")


def review_one(m, t, d):
    cap = float(m["capital"] or m["perf"].get("capital") or 0)
    perf = m["perf"] or {}
    crypto = m["market"] == "crypto"
    n = len(t)
    r = d.set_index("date")["pnl"].sort_index() / cap                   # day P&L as a share of capital
    need_t = NormalDist().inv_cdf(1 - 0.05 / N_V1)
    res = dict(slug=m["slug"], name=m["name"], market=m["market"], symbol=m["symbol"], exchange=m["exchange"],
               capital=cap, trades=n, days=len(r), start=str(r.index.min().date()) if len(r) else "", end=str(r.index.max().date()) if len(r) else "")
    if len(r) < 3:
        res.update(label="DOES NOT HOLD", note="too few days"); return res
    res["day_t"] = t_stat(r.to_numpy())
    mid = r.index.min() + (r.index.max() - r.index.min()) / 2
    res["half1"], res["half2"] = float(r[r.index <= mid].sum()), float(r[r.index > mid].sum())
    res["since_sebi"] = float(r[r.index >= SEBI].sum())
    yr = r.groupby(r.index.year).agg(["sum", "size"]); yr = yr[yr["size"] >= 20]
    res["years_ok"], res["years_n"] = int((yr["sum"] > 0).sum()), int(len(yr))
    tc = float(perf.get("transactionCost") or 0) + float(perf.get("slippage_cost") or 0)
    extra = (0.0 if crypto else 40.0) + (tc / n if n else 0.0)
    res["extra_cost_per_trade"] = extra
    res["pf_volrix"] = pf(t["pnl"].to_numpy())
    res["pf_costs"] = pf(t["pnl"].to_numpy() - extra)
    res["total_costs"] = float((t["pnl"].sum() - extra * n) / cap) if cap else float("nan")
    checks = {
        f"day t-stat >= {need_t:.2f}": res["day_t"] >= need_t,
        "profitable in both halves": res["half1"] > 0 and res["half2"] > 0,
        "profitable since 2024-11-20": res["since_sebi"] > 0,
        "profitable in >= 60% of years": res["years_n"] > 0 and res["years_ok"] / res["years_n"] >= 0.60,
        "profit factor > 1.0 after extra costs": res["pf_costs"] > 1.0,
    }
    res["checks"] = checks
    if all(checks.values()): res["label"] = "HOLDS UP"
    elif checks["profitable since 2024-11-20"] and checks["profit factor > 1.0 after extra costs"]: res["label"] = "PARTLY"
    else: res["label"] = "DOES NOT HOLD"
    # also reported
    tot = float(r.sum()); k = max(1, int(math.ceil(0.05 * len(r))))
    res["total"] = tot
    res["top5pct_share"] = float(np.sort(r.to_numpy())[::-1][:k].sum() / tot) if tot > 0 else float("nan")
    cum = r.cumsum(); res["maxdd"] = float((cum.cummax().clip(lower=0) - cum).max())
    res["worst_day"] = float(r.min()); res["best_day"] = float(r.max())
    end = r.index.max(); res["last12m"] = float(r[r.index > end - pd.Timedelta(days=365)].sum())
    yrs = max((r.index.max() - r.index.min()).days / 365.25, 0.5)
    res["per_year"] = tot / yrs
    res["per_year_since_sebi"] = res["since_sebi"] / max((end - max(SEBI, r.index.min())).days / 365.25, 0.25)
    res["by_year"] = {int(y): float(v) for y, v in r.groupby(r.index.year).sum().items()}
    return res


def run_review(raw):
    os.makedirs(OUT, exist_ok=True)
    rows = [review_one(m, t, d) for m, t, d in load_volrix(raw)]
    json.dump(rows, open(os.path.join(OUT, "v1_review.json"), "w"), indent=1, default=str)
    flat = []
    for r in rows:
        f = {k: v for k, v in r.items() if k not in ("checks", "by_year")}
        for c, ok in (r.get("checks") or {}).items(): f["chk: " + c] = ok
        flat.append(f)
    pd.DataFrame(flat).to_csv(os.path.join(OUT, "v1_review.csv"), index=False)
    lab = pd.Series([r["label"] for r in rows]).value_counts().to_dict()
    print("V1 labels:", lab)
    for r in sorted(rows, key=lambda r: (r["label"] != "HOLDS UP", r["label"] != "PARTLY", -(r.get("day_t") or -99))):
        print(f"{r['label']:13s} t {r.get('day_t', float('nan')):5.2f}  pf+costs {r.get('pf_costs', float('nan')):4.2f}  since-SEBI {r.get('since_sebi', 0)*100:+6.1f}%  "
              f"halves {r.get('half1', 0)*100:+6.1f}/{r.get('half2', 0)*100:+6.1f}%  yrs {r.get('years_ok')}/{r.get('years_n')}  top5% {r.get('top5pct_share', float('nan')):4.2f}  "
              f"dd {r.get('maxdd', 0)*100:5.1f}%  {r['slug']}")
    return rows


# ----------------------------------------------------------------------------------------------------------------- V2
FUT = ("NAS100", "SPX500", "USA30", "XAUUSD", "USOIL", "EURUSD", "GBPUSD", "AUDUSD", "USDJPY", "USDCAD")
CFD_DIR = {m: ("data" if m in costs.SIX else "data_new") for m in costs.COST}
RISING = ("NAS100", "SPX500", "USA30", "DEU30", "XAUUSD", "USOIL", "BTCUSD", "ETHUSD")
ALL15 = tuple(costs.COST.keys())
SEAM = pd.Timestamp("2021-04-21")


def _hourly(path, invert=False):
    h = pd.read_csv(path, parse_dates=["time"]).set_index("time")[["open", "high", "low", "close", "volume"]]
    if invert:
        h = h.assign(open=1 / h["open"], high=1 / h["low"], low=1 / h["high"], close=1 / h["close"])
    return h


def _daily(h):
    day = (h.index + pd.Timedelta(hours=2)).floor("D").tz_localize(None)
    d = h.groupby(day).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum"), n=("close", "size"))
    return d[d["n"] >= 6].drop(columns="n")


def load_market(m, root=LAB):
    """Stitched hourly and daily bars: futures to April 21, 2021 (scaled), CFD from April 22, 2021."""
    cfd_h = _hourly(os.path.join(root, CFD_DIR[m], f"{m}_1h.csv.gz"))
    cfd_h = cfd_h[cfd_h.index >= pd.Timestamp(costs.DATA_START, tz="UTC")]
    cfd_d = _daily(cfd_h)
    fpath = os.path.join(root, "data_fut", f"{m}_fut_1h_long_adj.csv.gz")
    if m in FUT and os.path.exists(fpath):
        fut_h = _hourly(fpath, invert=m in ("USDJPY", "USDCAD"))
        fut_d = _daily(fut_h)
        if SEAM in fut_d.index and SEAM in cfd_d.index:
            ratio = cfd_d.loc[SEAM, "close"] / fut_d.loc[SEAM, "close"]
            fut_d = fut_d[fut_d.index <= SEAM].copy(); fut_d[["open", "high", "low", "close"]] *= ratio
            fut_h = fut_h[(fut_h.index + pd.Timedelta(hours=2)).floor("D").tz_localize(None) <= SEAM].copy(); fut_h[["open", "high", "low", "close"]] *= ratio
            cfd_d = cfd_d[cfd_d.index > SEAM]; cfd_h = cfd_h[(cfd_h.index + pd.Timedelta(hours=2)).floor("D").tz_localize(None) > SEAM]
            return pd.concat([fut_h, cfd_h]), pd.concat([fut_d, cfd_d])
    return cfd_h, cfd_d


def blocks_of(idx):
    idx = pd.DatetimeIndex(idx)
    b = np.where((idx.month > 4) | ((idx.month == 4) & (idx.day >= 21)), idx.year, idx.year - 1).astype(np.int64)
    return np.minimum(b, QUARANTINE)


# ---- indicators
def rma(x, n): return x.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def atr(d, n):
    pc = d["close"].shift(1)
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    return rma(tr, n)


def supertrend_up(d, n=10, mult=3.0):
    """True while the Supertrend is up (TradingView's definition, ATR by Wilder's average)."""
    a = atr(d, n).to_numpy(); hl2 = ((d["high"] + d["low"]) / 2).to_numpy(); c = d["close"].to_numpy()
    up = hl2 - mult * a; dn = hl2 + mult * a
    fu, fd = np.full(len(c), np.nan), np.full(len(c), np.nan); trend = np.zeros(len(c), dtype=int)
    for i in range(len(c)):
        if np.isnan(a[i]): continue
        if i == 0 or np.isnan(fu[i - 1]):
            fu[i], fd[i], trend[i] = up[i], dn[i], 1; continue
        fu[i] = max(up[i], fu[i - 1]) if c[i - 1] > fu[i - 1] else up[i]
        fd[i] = min(dn[i], fd[i - 1]) if c[i - 1] < fd[i - 1] else dn[i]
        t = trend[i - 1] if trend[i - 1] != 0 else 1
        if t == -1 and c[i] > fd[i - 1]: t = 1
        elif t == 1 and c[i] < fu[i - 1]: t = -1
        trend[i] = t
    s = pd.Series(trend == 1, index=d.index)
    s[np.isnan(a)] = False
    return s


def _state(enter, exit_, index):
    """Long-only state machine: flat -> long on enter, long -> flat on exit (exit wins on a day both are true)."""
    e, x = enter.to_numpy(bool), exit_.to_numpy(bool); s = np.zeros(len(e)); cur = 0
    for i in range(len(e)):
        if cur == 1 and x[i]: cur = 0
        elif cur == 0 and e[i] and not x[i]: cur = 1
        s[i] = cur
    return pd.Series(s, index=index)


def _month_end(idx):
    idx = pd.DatetimeIndex(idx); p = idx.to_period("M")
    return pd.Series(p, index=idx).ne(pd.Series(p, index=idx).shift(-1)).to_numpy()


# ---- the fourteen rules (each returns a weight series in -1..1 for one market's own trading days)
def R1(d, h=None):
    c = d["close"]; e16 = c.ewm(span=16, adjust=False, min_periods=64).mean(); e64 = c.ewm(span=64, adjust=False, min_periods=64).mean()
    return np.sign(e16 - e64).fillna(0.0)


def R1v(d, h=None):
    s = R1(d); vol = d["close"].pct_change().rolling(25).std() * np.sqrt(365); size = (0.20 / vol).clip(upper=1.0)
    w = pd.Series(0.0, index=d.index); cur, sz = 0.0, 0.0
    for i, (sg, z) in enumerate(zip(s.to_numpy(), size.to_numpy())):
        if sg != cur:
            cur = sg; sz = 0.0 if (np.isnan(z) or sg == 0) else float(z)
        w.iloc[i] = cur * sz
    return w


def R2(d, h=None):
    c = d["close"]; hi = c.rolling(252, min_periods=252).max()
    return _state(c >= 0.95 * hi, c < 0.90 * hi, d.index)


def R3(d, h=None):
    c = d["close"]; return (c > c.rolling(250, min_periods=250).mean()).astype(float)


def R4(d, h=None):
    c = d["close"]; s50 = c.rolling(50, min_periods=50).mean(); s200 = c.rolling(200, min_periods=200).mean()
    return _state((s50 > s200) & (c > s50), s50 < s200, d.index)


def R5(d, h=None):
    c = d["close"].to_numpy(); H55 = d["high"].rolling(55).max().shift(1).to_numpy(); L55 = d["low"].rolling(55).min().shift(1).to_numpy()
    H20 = d["high"].rolling(20).max().shift(1).to_numpy(); L20 = d["low"].rolling(20).min().shift(1).to_numpy()
    w = np.zeros(len(c)); cur = 0
    for i in range(len(c)):
        if np.isnan(H55[i]): w[i] = 0; continue
        if cur == 1 and c[i] < L20[i]: cur = 0
        elif cur == -1 and c[i] > H20[i]: cur = 0
        if cur == 0:
            if c[i] > H55[i]: cur = 1
            elif c[i] < L55[i]: cur = -1
        w[i] = cur
    return pd.Series(w, index=d.index)


def R6(d, h=None):
    r = d["close"].pct_change(); v21 = r.rolling(21, min_periods=21).std(); avg = v21.rolling(252, min_periods=252).mean().shift(1)
    me = _month_end(d.index); sig = pd.Series(np.nan, index=d.index)
    sig[me] = (v21[me] < avg[me]).astype(float).where(avg[me].notna(), 0.0)
    return sig.ffill().fillna(0.0)


def R7(d, h=None):
    c = d["close"]; sma = c.rolling(210, min_periods=210).mean(); me = _month_end(d.index); sig = pd.Series(np.nan, index=d.index)
    sig[me] = (c[me] > sma[me]).astype(float).where(sma[me].notna(), 0.0)
    return sig.ffill().fillna(0.0)


def R8(d, h=None):
    return supertrend_up(d, 10, 3.0).astype(float)


def R9(d, h=None):
    r = d["close"].pct_change().to_numpy(); w = np.zeros(len(r)); lock = -1
    for i in range(len(r)):
        if i > lock and not np.isnan(r[i]) and r[i] <= -0.02:
            w[i:i + 5] = 1.0; lock = i + 10
    return pd.Series(w, index=d.index)


def R10(d, h=None):
    idx = pd.DatetimeIndex(d.index); p = idx.to_period("M"); w = np.zeros(len(idx))
    one = pd.Series(1, index=idx)
    pos_in_month = one.groupby(p).cumsum().to_numpy()                                    # 1 = first trading day
    left = one.groupby(p).transform("size").to_numpy() - pos_in_month + 1                # 1 = last trading day
    for i in range(len(idx)):
        if left[i] in (1, 2) or pos_in_month[i] in (1, 2): w[i] = 1.0                       # set at these closes: earns last day, days 1, 2, 3
    return pd.Series(w, index=d.index)


def R11(d, h=None):
    c = d["close"]; return (c >= c.rolling(20, min_periods=20).max()).astype(float)


def R12(d, h=None):
    c = d["close"]; z = (c - c.ewm(span=65, adjust=False, min_periods=65).mean()) / c.rolling(65, min_periods=65).std()
    return _state(z > 1.0, z < 0.0, d.index)


def _hourly_to_daily(state_h, d):
    day = (state_h.index + pd.Timedelta(hours=2)).floor("D").tz_localize(None)
    return state_h.groupby(day).last().reindex(d.index).ffill().fillna(0.0)


def R13(d, h):
    c = h["close"].to_numpy(); H = h["high"].rolling(20).max().shift(1).to_numpy(); L = h["low"].rolling(20).min().shift(1).to_numpy()
    s = np.zeros(len(c)); cur = 0
    for i in range(len(c)):
        if not np.isnan(H[i]):
            if c[i] > H[i]: cur = 1
            elif c[i] < L[i]: cur = -1
        s[i] = cur
    return _hourly_to_daily(pd.Series(s, index=h.index), d)


def R14(d, h):
    return _hourly_to_daily(supertrend_up(h, 10, 3.0).astype(float), d)


RULES = [("R1 EWMAC 16/64", R1, ALL15), ("R1v EWMAC vol-target", R1v, ("BTCUSD", "ETHUSD")), ("R2 52-week-high proximity", R2, RISING),
         ("R3 250-day average", R3, RISING), ("R4 golden cross", R4, RISING), ("R5 Turtle 55/20", R5, ALL15),
         ("R6 volatility-managed month", R6, RISING), ("R7 Faber 10-month", R7, RISING), ("R8 daily Supertrend", R8, RISING),
         ("R9 large down day", R9, RISING), ("R10 turn of the month", R10, RISING), ("R11 20-day maximum", R11, RISING),
         ("R12 z65 hold zone", R12, RISING), ("R13 Donchian 20 SAR 1h", R13, ALL15), ("R14 1h Supertrend", R14, RISING)]


def build(markets, loader):
    hourly, daily = {}, {}
    for m in markets:
        h, d = loader(m); hourly[m], daily[m] = h, d
    wide = {f: pd.DataFrame({m: daily[m][f] for m in markets}).sort_index() for f in ("open", "high", "low", "close", "volume")}
    return hourly, daily, wide


def weights_for(rule, markets, hourly, daily, wide):
    sig = {}
    for m in markets:
        s = rule(daily[m], hourly[m])
        sig[m] = s.reindex(daily[m].index).fillna(0.0)
    cols = list(markets)
    W = pd.DataFrame(sig).reindex(wide["close"].index)[cols]
    W = W.where(wide["close"][cols].notna()).ffill().fillna(0.0)
    live = wide["close"][cols].ffill().notna().sum(axis=1).clip(lower=1)                      # markets of the rule that exist by then
    return W.div(live, axis=0)


def judge_position(name, W, wide, markets, block, attempts=ATTEMPTS_V2, n_shift=1000, seed=11):
    data = {f: wide[f][list(markets)] for f in wide}
    r, contrib, w = pm.net_returns(data, W, 1.0)
    r2, _, _ = pm.net_returns(data, W, 2.0)
    test = block < QUARANTINE
    active_blocks = [b for b in sorted(set(block[test].tolist())) if (w.to_numpy()[block == b] != 0).any()]
    msk = np.isin(block, active_blocks)
    x = r.to_numpy()[msk]; idx = r.index[msk]
    per_year = len(x) / max((idx[-1] - idx[0]).days / 365.25, 1e-9)
    sharpe = float(x.mean() / x.std(ddof=1) * np.sqrt(per_year)) if x.std(ddof=1) > 0 else float("nan")
    eq = np.cumprod(1 + x); peak = np.maximum.accumulate(eq)
    by_block = {int(b): float(r.to_numpy()[block == b].sum()) for b in active_blocks}
    by_market = contrib[msk].sum().to_dict(); traded = {k: v for k, v in by_market.items() if abs(v) > 1e-12}
    # timing baseline: position mode's, per block
    close = data["close"]; ret = close.ffill().pct_change().where(close.notna()).fillna(0.0).to_numpy()
    cost = pd.Series({m: pm.CHANGE_COST[m] for m in close.columns}).to_numpy(); Wn = w.to_numpy()
    score = lambda ws, rr: float((ws[:-1] * rr[1:]).sum() - (np.abs(np.diff(ws, axis=0)) * cost).sum())
    rng = np.random.default_rng(seed); shifted = np.zeros(n_shift); actual = 0.0
    for b in active_blocks:
        pos = np.flatnonzero(block == b); n = len(pos)
        if n < 60: continue
        rr = ret[pos]; actual += score(Wn[pos], rr)
        lags = rng.integers(20, n - 20, size=n_shift)
        for k in range(n_shift):
            shifted[k] += score(Wn[np.maximum(pos - lags[k], 0)], rr)
    need_t = NormalDist().inv_cdf(1 - 0.05 / attempts)
    active = int((x != 0).sum())
    res = dict(name=name, markets=list(markets), days=active, sharpe=sharpe, total=float(x.sum()), maxdd=float(((eq - peak) / peak).min()),
               t=t_stat(x[x != 0]), need_t=float(need_t), dbl_total=float(r2.to_numpy()[msk].sum()),
               beats_shifted=float((shifted < actual).mean() * 100), blocks=by_block, by_market=by_market,
               time_in_market=float((w.abs().sum(axis=1).to_numpy()[msk] > 0).mean()))
    nb = [int(sum(v > 0 for v in by_block.values())), len(by_block)]; nm = [int(sum(v > 0 for v in traded.values())), len(traded)]
    res["blocks_profitable"], res["markets_profitable"] = nb, nm
    res["checks"] = {"Sharpe >= 0.8": bool(sharpe >= 0.8), "500 days in the market": active >= 500,
                     "profitable in >= 60% of test years": bool(nb[1] and nb[0] / nb[1] >= 0.60),
                     "half the markets contribute a profit": bool(nm[1] and nm[0] / nm[1] >= 0.50),
                     "profitable with costs doubled": res["dbl_total"] > 0,
                     "beats 95% of time-shifted copies": res["beats_shifted"] >= 95.0,
                     f"t-stat >= {need_t:.2f}": bool(res["t"] >= need_t)}
    res["verdict"] = "PASS 7" if all(res["checks"].values()) else "REJECT"
    # also reported: the two eras
    for lab_, lo, hi in (("2010_2021", pd.Timestamp("2000-01-01"), SEAM), ("2021_2026", SEAM, pd.Timestamp("2026-04-21"))):
        m2 = msk & np.asarray(r.index >= lo) & np.asarray(r.index < hi); y = r.to_numpy()[m2]
        py = len(y) / max((r.index[m2][-1] - r.index[m2][0]).days / 365.25, 1e-9) if len(y) > 2 else 252
        res["era_" + lab_] = dict(total=float(y.sum()), sharpe=float(y.mean() / y.std(ddof=1) * np.sqrt(py)) if len(y) > 2 and y.std(ddof=1) > 0 else float("nan"))
    return res, r, w


def buy_hold(wide, markets, block):
    W = pd.DataFrame(1.0, index=wide["close"].index, columns=list(markets))
    W = W.where(wide["close"][list(markets)].ffill().notna(), 0.0)
    live = wide["close"][list(markets)].ffill().notna().sum(axis=1).clip(lower=1)
    W = W.div(live, axis=0)
    data = {f: wide[f][list(markets)] for f in wide}
    r, _, _ = pm.net_returns(data, W, 1.0)
    msk = block < QUARANTINE; x = r.to_numpy()[msk]; idx = r.index[msk]
    per_year = len(x) / max((idx[-1] - idx[0]).days / 365.25, 1e-9)
    eq = np.cumprod(1 + x); peak = np.maximum.accumulate(eq)
    return dict(total=float(x.sum()), sharpe=float(x.mean() / x.std(ddof=1) * np.sqrt(per_year)), maxdd=float(((eq - peak) / peak).min()))


def permutation(rule, markets, hourly, daily, wide, block, actual_total, n=200, seed=7):
    """Only for a rule that passes all seven. Shuffles daily bars jointly (position mode's shuffle); hourly rules use daily bars here."""
    rng = np.random.default_rng(seed); beat = 0
    data = {f: wide[f][list(markets)] for f in wide}
    for _ in range(n):
        p = pm.permute_joint(data, rng)
        dl = {m: pd.DataFrame({f: p[f][m] for f in ("open", "high", "low", "close", "volume")}).dropna() for m in markets}
        W = {}
        for m in markets:
            W[m] = rule(dl[m], dl[m]).reindex(dl[m].index).fillna(0.0)
        W = pd.DataFrame(W).reindex(p["close"].index).where(p["close"].notna()).ffill().fillna(0.0)
        W = W.div(p["close"].ffill().notna().sum(axis=1).clip(lower=1), axis=0)
        r, _, _ = pm.net_returns(p, W, 1.0)
        beat += float(r.to_numpy()[block < QUARANTINE].sum()) >= actual_total
    return (beat + 1) / (n + 1)


def run_ports(loader=load_market, out=OUT, n_shift=1000, quiet=False):
    os.makedirs(out, exist_ok=True)
    hourly, daily, wide = build(ALL15, loader)
    block = blocks_of(wide["close"].index)
    results = []
    bh = buy_hold(wide, RISING, block)
    for name, fn, markets in RULES:
        markets = tuple(m for m in markets if m in daily)
        W = weights_for(fn, markets, hourly, daily, {f: wide[f][list(markets)] for f in wide})
        res, r, w = judge_position(name, W, wide, markets, block, n_shift=n_shift)
        if res["verdict"] == "PASS 7":
            res["perm_p"] = permutation(fn, markets, hourly, daily, wide, block, res["total"])
            if res["perm_p"] <= 0.01:
                q = r.to_numpy()[block == QUARANTINE]
                res["quarantine"] = dict(days=int((q != 0).sum()), total=float(q.sum()))
                res["verdict"] = "CANDIDATE" if (res["quarantine"]["days"] >= 100 and res["quarantine"]["total"] > 0) else "FAILED QUARANTINE"
            else:
                res["verdict"] = "FAILED PERMUTATION"
        results.append(res)
        if not quiet:
            print(f"{res['verdict']:10s} {name:28s} Sharpe {res['sharpe']:5.2f} total {res['total']*100:+7.1f}% maxDD {res['maxdd']*100:6.1f}% "
                  f"t {res['t']:5.2f}/{res['need_t']:.2f} dbl {res['dbl_total']*100:+7.1f}% shifted {res['beats_shifted']:5.1f}% "
                  f"yrs {res['blocks_profitable']} mkts {res['markets_profitable']} in-mkt {res['time_in_market']*100:4.0f}% "
                  f"| 10-21 {res['era_2010_2021']['total']*100:+6.1f}% 21-26 {res['era_2021_2026']['total']*100:+6.1f}%")
    out_json = dict(buy_hold_rising=bh, rules=results)
    json.dump(out_json, open(os.path.join(out, "v2_ports.json"), "w"), indent=1, default=str)
    if not quiet:
        print(f"buy and hold, eight rising markets: Sharpe {bh['sharpe']:.2f} total {bh['total']*100:+.1f}% maxDD {bh['maxdd']*100:.1f}%")
    return out_json


# ----------------------------------------------------------------------------------------------------------------- V3
IDX3 = ("NAS100", "SPX500", "USA30")


def load_fut_ny(m, root=LAB, path=None):
    path = path or os.path.join(root, "data_fut", f"{m}_fut_1h_long_adj.csv.gz")
    h = pd.read_csv(path, parse_dates=["time"]).set_index("time")
    h.index = h.index.tz_convert("America/New_York")
    return h[~h.index.duplicated()]


class Night:
    """Everything a V3 rule needs for one market, with every possible trade worked out once.
    out[i, j, s]: gross return of a trade entered on usable day i at the close of the bar stamped 10+j (11:00 .. 16:00),
    side s (0 long, 1 short), held to 10:00 the next trading day, with the 0.5 ATR stop; stp[i, j, s] says whether it stopped.
    free[i, j, s]: the same trade with no stop."""
    def __init__(self, h, stop_k=0.5, contract_col=None):
        h = h.copy(); loc = h.index.tz_localize(None)
        h["date"] = loc.normalize(); h["hr"] = loc.hour
        db = h.groupby((loc + pd.Timedelta(hours=8)).normalize()).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
        pc = db["close"].shift(1)
        tr = pd.concat([db["high"] - db["low"], (db["high"] - pc).abs(), (db["low"] - pc).abs()], axis=1).max(axis=1)
        atr14 = tr.rolling(14, min_periods=14).mean().shift(1)
        O, Hh, L, C = (h[c].to_numpy(float) for c in ("open", "high", "low", "close"))
        V = h["volume"].to_numpy(float); K = h[contract_col].to_numpy() if contract_col and contract_col in h.columns else None
        pos = {}
        for k, (dte, hr) in enumerate(zip(h["date"].to_numpy(), h["hr"].to_numpy())):
            pos[(dte, int(hr))] = k
        dates = sorted(set(h["date"].to_numpy()))
        with9 = [dte for dte in dates if (dte, 9) in pos]
        days, nxt = [], []
        j9 = 0
        for dte in dates:
            if not all((dte, x) in pos for x in range(9, 16)): continue
            while j9 < len(with9) and with9[j9] <= dte: j9 += 1
            if j9 >= len(with9): continue
            a = atr14.get(pd.Timestamp(dte), np.nan)
            if not (a > 0): continue
            days.append(dte); nxt.append(with9[j9])
        n = len(days)
        self.days = pd.DatetimeIndex(days); self.atr = np.array([atr14.get(pd.Timestamp(d_)) for d_ in days])
        self.mark = np.array([C[pos[(d_, 9)]] for d_ in days])
        self.close_h = np.array([[C[pos[(d_, 10 + j)]] for j in range(6)] for d_ in days])
        self.vol = np.array([sum(V[pos[(d_, x)]] for x in range(10, 16)) for d_ in days])
        self.out = np.full((n, 6, 2), np.nan); self.stp = np.zeros((n, 6, 2), bool); self.free = np.full((n, 6, 2), np.nan)
        for i, (d_, nx) in enumerate(zip(days, nxt)):
            p1 = pos[(nx, 9)]
            for j in range(6):
                p0 = pos[(d_, 10 + j)]
                if K is not None and K[p0] != K[p1]: continue                                # a roll inside the hold: left out
                px = C[p0]; seg = slice(p0 + 1, p1 + 1)
                for s_i, side in ((0, 1), (1, -1)):
                    self.free[i, j, s_i] = side * (C[p1] - px) / px
                    stop = px - side * stop_k * self.atr[i]
                    o, hi, lo = O[seg], Hh[seg], L[seg]
                    if side == 1: hit_o, hit = o <= stop, lo <= stop
                    else: hit_o, hit = o >= stop, hi >= stop
                    any_hit = hit_o | hit
                    if any_hit.any():
                        f = int(np.argmax(any_hit)); xp = o[f] if hit_o[f] else stop
                        self.out[i, j, s_i] = side * (xp - px) / px; self.stp[i, j, s_i] = True
                    else:
                        self.out[i, j, s_i] = self.free[i, j, s_i]

    def momentum(self, k=0.5):
        """V3a entries: (day index, bar index j, side index) for the first close at least k ATR past the 10:00 mark."""
        up = self.close_h >= (self.mark + k * self.atr)[:, None]; dn = self.close_h <= (self.mark - k * self.atr)[:, None]
        trig = up | dn; out = []
        for i in np.flatnonzero(trig.any(axis=1)):
            j = int(np.argmax(trig[i])); out.append((i, j, 0 if up[i, j] else 1))
        return out

    def green(self, use_volume=True):
        """V3b entries: long at 16:00 (j = 5) on days the 16:00 close is above the 10:00 mark and, if used, volume is above its 3-day average."""
        out = []
        for i in range(len(self.days)):
            if not self.close_h[i, 5] > self.mark[i]: continue
            if use_volume:
                if i < 2 or not self.vol[i] > np.mean(self.vol[i - 2:i + 1]): continue
            out.append((i, 5, 0))
        return out

    def result(self, entries, cost, cost_mult=1.0, stop=True):
        rows = []
        for i, j, s_i in entries:
            g = self.out[i, j, s_i] if stop else self.free[i, j, s_i]
            if np.isnan(g): continue
            st = bool(self.stp[i, j, s_i]) if stop else False
            rows.append((self.days[i], 1 if s_i == 0 else -1, g - 2 * cost * cost_mult - (cost * cost_mult if st else 0.0), st))
        return pd.DataFrame(rows, columns=["date", "side", "ret", "stopped"])


def nights(per_market):
    """A night counts once: the average over the markets that traded it."""
    parts = [t.assign(m=m) for m, t in per_market.items() if len(t)]
    if not parts: return pd.Series(dtype=float), pd.DataFrame(columns=["date", "side", "ret", "stopped", "m"])
    allt = pd.concat(parts)
    return allt.groupby("date")["ret"].mean().sort_index(), allt


def judge_v3(nts, nts2, extra):
    x = nts.to_numpy()
    res = dict(trades=int(len(x)), mean=float(x.mean()) if len(x) else float("nan"), t=t_stat(x), pf=pf(x), total=float(x.sum()),
               mean_dbl=float(nts2.mean()) if len(nts2) else float("nan"))
    res.update(extra)
    res["checks"] = {"at least 100 trades": res["trades"] >= 100, "mean > 0 and t >= 1.96": bool(res["mean"] > 0 and res["t"] >= 1.96),
                     "profit factor >= 1.15": res["pf"] >= 1.15, "mean > 0 with costs doubled": bool(res["mean_dbl"] > 0),
                     "not just drift (check 5)": bool(extra.get("check5_pct", 0) >= 95.0)}
    res["verdict"] = "PASS" if all(res["checks"].values()) else "REJECT"
    res["by_year"] = {int(k): float(v) for k, v in nts.groupby(pd.DatetimeIndex(nts.index).year).sum().items()} if len(nts) else {}
    return res


def _summ(v):
    x = v.to_numpy()
    return dict(n=int(len(x)), mean=float(x.mean()) if len(x) else float("nan"), t=t_stat(x), pf=pf(x) if len(x) else float("nan"), total=float(x.sum()))


def run_btst(loader=load_fut_ny, out=OUT, n_rand=1000, quiet=False, end="2021-04-21", markets=IDX3, recent_path=None):
    os.makedirs(out, exist_ok=True)
    N, C = {}, {m: costs.COST[m] for m in markets}
    for m in markets:
        h = loader(m)
        h = h[(h.index >= pd.Timestamp("2010-06-07", tz="America/New_York")) & (h.index < pd.Timestamp(end, tz="America/New_York"))]
        N[m] = Night(h)
    rng = np.random.default_rng(23); report = {}
    # V3a
    ent = {m: N[m].momentum(0.5) for m in markets}
    per = {m: N[m].result(ent[m], C[m]) for m in markets}; per2 = {m: N[m].result(ent[m], C[m], 2.0) for m in markets}
    nts, allt = nights(per); nts2, _ = nights(per2)
    actual, beat = float(nts.sum()), 0
    for _ in range(n_rand):
        rp = {}
        for m in markets:
            n_tr = len(ent[m])
            if not n_tr: continue
            ok = np.flatnonzero(~np.isnan(N[m].out[:, 0, 0]) | ~np.isnan(N[m].out[:, 5, 0]))
            di = rng.choice(ok, size=min(n_tr, len(ok)), replace=False); jj = rng.integers(0, 6, size=len(di))
            sides = rng.permutation(np.array([s for _, _, s in ent[m]]))[:len(di)]
            rp[m] = N[m].result(list(zip(di, jj, sides)), C[m])
        rn, _ = nights(rp); beat += float(rn.sum()) < actual
    a = judge_v3(nts, nts2, dict(check5_pct=100.0 * beat / n_rand, stopped_share=float(allt["stopped"].mean()) if len(allt) else float("nan"),
                                 long_share=float((allt["side"] == 1).mean()) if len(allt) else float("nan")))
    a["by_market"] = {m: _summ(t["ret"]) for m, t in per.items()}
    a["variants"] = {"k 0.3": _summ(nights({m: N[m].result(N[m].momentum(0.3), C[m]) for m in markets})[0]),
                     "k 0.7": _summ(nights({m: N[m].result(N[m].momentum(0.7), C[m]) for m in markets})[0]),
                     "no stop": _summ(nights({m: N[m].result(ent[m], C[m], stop=False) for m in markets})[0])}
    report["V3a momentum carried overnight"] = a
    # V3b, against the plain overnight hold from 16:00 to 10:00 on every usable night
    entb = {m: N[m].green(True) for m in markets}
    ntb, _ = nights({m: N[m].result(entb[m], C[m], stop=False) for m in markets})
    ntb2, _ = nights({m: N[m].result(entb[m], C[m], 2.0, stop=False) for m in markets})
    ntall, _ = nights({m: N[m].result([(i, 5, 0) for i in range(len(N[m].days))], C[m], stop=False) for m in markets})
    common = ntall.index; vals = ntall.to_numpy(); fl = common.isin(ntb.index); fvals = ntb.reindex(common).to_numpy(); win = 0
    for _ in range(n_rand):
        ix = rng.integers(0, len(common), size=len(common)); f = fvals[ix][fl[ix]]; a_ = vals[ix]
        if len(f) > 2 and f.var() > 0 and a_.var() > 0 and f.mean() / f.var() > a_.mean() / a_.var(): win += 1
    b = judge_v3(ntb, ntb2, dict(check5_pct=100.0 * win / n_rand, plain_overnight=_summ(ntall)))
    b["variants"] = {"no volume part": _summ(nights({m: N[m].result(N[m].green(False), C[m], stop=False) for m in markets})[0])}
    b["by_market"] = {m: _summ(N[m].result(entb[m], C[m], stop=False)["ret"]) for m in markets}
    report["V3b green day with volume"] = b
    if recent_path and os.path.exists(recent_path):                                   # also reported: Nasdaq future from 2021, rolls left out
        nr = Night(load_fut_ny("NAS100", path=recent_path), contract_col="contract"); c = costs.COST["NAS100"]
        report["NAS100 future from 2021 (also reported)"] = {
            "V3a": _summ(nr.result(nr.momentum(0.5), c)["ret"]), "V3b": _summ(nr.result(nr.green(True), c, stop=False)["ret"]),
            "plain overnight": _summ(nr.result([(i, 5, 0) for i in range(len(nr.days))], c, stop=False)["ret"])}
    json.dump(report, open(os.path.join(out, "v3_btst.json"), "w"), indent=1, default=str)
    if not quiet:
        for k, v in report.items():
            if "verdict" in v:
                print(f"{v['verdict']:7s} {k:32s} n {v['trades']} mean {v['mean']*1e4:+.2f}bp t {v['t']:.2f} pf {v['pf']:.2f} "
                      f"dbl {v['mean_dbl']*1e4:+.2f}bp check5 {v['check5_pct']:.1f}%")
            else:
                print(k, json.dumps(v, default=str))
    return report


# ----------------------------------------------------------------------------------------------------------------- dry run
def _fake_hourly(n_days, seed, drift=0.0, persist=0.0, start="2010-06-07", tz="UTC", base=100.0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, periods=n_days * 24, freq="h", tz=tz)
    e = rng.normal(0, 0.003, len(idx)); r = np.zeros(len(idx))
    for i in range(len(idx)):
        r[i] = drift + e[i] + (persist * r[i - 24] if i >= 24 else 0.0)
    c = base * np.exp(np.cumsum(r)); o = np.r_[c[0], c[:-1]]
    hi = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.001, len(c)))); lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.001, len(c))))
    return pd.DataFrame(dict(open=o, high=hi, low=lo, close=c, volume=rng.integers(100, 1000, len(c)).astype(float)), index=idx)


def _fake_v3(n_days, seed, beta):
    """Hourly bars in New York time; each night (bars stamped 16:00 to 09:00) drifts by beta times that day's 10:00-16:00 move."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2010-06-07", periods=n_days * 24, freq="h", tz="America/New_York")
    r = rng.normal(0, 0.002, len(idx)); loc = idx.tz_localize(None); hr = loc.hour.to_numpy(); day = loc.normalize()
    day_move = pd.Series(np.where((hr >= 10) & (hr <= 15), r, 0.0), index=idx).groupby(day).sum()
    night_day = (loc - pd.Timedelta(hours=16)).normalize()                              # 16:00 on D .. 09:00 on D+1 belong to D's night
    is_night = (hr >= 16) | (hr <= 9)
    add = np.where(is_night, beta * day_move.reindex(night_day).fillna(0.0).to_numpy() / 18.0, 0.0)
    r = r + add
    c = 100 * np.exp(np.cumsum(r)); o = np.r_[c[0], c[:-1]]
    hi = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.0005, len(c)))); lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.0005, len(c))))
    return pd.DataFrame(dict(open=o, high=hi, low=lo, close=c, volume=rng.integers(100, 1000, len(c)).astype(float)), index=idx)


def dryrun():
    print("dry run on made-up prices only")
    tmp = os.path.join(HERE, "results", "dryrun"); os.makedirs(tmp, exist_ok=True)
    # V2: noise -> timing should not beat its own late copies; planted trend persistence -> trend rules should
    for lab_, persist in ((("noise", 0.0), ("planted trend", 0.25)) if os.environ.get("DRY_V2", "1") == "1" else ()):
        cache = {}
        def loader(m, persist=persist):
            if m not in cache:
                h = _fake_hourly(2200, seed=sum(map(ord, m)), persist=persist, start="2016-06-01")
                cache[m] = (h, _daily(h))
            return cache[m]
        res = run_ports(loader=loader, out=tmp, n_shift=200, quiet=True)
        sh = {r["name"].split()[0]: round(r["beats_shifted"]) for r in res["rules"]}
        print(f"  V2 {lab_:14s} beats-shifted %:", sh)
    # V3: noise -> fail; planted overnight momentum (the night continues the 10:00-16:00 move) -> both should find it
    for lab_, beta in (("noise", 0.0), ("planted momentum", 0.4)):
        cache = {}
        def loader3(m, beta=beta):
            if m not in cache:
                cache[m] = _fake_v3(1500, seed=sum(map(ord, m)), beta=beta)
            return cache[m]
        rep = run_btst(loader=loader3, out=tmp, n_rand=100, quiet=True)
        a, b = rep["V3a momentum carried overnight"], rep["V3b green day with volume"]
        print(f"  V3 {lab_:16s} V3a {a['verdict']} t {a['t']:.2f} check5 {a['check5_pct']:.0f}% | V3b {b['verdict']} t {b['t']:.2f} check5 {b['check5_pct']:.0f}%")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("part", choices=["review", "ports", "btst", "dryrun"]); ap.add_argument("--raw", default=None)
    a = ap.parse_args()
    if a.part == "review": run_review(a.raw)
    elif a.part == "ports": run_ports()
    elif a.part == "btst": run_btst(recent_path=os.path.join(LAB, "data_fut", "NAS100_fut_1h.csv.gz"))
    else: dryrun()
