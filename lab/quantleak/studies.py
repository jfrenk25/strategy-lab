"""Study 19, part C: Sell in May (C1), volatility targeting (C2) and currency carry (C3), as registered in LAB_RULES.md.
Run once from the repo root:  python lab/quantleak/studies.py > lab/quantleak/studies_result.txt
"""
import os, sys, json
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qlib_data import LAB, NY, h1, fut, close_at_16

sys.path.insert(0, LAB)
from costs import COST

POS_MULT = 2.0
OUT = {}


def welch(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = a.mean() - b.mean(); se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return d, d / se


def tstat(x):
    x = np.asarray(x, float); return x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))


def month_ends(daily):
    s = daily.copy(); s.index = pd.DatetimeIndex(s.index)
    return s.groupby(s.index.to_period("M")).last()


# ---------------------------------------------------------------- C1: Sell in May
def c1_monthly(fut_m, cfd_m):
    me_f = month_ends(close_at_16(fut(fut_m))) if fut_m else None
    me_c = month_ends(close_at_16(h1(cfd_m)))
    parts = []
    if me_f is not None:
        r = me_f.pct_change().dropna()
        r = r[(r.index >= pd.Period("2010-07", "M")) & (r.index <= pd.Period("2021-03", "M"))]
        parts.append(pd.DataFrame({"r": r, "part": "futures"}))
    r = me_c.pct_change().dropna()
    r = r[(r.index >= pd.Period("2021-05", "M")) & (r.index <= pd.Period("2026-10", "M"))]
    parts.append(pd.DataFrame({"r": r, "part": "cfd"}))
    df = pd.concat(parts)
    df["in_season"] = df.index.month.isin([11, 12, 1, 2, 3, 4])
    return df


def c1_report(name, df):
    d, t = welch(df.loc[df.in_season, "r"], df.loc[~df.in_season, "r"])
    res = dict(months=len(df), in_months=int(df.in_season.sum()), out_months=int((~df.in_season).sum()),
               mean_in=df.loc[df.in_season, "r"].mean(), mean_out=df.loc[~df.in_season, "r"].mean(), diff=d, t=t)
    for part in ("futures", "cfd"):
        x = df[df.part == part]
        if len(x):
            res[f"diff_{part}"] = x.loc[x.in_season, "r"].mean() - x.loc[~x.in_season, "r"].mean()
            res[f"n_{part}"] = len(x)
    switch = (1 + df["r"].where(df.in_season, 0.0)).prod() - 1
    switches = df.index.year.nunique() * 2
    res["switch_total"] = (1 + switch) * (1 - 2 * POS_MULT * COST.get(name, 0.00005)) ** switches - 1
    res["buyhold_total"] = (1 + df["r"]).prod() - 1
    return res


print("=== C1 Sell in May: monthly returns, in season Nov-Apr vs out of season May-Oct")
c1 = {}
for name, fm in (("SPX500", "SPX500"), ("NAS100", "NAS100"), ("USA30", "USA30"), ("DEU30", None)):
    df = c1_monthly(fm, name)
    c1[name] = c1_report(name, df)
    r = c1[name]
    print(f"{name}: {r['months']} months ({r['in_months']} in, {r['out_months']} out); in {r['mean_in']*100:+.2f}%/mo, "
          f"out {r['mean_out']*100:+.2f}%/mo, diff {r['diff']*100:+.2f} pts, Welch t {r['t']:.2f}; "
          + (f"futures part diff {r.get('diff_futures', float('nan'))*100:+.2f} ({r.get('n_futures', 0)} mo), " if 'diff_futures' in r else "")
          + f"CFD part diff {r['diff_cfd']*100:+.2f} ({r['n_cfd']} mo); switch {r['switch_total']*100:+.0f}% vs buy and hold {r['buyhold_total']*100:+.0f}%")
s = c1["SPX500"]
c1_pass = s["diff"] > 0 and s["t"] >= 2.58 and s["diff_futures"] > 0 and s["diff_cfd"] > 0
print(f"C1 verdict (S&P 500): {'PASS' if c1_pass else 'FAIL'}  [diff>0 {s['diff']>0}, t>=2.58 {s['t']>=2.58}, "
      f"futures part>0 {s['diff_futures']>0}, CFD part>0 {s['diff_cfd']>0}]")
OUT["C1"] = dict(c1, verdict="PASS" if c1_pass else "FAIL")


# ---------------------------------------------------------------- C2: volatility targeting
def nw_t(y, x, lags=10):
    """OLS y = a + b x with a Newey-West t-stat for a."""
    X = np.column_stack([np.ones(len(x)), x]); y = np.asarray(y, float)
    beta = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ beta
    XtX_inv = np.linalg.inv(X.T @ X); S = (X * e[:, None]).T @ (X * e[:, None])
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        G = (X[L:] * e[L:, None]).T @ (X[:-L] * e[:-L, None])
        S += w * (G + G.T)
    V = XtX_inv @ S @ XtX_inv
    return beta[0], beta[1], beta[0] / np.sqrt(V[0, 0])


def c2_books(r, cost_side, target=0.15, cap=2.0, window=21, cost_mult=1.0):
    vol = r.rolling(window).std(ddof=1) * np.sqrt(252)
    w = np.minimum(cap, target / vol)                       # set at the close of day t, held over day t+1
    w_prev = w.shift(1)
    turn = (w - w_prev).abs().fillna(w.abs())
    managed = w_prev * r - (turn.shift(1) * cost_side * POS_MULT * cost_mult)
    df = pd.DataFrame({"r": r, "w": w_prev, "m": managed}).dropna()
    return df


def c2_report(df):
    a, b, t = nw_t(df["m"].to_numpy(), df["r"].to_numpy())
    sh = lambda x: x.mean() / x.std(ddof=1) * np.sqrt(252)
    dd = lambda x: ((1 + x).cumprod() / (1 + x).cumprod().cummax() - 1).min()
    return dict(days=len(df), alpha_ann=a * 252, beta=b, t_alpha=t, sharpe_managed=sh(df["m"]), sharpe_unmanaged=sh(df["r"]),
                avg_w=df["w"].mean(), maxdd_managed=dd(df["m"]), maxdd_unmanaged=dd(df["r"]))


print("\n=== C2 volatility targeting: w = min(2, 15% / 21-day vol), S&P 500 futures June 2010 to April 20, 2021")
spx = close_at_16(fut("SPX500")); spx = spx[spx.index <= pd.Timestamp("2021-04-20")]
r = spx.pct_change().dropna()
base = c2_books(r, COST["SPX500"])
rep = c2_report(base)
dbl = c2_report(c2_books(r, COST["SPX500"], cost_mult=2.0))
h1_ = c2_report(base[base.index < pd.Timestamp("2016-01-01")]); h2_ = c2_report(base[base.index >= pd.Timestamp("2016-01-01")])
print(f"S&P 500: {rep['days']} days; alpha {rep['alpha_ann']*100:+.2f}%/yr, beta {rep['beta']:.2f}, Newey-West t {rep['t_alpha']:.2f}; "
      f"Sharpe managed {rep['sharpe_managed']:.2f} vs unmanaged {rep['sharpe_unmanaged']:.2f}; average weight {rep['avg_w']:.2f}; "
      f"max drawdown {rep['maxdd_managed']*100:.1f}% vs {rep['maxdd_unmanaged']*100:.1f}%")
print(f"  double cost alpha {dbl['alpha_ann']*100:+.2f}%/yr (t {dbl['t_alpha']:.2f}); 2010-2015 alpha {h1_['alpha_ann']*100:+.2f}% (t {h1_['t_alpha']:.2f}); "
      f"2016-2021 alpha {h2_['alpha_ann']*100:+.2f}% (t {h2_['t_alpha']:.2f})")
c2_pass = rep["alpha_ann"] > 0 and rep["t_alpha"] >= 2.58 and rep["sharpe_managed"] > rep["sharpe_unmanaged"] \
    and dbl["alpha_ann"] > 0 and h1_["alpha_ann"] > 0 and h2_["alpha_ann"] > 0
print(f"C2 verdict (S&P 500): {'PASS' if c2_pass else 'FAIL'}")

# also reported: Nasdaq 100 futures 2010 to 2026
nq1 = close_at_16(fut("NAS100")); nq1 = nq1[nq1.index <= pd.Timestamp("2021-04-20")]
f2 = pd.read_csv(os.path.join(LAB, "data_fut", "NAS100_fut_1h.csv.gz"), parse_dates=["time"]).set_index("time")
t2 = f2.index.tz_convert(NY); sel = f2[t2.hour == 15]
nq2 = pd.DataFrame({"c": sel["close"].to_numpy(), "k": sel["contract"].to_numpy()}, index=pd.DatetimeIndex(sel.index.tz_convert(NY).date))
nq2 = nq2[~nq2.index.duplicated(keep="last")]
r2 = nq2["c"].pct_change().where(nq2["k"] == nq2["k"].shift(1)).dropna()
rq = pd.concat([nq1.pct_change().dropna(), r2])
rq = rq[~rq.index.duplicated(keep="first")]
nqr = c2_report(c2_books(rq, COST["NAS100"]))
print(f"Nasdaq 100 (also reported, June 2010 to Nov 2026): {nqr['days']} days; alpha {nqr['alpha_ann']*100:+.2f}%/yr, NW t {nqr['t_alpha']:.2f}; "
      f"Sharpe {nqr['sharpe_managed']:.2f} vs {nqr['sharpe_unmanaged']:.2f}; avg weight {nqr['avg_w']:.2f}; "
      f"max drawdown {nqr['maxdd_managed']*100:.1f}% vs {nqr['maxdd_unmanaged']*100:.1f}%")
OUT["C2"] = dict(spx=rep, spx_double_cost=dbl, spx_2010_2015=h1_, spx_2016_2021=h2_, nasdaq=nqr, verdict="PASS" if c2_pass else "FAIL")


# ---------------------------------------------------------------- C3: currency carry
FX = {"EURUSD": "euro", "GBPUSD": "pound", "AUDUSD": "Australian dollar", "USDJPY": "yen", "USDCAD": "Canadian dollar"}


def carry_series(m):
    """Carry at each roll, C = old / new - 1 from the import tool's roll factor; indexed by the first bar of the new contract."""
    a = fut(m, adj=True); u = fut(m, adj=False)
    df = pd.DataFrame({"adj": a["close"], "raw": u["close"], "k": u["contract"]}).dropna()
    df["ratio"] = df["adj"] / df["raw"]
    seg = (df["k"] != df["k"].shift(1)).cumsum()
    g = df.groupby(seg).agg(start=("ratio", lambda s: s.index[0]), ratio=("ratio", "median"))
    f = g["ratio"].shift(1) / g["ratio"]                   # factor applied at the roll into this segment
    c = (1.0 / f - 1.0).dropna()
    c.index = pd.DatetimeIndex(g.loc[c.index, "start"])
    return c


print("\n=== C3 currency carry: five CME currency futures, June 2010 to April 20, 2021")
closes, carry_daily, carries = {}, {}, {}
for m in FX:
    d = close_at_16(fut(m)); d = d[d.index <= pd.Timestamp("2021-04-20")]
    closes[m] = d
    c = carry_series(m); carries[m] = c
    # carry known from the first bar of the new contract; a daily close at 16:00 New York on that date or later uses it
    when = pd.DatetimeIndex(c.index.tz_convert(NY))
    known = pd.Series(c.to_numpy(), index=pd.DatetimeIndex([w.date() if w.hour < 16 else (w + pd.Timedelta(days=1)).date() for w in when]))
    known = known[~known.index.duplicated(keep="last")]
    carry_daily[m] = known
px = pd.DataFrame(closes).dropna()
ret = px.pct_change()
cd = pd.DataFrame({m: carry_daily[m].reindex(px.index.union(carry_daily[m].index)).ffill().reindex(px.index) for m in FX})
vol = ret.rolling(60).std(ddof=1)
for m in FX:
    q = carries[m]
    print(f"  {FX[m]:18s} rolls {len(q):3d}, average carry {q.mean()*4*100:+.2f}%/yr (min {q.min()*400:+.2f}, max {q.max()*400:+.2f})")


def run_book(kind="rank", cost_mult=1.0):
    w_now = pd.Series(0.0, index=list(FX)); held = None; rows = []
    dates = px.index
    for i, d in enumerate(dates[:-1]):
        cv = cd.loc[d]; sv = vol.loc[d]
        if cv.isna().any() or sv.isna().any():
            rows.append((dates[i + 1], 0.0, 0.0)); continue
        if kind == "rank":
            order = cv.sort_values()
            sign = pd.Series(0.0, index=list(FX)); sign[order.index[-2:]] = 1.0; sign[order.index[:2]] = -1.0
        else:
            sign = np.sign(cv).astype(float)
        key = tuple(sign.to_numpy())
        new_month = i == 0 or d.month != dates[i - 1].month
        if key != held or new_month:
            raw = sign / sv; tot = raw.abs().sum()
            w_new = raw / tot if tot > 0 else raw * 0
            held = key
        else:
            w_new = w_now
        cost = (w_new - w_now).abs().sum() * COST["EURUSD"] * POS_MULT * cost_mult
        w_now = w_new
        pnl = float((w_now * ret.loc[dates[i + 1]]).sum()) - cost
        rows.append((dates[i + 1], pnl, cost))
    b = pd.DataFrame(rows, columns=["date", "pnl", "cost"]).set_index("date")
    b.index = pd.DatetimeIndex(b.index)
    mo = b["pnl"].groupby(b.index.to_period("M")).sum()
    mo = mo[(mo.index >= pd.Period("2010-07", "M")) & (mo.index <= pd.Period("2021-03", "M"))]
    return b, mo


b, mo = run_book("rank")
_, mo2 = run_book("rank", cost_mult=2.0)
t_all = tstat(mo); h1m = mo[mo.index <= pd.Period("2015-12", "M")]; h2m = mo[mo.index >= pd.Period("2016-01", "M")]
print(f"Rank book (long top 2, short bottom 2): {len(mo)} months, average {mo.mean()*100:+.3f}%/mo ({mo.mean()*1200:+.2f}%/yr), "
      f"t {t_all:.2f}; 2010-2015 {h1m.mean()*100:+.3f}%/mo (t {tstat(h1m):.2f}), 2016-2021 {h2m.mean()*100:+.3f}%/mo (t {tstat(h2m):.2f}); "
      f"double cost {mo2.mean()*100:+.3f}%/mo; costs {b['cost'].sum()*100:.2f}% in all; Sharpe {mo.mean()/mo.std(ddof=1)*np.sqrt(12):.2f}")
c3_pass = mo.mean() > 0 and t_all >= 2.58 and h1m.mean() > 0 and h2m.mean() > 0 and mo2.mean() > 0
print(f"C3 verdict: {'PASS' if c3_pass else 'FAIL'}")
bt, mt = run_book("ts")
print(f"Time-series version (also reported): average {mt.mean()*100:+.3f}%/mo, t {tstat(mt):.2f}, Sharpe {mt.mean()/mt.std(ddof=1)*np.sqrt(12):.2f}")
lg = b.index  # positions summary: share of days each currency was long or short in the rank book
OUT["C3"] = dict(months=len(mo), mean_month=mo.mean(), t=t_all, mean_2010_2015=h1m.mean(), mean_2016_2021=h2m.mean(),
                 mean_double_cost=mo2.mean(), ts_mean=mt.mean(), ts_t=tstat(mt), verdict="PASS" if c3_pass else "FAIL",
                 avg_carry_ann={FX[m]: carries[m].mean() * 4 for m in FX})

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "studies_result.json"), "w") as fh:
    json.dump(OUT, fh, indent=1, default=float)
