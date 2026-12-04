"""Second program for Study 6: rebuilds every bet from the rules in predict/RULES.md, written
separately from study6.py (it imports nothing from study2, study3 or study6), then compares.

  python predict/weather/study6_verify.py      # after study6.py has run once

Differences in method on purpose: climate days come from local standard time, the high so far from a
running maximum, the HRRR and NBM choices from table joins, the k search over all five values at once,
and each bracket's chance from a closed form instead of summing whole degrees.
"""
from __future__ import annotations

import datetime as dt
import gzip
import math
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, OUT = os.path.join(HERE, "data"), os.path.join(HERE, "out")
HOURS = (9, 12, 15)
KS = np.array([0.0, 0.25, 0.5, 0.75, 1.0])


def std_offset_s(tz: str) -> int:
    """Standard-time UTC offset in seconds (January has no daylight time in the US)."""
    return int(dt.datetime(2025, 1, 15, 12, tzinfo=ZoneInfo(tz)).utcoffset().total_seconds())


def clock_epoch(day: dt.date, hour: int, tz: str) -> int:
    return int(dt.datetime(day.year, day.month, day.day, hour, tzinfo=ZoneInfo(tz)).timestamp())


def fee(p):
    return 0.07 * p * (1 - p)


# ---------------------------------------------------------------- inputs
def load_markets():
    mk = pd.read_csv(os.path.join(DATA, "markets.csv"))
    mk["event_date"] = pd.to_datetime(mk["event_date"]).dt.date
    # strikes the archive left blank, read from the ticker (B70.5 = 70 to 71; T above/below the event's brackets)
    miss = mk["strike_type"].isna() | (mk["floor_strike"].isna() & mk["cap_strike"].isna())
    for i in mk.index[miss]:
        tk = mk.at[i, "ticker"]
        suf = tk.rsplit("-", 1)[1]
        num = float(suf[1:])
        sib = mk[mk["event_ticker"] == mk.at[i, "event_ticker"]]["ticker"].str.rsplit("-", n=1).str[1]
        bvals = [float(s[1:]) for s in sib if s.startswith("B")]
        if suf[0] == "B":
            mk.loc[i, ["strike_type", "floor_strike", "cap_strike"]] = ["between", num - 0.5, num + 0.5]
        elif bvals and num > max(bvals):
            mk.loc[i, ["strike_type", "floor_strike", "cap_strike"]] = ["greater", num, np.nan]
        elif bvals and num < min(bvals):
            mk.loc[i, ["strike_type", "floor_strike", "cap_strike"]] = ["less", np.nan, num]
    return mk


def readings_table(stations: dict, need: pd.DataFrame) -> pd.DataFrame:
    """M, C and freshness for each (station, date, hour) in `need`, via a running max within the climate day."""
    a = pd.read_csv(os.path.join(DATA, "asos_temps.csv.gz"), dtype={"station": str})
    a = a[pd.to_numeric(a["tc10"], errors="coerce").notna()].copy()
    c10 = a["tc10"].astype(float).astype(int).to_numpy()
    a["tf"] = (c10 * 18 + 3200 + 50) // 100
    a["ep"] = (pd.to_datetime(a["valid"], utc=True) - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)
    a = a.groupby(["station", "ep"], as_index=False)["tf"].max()
    out = []
    for st, g in a.groupby("station"):
        if st not in stations:
            continue
        off = std_offset_s(stations[st])
        g = g.sort_values("ep")
        ep = g["ep"].to_numpy(dtype=np.int64)
        tf = g["tf"].to_numpy(dtype=np.int64)
        cday = (ep + off) // 86400                     # local-standard-time day number
        runmax = pd.Series(tf).groupby(cday).cummax().to_numpy()
        nd = need[need["station"] == st]
        for r in nd.itertuples(index=False):
            cut = r.snap - 300
            dnum = (dt.datetime(r.date.year, r.date.month, r.date.day) - dt.datetime(1970, 1, 1)).days
            i = int(np.searchsorted(ep, cut, side="right")) - 1
            if i < 0 or cday[i] != dnum:
                out.append((st, r.date, r.hour, np.nan, np.nan, False))
                continue
            out.append((st, r.date, r.hour, float(runmax[i]), float(tf[i]), bool(ep[i] >= cut - 5400)))
    return pd.DataFrame(out, columns=["station", "date", "hour", "M", "C", "fresh"])


def hrrr_table(need: pd.DataFrame) -> pd.DataFrame:
    h = pd.read_csv(os.path.join(DATA, "hrrr_t2m.csv.gz"), dtype={"station": str})
    h["t2m_f"] = pd.to_numeric(h["t2m_f"], errors="coerce")
    h = h.dropna(subset=["t2m_f"])
    res = need[["station", "date", "hour", "snap", "end"]].copy()
    res["Xh"] = np.nan
    res["Eh"] = np.nan
    res["hinit"] = np.nan
    todo = res.index
    for back in (2, 3, 4):
        if len(todo) == 0:
            break
        q = res.loc[todo, ["station", "snap", "end"]].copy()
        q["init"] = q["snap"] - back * 3600
        q["last"] = (q["end"] - q["init"]) // 3600
        q["maxf"] = np.where((q["init"] // 3600) % 6 == 0, 48, 18)
        q = q[q["last"] <= q["maxf"]]
        q["n_need"] = q["last"] - back + 1
        q = q.reset_index().rename(columns={"index": "row"})
        j = q.merge(h, on=["station", "init"], how="inner")
        j = j[(j["f"] >= back) & (j["f"] <= j["last"])]
        agg = j.groupby("row").agg(n=("f", "nunique"), X=("t2m_f", "max"))
        first = j[j["f"] == back].set_index("row")["t2m_f"]
        agg = agg.join(first.rename("E"))
        agg = agg.join(q.set_index("row")[["n_need", "init"]])
        good = agg[(agg["n"] == agg["n_need"]) & agg["E"].notna()]
        res.loc[good.index, "Xh"] = good["X"]
        res.loc[good.index, "Eh"] = good["E"]
        res.loc[good.index, "hinit"] = good["init"]
        todo = todo.difference(good.index)
    return res


def nbm_table(need: pd.DataFrame) -> pd.DataFrame:
    n = pd.read_csv(os.path.join(DATA, "nbm_tmp.csv.gz"), dtype={"station": str})
    to_ep = lambda s: (pd.to_datetime(s, utc=True) - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)  # noqa: E731
    n["rt"] = to_ep(n["runtime"])
    n["ft"] = to_ep(n["ftime"])
    n["tmp"] = pd.to_numeric(n["tmp"], errors="coerce")
    n["txn"] = pd.to_numeric(n["txn"], errors="coerce")
    n = n.drop_duplicates(["station", "rt", "ft"], keep="last")
    tmp = n[n["tmp"].notna()]
    span = tmp.groupby(["station", "rt"]).agg(t0=("ft", "min"), t1=("ft", "max")).reset_index()
    txn = n[n["txn"].notna()][["station", "rt", "ft", "txn"]]
    out = []
    span_by = {st: g.sort_values("rt") for st, g in span.groupby("station")}
    tmp_by = {k: g.sort_values("ft") for k, g in tmp.groupby(["station", "rt"])}
    txn_by = {(s, r, f): x for s, r, f, x in zip(txn["station"], txn["rt"], txn["ft"], txn["txn"])}
    for r in need.itertuples(index=False):
        sp = span_by.get(r.station)
        if sp is None:
            out.append((np.nan, np.nan, np.nan))
            continue
        valid = int((dt.datetime(r.date.year, r.date.month, r.date.day) - dt.datetime(1970, 1, 1)).total_seconds()) + 86400
        c = sp[(sp["rt"] <= r.snap - 7200) & (sp["t0"] <= r.snap) & (sp["t1"] > r.snap)]
        c = c[[(r.station, int(x), valid) in txn_by for x in c["rt"]]]     # the amendment: the run lists the day's max
        if c.empty:
            out.append((np.nan, np.nan, np.nan))
            continue
        rt = int(c["rt"].max())
        g = tmp_by[(r.station, rt)]
        before = g[g["ft"] <= r.snap].iloc[-1]
        after = g[g["ft"] > r.snap].iloc[0]
        e = before["tmp"] + (after["tmp"] - before["tmp"]) * (r.snap - before["ft"]) / (after["ft"] - before["ft"])
        out.append((float(txn_by[(r.station, rt, valid)]), float(e), rt))
    res = need[["station", "date", "hour"]].copy()
    res[["Xn", "En", "nrun"]] = pd.DataFrame(out, index=res.index)
    return res


# ---------------------------------------------------------------- model
def truncated_cdf(x, mu, sigma, M):
    """P(H <= x) for the whole-degree high, H >= M."""
    if x < M:
        return 0.0
    z0 = norm.sf((M - 0.5 - mu) / sigma)
    if z0 < 1e-15:
        return 1.0
    return float((z0 - norm.sf((x + 0.5 - mu) / sigma)) / z0)


def bracket_q(kind, lo, hi, mu, sigma, M):
    if kind == "less":
        return truncated_cdf(math.ceil(float(hi)) - 1, mu, sigma, M)
    if kind == "greater":
        return 1.0 - truncated_cdf(math.floor(float(lo)), mu, sigma, M)
    a, b = math.ceil(float(lo)), math.floor(float(hi))
    if b < a:
        return 0.0
    return truncated_cdf(b, mu, sigma, M) - truncated_cdf(a - 1, mu, sigma, M)


def best_k(M, C, X, E, H):
    F = np.maximum(M[None, :], X[None, :] + KS[:, None] * (C - E)[None, :])
    b = (F - H[None, :]).mean(axis=1)
    e = ((F - b[:, None] - H[None, :]) ** 2).mean(axis=1)
    i = int(np.flatnonzero(e <= e.min() + 1e-12)[0])
    return KS[i], b[i], e[i]


def main():
    mk = load_markets()
    stations = dict(mk.groupby("station")["tz"].first())
    first, last = dt.date(2024, 10, 1), max(mk["event_date"])
    rows = []
    for st, tz in stations.items():
        off = std_offset_s(tz)
        d = first
        while d <= last:
            nxt = d + dt.timedelta(days=1)
            end = int((dt.datetime(nxt.year, nxt.month, nxt.day) - dt.datetime(1970, 1, 1)).total_seconds()) - off
            for h in HOURS:
                rows.append((st, d, h, clock_epoch(d, h, tz), end))
            d = nxt
    need = pd.DataFrame(rows, columns=["station", "date", "hour", "snap", "end"])
    rdg = readings_table(stations, need)
    hr = hrrr_table(need)
    nb = nbm_table(need)
    cli = pd.read_csv(os.path.join(DATA, "cli_high.csv.gz"))
    cli["date"] = pd.to_datetime(cli["date"]).dt.date
    cli["H"] = pd.to_numeric(cli["high"], errors="coerce")
    cli = cli.dropna(subset=["H"]).drop_duplicates(["station", "date"], keep="last")[["station", "date", "H"]]
    inp = need.merge(rdg, on=["station", "date", "hour"]).merge(hr[["station", "date", "hour", "Xh", "Eh", "hinit"]],
                                                                  on=["station", "date", "hour"])
    inp = inp.merge(nb, on=["station", "date", "hour"]).merge(cli, on=["station", "date"], how="left")
    inp["usable"] = inp["M"].notna() & inp["fresh"] & inp["Xh"].notna() & inp["Xn"].notna()
    inp["trainable"] = inp["usable"] & inp["H"].notna()
    assert (inp.loc[inp["hinit"].notna(), "hinit"] <= inp.loc[inp["hinit"].notna(), "snap"] - 7200).all()
    assert (inp.loc[inp["nrun"].notna(), "nrun"] <= inp.loc[inp["nrun"].notna(), "snap"] - 7200).all()

    # quotes
    c = pd.concat([pd.read_csv(os.path.join(DATA, "candles0912.csv.gz")), pd.read_csv(os.path.join(DATA, "candles15.csv.gz"))])
    ms = mk.merge(pd.DataFrame({"hour": HOURS}), how="cross")
    ms["snap"] = [clock_epoch(d, h, tz) for d, h, tz in zip(ms["event_date"], ms["hour"], ms["tz"])]
    c = c.merge(ms[["ticker", "hour", "snap"]], left_on=["ticker", "end_ts"], right_on=["ticker", "snap"])
    c = c.drop_duplicates(["ticker", "hour"])
    ms = ms.merge(c[["ticker", "hour", "yes_bid", "yes_ask"]], on=["ticker", "hour"])
    ms = ms[(ms["yes_bid"] > 0) & (ms["yes_ask"] < 1) & (ms["yes_ask"] > ms["yes_bid"]) & (ms["yes_ask"] - ms["yes_bid"] <= 0.10 + 1e-9)]
    ms = ms.merge(inp[inp["usable"]].rename(columns={"date": "event_date"})[["station", "event_date", "hour", "M", "C", "Xh", "Eh", "Xn", "En"]],
                  on=["station", "event_date", "hour"])

    # the model, per station, hour and event day
    models = {}
    for (st, h), g in inp[inp["trainable"]].groupby(["station", "hour"]):
        g = g.sort_values("date")
        dates = np.array(g["date"].tolist())
        arr = {k: g[k].to_numpy(dtype=float) for k in ("M", "C", "Xh", "Eh", "Xn", "En", "H")}
        for d in sorted(set(ms.loc[(ms["station"] == st) & (ms["hour"] == h), "event_date"])):
            sel = (dates >= d - dt.timedelta(days=90)) & (dates < d)
            if sel.sum() < 60:
                continue
            w = {k: v[sel] for k, v in arr.items()}
            kh = best_k(w["M"], w["C"], w["Xh"], w["Eh"], w["H"])
            kn = best_k(w["M"], w["C"], w["Xn"], w["En"], w["H"])
            wh = (1 / max(kh[2], 1e-12)) / (1 / max(kh[2], 1e-12) + 1 / max(kn[2], 1e-12))
            fh = np.maximum(w["M"], w["Xh"] + kh[0] * (w["C"] - w["Eh"])) - kh[1]
            fn = np.maximum(w["M"], w["Xn"] + kn[0] * (w["C"] - w["En"])) - kn[1]
            sig = max(math.sqrt(float(np.mean((wh * fh + (1 - wh) * fn - w["H"]) ** 2))), 0.5)
            models[(st, h, d)] = (kh, kn, wh, sig)

    bets = []
    for r in ms.itertuples(index=False):
        mdl = models.get((r.station, r.hour, r.event_date))
        if mdl is None:
            continue
        kh, kn, wh, sig = mdl
        gh = max(r.M, r.Xh + kh[0] * (r.C - r.Eh)) - kh[1]
        gn = max(r.M, r.Xn + kn[0] * (r.C - r.En)) - kn[1]
        mu = wh * gh + (1 - wh) * gn
        q = bracket_q(r.strike_type, r.floor_strike, r.cap_strike, mu, sig, int(r.M))
        won = r.result == "yes"
        if q - r.yes_ask - fee(r.yes_ask) >= 0.05:
            side, cost, w_ = "yes", r.yes_ask, won
        elif (1 - q) - (1 - r.yes_bid) - fee(1 - r.yes_bid) >= 0.05:
            side, cost, w_ = "no", 1 - r.yes_bid, not won
        else:
            continue
        pnl = (1.0 if w_ else 0.0) - cost - fee(cost)
        bets.append(("6a", r.ticker, r.hour, side, cost, pnl, q))
        if r.hour in (12, 15) and 0.20 - 1e-9 <= cost <= 0.50 + 1e-9:
            bets.append(("6b", r.ticker, r.hour, side, cost, pnl, q))
    mine = pd.DataFrame(bets, columns=["rule", "ticker", "hour", "side", "cost", "pnl", "q"])

    theirs = pd.read_csv(os.path.join(OUT, "study6_bets.csv"))
    j = mine.merge(theirs, on=["rule", "ticker", "hour"], how="outer", suffixes=("_v", "_s"), indicator=True)
    only_v, only_s = int((j["_merge"] == "left_only").sum()), int((j["_merge"] == "right_only").sum())
    both = j[j["_merge"] == "both"]
    side_diff = int((both["side_v"] != both["side_s"]).sum())
    cost_diff = float((both["cost_v"] - both["cost_s"]).abs().max()) if len(both) else 0.0
    pnl_diff = float((both["pnl_v"] - both["pnl_s"]).abs().max()) if len(both) else 0.0
    q_diff = float((both["q_v"] - both["q_s"]).abs().max()) if len(both) else 0.0
    for rule in ("6a", "6b"):
        a, b = mine[mine["rule"] == rule], theirs[theirs["rule"] == rule]
        print(f"{rule}: rebuilt {len(a)} bets, total {a['pnl'].sum():+.4f}; study6.py {len(b)} bets, total {b['pnl'].sum():+.4f}")
    print(f"only in the rebuild {only_v}, only in study6.py {only_s}, side differences {side_diff}, "
          f"largest cost gap {cost_diff:.2e}, pnl gap {pnl_diff:.2e}, chance gap {q_diff:.2e}")
    ok = only_v == 0 and only_s == 0 and side_diff == 0 and cost_diff < 1e-9 and pnl_diff < 1e-9
    print("MATCH" if ok else "MISMATCH")
    if not ok:
        j[j["_merge"] != "both"].head(20).to_csv(sys.stdout, index=False)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
