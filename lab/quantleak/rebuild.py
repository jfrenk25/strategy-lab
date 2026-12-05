"""Study 19, part C: a second program, written separately from studies.py, that rebuilds the headline numbers.
Different code paths: zoneinfo hour selection, scipy/statsmodels statistics, a vectorised carry book."""
import os, sys, zoneinfo
import numpy as np, pandas as pd
from scipy import stats
import statsmodels.api as sm
LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, LAB); from costs import COST
TZ = zoneinfo.ZoneInfo("America/New_York")

def read(path):
    d = pd.read_csv(path); d["time"] = pd.to_datetime(d["time"], utc=True); return d

def daily16(d):
    loc = d["time"].dt.tz_convert(TZ)
    x = d.loc[loc.dt.hour == 15].copy(); x["day"] = loc[loc.dt.hour == 15].dt.date
    return x.groupby("day").last()

# C1
def monthly(path, start, end):
    x = daily16(read(path)); s = pd.Series(x["close"].to_numpy(), index=pd.to_datetime(list(x.index)))
    me = s.resample("ME").last().dropna(); r = me.pct_change().dropna()
    return r[(r.index >= start) & (r.index <= end)]
for m in ("SPX500", "NAS100", "USA30"):
    r = pd.concat([monthly(f"{LAB}/data_fut/{m}_fut_1h_long_adj.csv.gz", "2010-07-01", "2021-03-31"),
                   monthly(f"{LAB}/data_new/{m}_1h.csv.gz" if os.path.exists(f"{LAB}/data_new/{m}_1h.csv.gz") else f"{LAB}/data/{m}_1h.csv.gz", "2021-05-01", "2026-10-31")])
    ins = r.index.month.isin([11, 12, 1, 2, 3, 4])
    t = stats.ttest_ind(r[ins], r[~ins], equal_var=False)
    print(f"C1 {m}: n {len(r)}, diff {(r[ins].mean()-r[~ins].mean())*100:+.2f} pts, Welch t {t.statistic:.2f}")

# C2
x = daily16(read(f"{LAB}/data_fut/SPX500_fut_1h_long_adj.csv.gz")); s = pd.Series(x["close"].to_numpy(), index=pd.to_datetime(list(x.index)))
s = s[s.index <= "2021-04-20"]; r = s.pct_change().dropna().to_numpy()
w = np.full(len(r), np.nan)
for i in range(20, len(r)):
    w[i] = min(2.0, 0.15 / (np.std(r[i-20:i+1], ddof=1) * np.sqrt(252)))
m = np.full(len(r), np.nan)
for i in range(21, len(r)):
    m[i] = w[i-1] * r[i] - abs(w[i-1] - (w[i-2] if not np.isnan(w[i-2]) else 0.0)) * COST["SPX500"] * 2
ok = ~np.isnan(m)
res = sm.OLS(m[ok], sm.add_constant(r[ok])).fit(cov_type="HAC", cov_kwds={"maxlags": 10})
print(f"C2 S&P: days {ok.sum()}, alpha {res.params[0]*252*100:+.2f}%/yr, t {res.tvalues[0]:.2f}, Sharpe {m[ok].mean()/m[ok].std(ddof=1)*np.sqrt(252):.2f} vs {r[ok].mean()/r[ok].std(ddof=1)*np.sqrt(252):.2f}")

# C3 (carry recovered from the as-traded file's contract changes and the adjusted file, rebuilt independently)
FX = ["EURUSD", "GBPUSD", "AUDUSD", "USDJPY", "USDCAD"]
cl, car = {}, {}
for f in FX:
    a = read(f"{LAB}/data_fut/{f}_fut_1h_long_adj.csv.gz"); u = read(f"{LAB}/data_fut/{f}_fut_1h_long.csv.gz")
    j = u[["time", "close", "contract"]].merge(a[["time", "close"]], on="time", suffixes=("_u", "_a"))
    j["ratio"] = j["close_a"] / j["close_u"]
    chg = j.index[j["contract"].ne(j["contract"].shift())][1:]
    vals = []
    for k in chg:
        before = j.loc[:k-1].iloc[-1]["ratio"]; after = j.loc[k]["ratio"]
        when = j.loc[k, "time"].tz_convert(TZ)
        day = when.date() if when.hour < 16 else (when + pd.Timedelta(days=1)).date()
        vals.append((pd.Timestamp(day), before / after - 0))
    c = pd.Series([1 / v - 1 for _, v in vals], index=[d for d, _ in vals]); c = c[~c.index.duplicated(keep="last")]
    car[f] = c
    d16 = daily16(a); cl[f] = pd.Series(d16["close"].to_numpy(), index=pd.to_datetime(list(d16.index)))
px = pd.DataFrame(cl).dropna(); px = px[px.index <= "2021-04-20"]; ret = px.pct_change()
C = pd.DataFrame({f: car[f].reindex(px.index.union(car[f].index)).ffill().reindex(px.index) for f in FX})
V = ret.rolling(60).std(ddof=1)
rk = C.rank(axis=1)
sign = (rk >= 4).astype(float) - (rk <= 2).astype(float)
sign[C.isna().any(axis=1) | V.isna().any(axis=1)] = 0.0
key = sign.astype(int).astype(str).agg("".join, axis=1)
reset = (key != key.shift()) | (px.index.to_period("M") != pd.Series(px.index, index=px.index).shift().dt.to_period("M"))
raw = sign / V; wt = raw.div(raw.abs().sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
W = wt.where(reset).ffill().fillna(0.0)
cost = W.diff().abs().sum(axis=1).fillna(W.abs().sum(axis=1)) * COST["EURUSD"] * 2
pnl = (W.shift(1) * ret).sum(axis=1) - cost.shift(1).fillna(0.0)
mo = pnl.groupby(pnl.index.to_period("M")).sum(); mo = mo[(mo.index >= pd.Period("2010-07", "M")) & (mo.index <= pd.Period("2021-03", "M"))]
print(f"C3 rank book: months {len(mo)}, average {mo.mean()*100:+.3f}%/mo, t {mo.mean()/(mo.std(ddof=1)/np.sqrt(len(mo))):.2f}")
