"""Prediction-lab Study 6: the Weather Edge Finder scanner, rebuilt.

The rules are in predict/RULES.md (Study 6), written before the data was downloaded.
One run:  python predict/weather/study6.py
Writes predict/weather/out/study6_bets.csv, study6_inputs.csv, study6_markets.csv and study6_result.json.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study2 as s2  # noqa: E402  (shared, tested pieces: strikes, fees, verdict, calibration)
import study3 as s3  # noqa: E402  (readings and the climate day)

DATA, OUT = s2.DATA, s2.OUT
SNAP_HOURS = (9, 12, 15)
CUTOFF_S = 5 * 60            # readings valid at or before 5 minutes before the snapshot
FRESH_S = 90 * 60            # the latest reading within 90 minutes of the cutoff
HRRR_BACKS = (2, 3, 4)       # run made 2 hours before the snapshot; 3 and 4 only if it is short an hour
NBM_LAG_S = 2 * 3600         # NBM run issued at least 2 hours before the snapshot
WINDOW_DAYS = 90
MIN_DAYS = 60
K_GRID = (0.0, 0.25, 0.5, 0.75, 1.0)
SIGMA_MIN = 0.5
EDGE = 0.05
MAX_SPREAD = 0.10
B_HOURS = (12, 15)
B_COST = (0.20, 0.50)
BARS = {"6a": 3.1184286123025298, "6b": 3.143980287069073}
FIRST_DAY = dt.date(2024, 10, 1)     # first day with HRRR data (windows for January 1, 2025 start October 3)
SOURCES = ("h", "n")                 # HRRR, NBM


# ---------------------------------------------------------------- time
def snap_ts(day: dt.date, tz: str, hour: int) -> int:
    return s2.local_ts(day, hour, tz)


def day_end(day: dt.date, tz: str) -> int:
    """End of the climate day: midnight local standard time at the end of `day`."""
    return s3.climate_day_start(day + dt.timedelta(days=1), tz)


def max_fhour(init: int) -> int:
    return 48 if (init // 3600) % 6 == 0 else 18


# ---------------------------------------------------------------- readings
def readings_at(rd: dict, station: str, day: dt.date, tz: str, hour: int):
    """High so far M, latest C, and whether C is fresh, from the climate-day start to the cutoff."""
    if station not in rd:
        return None, None, False
    ts, tf = rd[station]
    start = s3.climate_day_start(day, tz)
    cutoff = snap_ts(day, tz, hour) - CUTOFF_S
    lo = int(np.searchsorted(ts, start, side="left"))
    hi = int(np.searchsorted(ts, cutoff, side="right"))
    if hi <= lo:
        return None, None, False
    return int(tf[lo:hi].max()), int(tf[hi - 1]), bool(ts[hi - 1] >= cutoff - FRESH_S)


# ---------------------------------------------------------------- HRRR
def load_hrrr(path: str) -> dict:
    """(station, init epoch) -> array of 49 hourly values in F by forecast hour (NaN where absent)."""
    h = pd.read_csv(path, dtype={"station": str})
    h["t2m_f"] = pd.to_numeric(h["t2m_f"], errors="coerce")
    h = h.dropna(subset=["t2m_f"])
    h["init"] = h["init"].astype(np.int64)
    h["f"] = h["f"].astype(int)
    piv = h.pivot_table(index=["station", "init"], columns="f", values="t2m_f", aggfunc="last")
    arr = np.full((len(piv), 49), np.nan)
    arr[:, piv.columns.to_numpy(dtype=int)] = piv.to_numpy(dtype=float)
    return {(st, int(i)): arr[n] for n, (st, i) in enumerate(piv.index)}


def hrrr_pick(hv: dict, station: str, day: dt.date, tz: str, hour: int):
    """(X, E, init, hours back) from the run made 2 hours before the snapshot, or 3 or 4 hours before
    if the newer run is short an hour and the older run reaches the end of the climate day."""
    snap = snap_ts(day, tz, hour)
    end = day_end(day, tz)
    for back in HRRR_BACKS:
        init = snap - back * 3600
        last = (end - init) // 3600
        if last > max_fhour(init):
            continue
        a = hv.get((station, init))
        if a is None:
            continue
        seg = a[back:last + 1]
        if len(seg) != last - back + 1 or np.isnan(seg).any():
            continue
        return float(seg.max()), float(seg[0]), int(init), back
    return None


# ---------------------------------------------------------------- NBM
def load_nbm6(path: str) -> dict:
    """station -> (sorted run epochs, [(run, tmp times, tmp values, {valid: txn})])."""
    df = pd.read_csv(path, dtype={"station": str})
    df["runtime"] = s2.to_epoch(pd.to_datetime(df["runtime"], utc=True))
    df["ftime"] = s2.to_epoch(pd.to_datetime(df["ftime"], utc=True))
    df["tmp"] = pd.to_numeric(df["tmp"], errors="coerce")
    df["txn"] = pd.to_numeric(df["txn"], errors="coerce")
    df = df.drop_duplicates(["station", "runtime", "ftime"], keep="last").sort_values(["station", "runtime", "ftime"])
    out = {}
    for st, g in df.groupby("station"):
        runs = []
        for rt, gr in g.groupby("runtime"):
            t = gr[gr["tmp"].notna()]
            x = gr[gr["txn"].notna()]
            runs.append((int(rt), t["ftime"].to_numpy(dtype=np.int64), t["tmp"].to_numpy(dtype=float),
                         {int(v): float(k) for v, k in zip(x["ftime"], x["txn"])}))
        out[st] = (np.array([r[0] for r in runs], dtype=np.int64), runs)
    return out


def nbm_pick(nb: dict, station: str, day: dt.date, tz: str, hour: int):
    """(X, E, run) from the latest run issued 2+ hours before the snapshot whose 3-hourly temperatures
    lie on both sides of it and that lists a max temperature for the day (valid 00 UTC next day; the
    December 4 amendment): X that max, E the temperature interpolated to the snapshot."""
    if station not in nb:
        return None
    rts, runs = nb[station]
    snap = snap_ts(day, tz, hour)
    valid = int(dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc).timestamp()) + 86400
    k = int(np.searchsorted(rts, snap - NBM_LAG_S, side="right")) - 1
    while k >= 0:
        rt, ft, tmp, txn = runs[k]
        j = int(np.searchsorted(ft, snap, side="right"))       # ft[j-1] <= snap < ft[j]
        if 1 <= j < len(ft) and valid in txn:
            t1, t2, v1, v2 = int(ft[j - 1]), int(ft[j]), float(tmp[j - 1]), float(tmp[j])
            e = v1 + (v2 - v1) * (snap - t1) / (t2 - t1)
            return float(txn[valid]), float(e), int(rt)
        k -= 1
    return None


# ---------------------------------------------------------------- inputs per station, day and snapshot
def build_inputs(rd: dict, hv: dict, nb: dict, cli: pd.DataFrame, stations: dict, first: dt.date, last: dt.date) -> pd.DataFrame:
    high = {(s, d): h for s, d, h in zip(cli["station"], cli["date"], cli["high"])}
    rows = []
    for st, tz in sorted(stations.items()):
        day = first
        while day <= last:
            H = high.get((st, day))
            for hour in SNAP_HOURS:
                M, C, fresh = readings_at(rd, st, day, tz, hour)
                hp = hrrr_pick(hv, st, day, tz, hour)
                npk = nbm_pick(nb, st, day, tz, hour)
                rows.append({"station": st, "date": day, "hour": hour, "snap": snap_ts(day, tz, hour),
                             "M": M, "C": C, "fresh": fresh, "H": H,
                             "Xh": hp[0] if hp else np.nan, "Eh": hp[1] if hp else np.nan,
                             "hrrr_init": hp[2] if hp else np.nan, "hrrr_back": hp[3] if hp else np.nan,
                             "Xn": npk[0] if npk else np.nan, "En": npk[1] if npk else np.nan,
                             "nbm_run": npk[2] if npk else np.nan})
            day += dt.timedelta(days=1)
    df = pd.DataFrame(rows)
    df["M"] = pd.to_numeric(df["M"], errors="coerce")
    df["C"] = pd.to_numeric(df["C"], errors="coerce")
    df["H"] = pd.to_numeric(df["H"], errors="coerce")
    df["fresh"] = df["fresh"].astype(bool)
    df["pred_ok"] = df["M"].notna() & df["fresh"] & df["Xh"].notna() & df["Xn"].notna()
    df["train_ok"] = df["pred_ok"] & df["H"].notna()
    return df


# ---------------------------------------------------------------- the model
def source_high(M, C, X, E, k):
    return np.maximum(M, X + k * (C - E))


def fit_source(M, C, X, E, H):
    """(k, bias, mean squared error): the k in K_GRID with the smallest error, the smaller k on a tie."""
    best = None
    for k in K_GRID:
        F = source_high(M, C, X, E, k)
        b = float(np.mean(F - H))
        e = float(np.mean((F - b - H) ** 2))
        if best is None or e < best[2] - 1e-12:
            best = (k, b, e)
    return best


def fit_and_forecast(win: dict, today: dict):
    """win: arrays M, C, Xh, Eh, Xn, En, H over the window days; today: the same scalars, without H.
    Returns mu, sigma and the fitted pieces."""
    fits = {s: fit_source(win["M"], win["C"], win["X" + s], win["E" + s], win["H"]) for s in SOURCES}
    inv = {s: 1.0 / max(fits[s][2], 1e-12) for s in SOURCES}
    w = {s: inv[s] / sum(inv.values()) for s in SOURCES}

    def corrected(s, d):
        k, b, _ = fits[s]
        return source_high(d["M"], d["C"], d["X" + s], d["E" + s], k) - b

    blend_win = sum(w[s] * corrected(s, win) for s in SOURCES)
    sigma = max(float(np.sqrt(np.mean((blend_win - win["H"]) ** 2))), SIGMA_MIN)
    mu = float(sum(w[s] * float(corrected(s, today)) for s in SOURCES))
    return mu, sigma, fits, w


def high_dist(mu: float, sigma: float, M: int):
    """Whole-degree highs h >= M and their chances: a normal (mu, sigma) rounded to whole degrees,
    with nothing below M, scaled to add to 1."""
    top = max(M, int(math.ceil(mu + 12 * sigma))) + 1
    hs = np.arange(M, top + 1)
    p = norm.sf((hs - 0.5 - mu) / sigma) - norm.sf((hs + 0.5 - mu) / sigma)
    total = float(norm.sf((M - 0.5 - mu) / sigma))
    if total < 1e-15:
        p = np.zeros(len(hs))
        p[0] = 1.0
    else:
        p = p / total
    return hs, p


def chance(strike_type, floor, cap, hs: np.ndarray, p: np.ndarray) -> float:
    if strike_type == "less":
        m = hs < float(cap)
    elif strike_type == "greater":
        m = hs > float(floor)
    elif strike_type == "between":
        m = (hs >= float(floor)) & (hs <= float(cap))
    else:
        raise ValueError(strike_type)
    return float(p[m].sum())


def fit_models(inp: pd.DataFrame, want: set) -> pd.DataFrame:
    """mu and sigma for each (station, date, hour) in `want`, from the 90 days before (train_ok days only)."""
    out = []
    for (st, hour), g in inp.groupby(["station", "hour"]):
        g = g.sort_values("date")
        tr = g[g["train_ok"]]
        ords = np.array([d.toordinal() for d in tr["date"]], dtype=np.int64)
        cols = {c: tr[c].to_numpy(dtype=float) for c in ("M", "C", "Xh", "Eh", "Xn", "En", "H")}
        for r in g[g["pred_ok"]].itertuples(index=False):
            if (st, r.date, hour) not in want:
                continue
            o = r.date.toordinal()
            j0 = int(np.searchsorted(ords, o - WINDOW_DAYS, side="left"))
            j1 = int(np.searchsorted(ords, o, side="left"))          # strictly before the event day
            n = j1 - j0
            rec = {"station": st, "date": r.date, "hour": hour, "n_window": n}
            if n >= MIN_DAYS:
                win = {c: v[j0:j1] for c, v in cols.items()}
                today = {"M": float(r.M), "C": float(r.C), "Xh": r.Xh, "Eh": r.Eh, "Xn": r.Xn, "En": r.En}
                mu, sigma, fits, w = fit_and_forecast(win, today)
                rec.update({"mu": mu, "sigma": sigma, "w_h": w["h"],
                            "k_h": fits["h"][0], "b_h": fits["h"][1], "e_h": fits["h"][2],
                            "k_n": fits["n"][0], "b_n": fits["n"][1], "e_n": fits["n"][2],
                            "win_first": ords[j0], "win_last": ords[j1 - 1]})
            out.append(rec)
    return pd.DataFrame(out)


# ---------------------------------------------------------------- the rules
def taker_bet(base: dict, rule: str, side: str, cost: float, yes_won: bool, q_side: float) -> dict:
    fee = s2.taker_fee(cost)
    win = yes_won if side == "yes" else not yes_won
    worse = min(cost + 0.01, 0.99)
    return {**base, "rule": rule, "side": side, "cost": cost, "fee": fee, "edge": q_side - cost - fee,
            "pnl": (1.0 if win else 0.0) - cost - fee,
            "pnl_worse": (1.0 if win else 0.0) - (cost + 0.01) - s2.taker_fee(worse)}


def rule_6a(m: pd.DataFrame) -> list:
    bets = []
    for r in m.itertuples(index=False):
        base = {"ticker": r.ticker, "city": r.city, "event_date": r.event_date, "hour": r.hour,
                "q": r.q, "bid": r.yes_bid, "ask": r.yes_ask, "M": r.M, "mu": r.mu, "sigma": r.sigma}
        no_cost = 1.0 - r.yes_bid
        if r.q - r.yes_ask - s2.taker_fee(r.yes_ask) >= EDGE:
            bets.append(taker_bet(base, "6a", "yes", r.yes_ask, bool(r.yes_won), r.q))
        elif (1.0 - r.q) - no_cost - s2.taker_fee(no_cost) >= EDGE:
            bets.append(taker_bet(base, "6a", "no", no_cost, bool(r.yes_won), 1.0 - r.q))
    return bets


def rule_6b(bets_6a: pd.DataFrame) -> pd.DataFrame:
    if bets_6a.empty:
        return bets_6a
    b = bets_6a[bets_6a["hour"].isin(B_HOURS) & (bets_6a["cost"] >= B_COST[0] - 1e-9) & (bets_6a["cost"] <= B_COST[1] + 1e-9)].copy()
    b["rule"] = "6b"
    return b


def verdict(rule: str, b: pd.DataFrame) -> dict:
    s2.BARS[rule] = BARS[rule]          # Study 2's verdict code, with this study's bar
    return s2.verdict(rule, b)


# ---------------------------------------------------------------- reported alongside
def band(x: float, edges, labels):
    for lo, hi, lab in zip(edges[:-1], edges[1:], labels):
        if lo - 1e-9 <= x < hi - 1e-9:
            return lab
    return labels[-1]


COST_EDGES, COST_LABELS = (0, 0.2, 0.35, 0.5 + 1e-6, 0.65, 0.8, 1.01), ("0-20c", "20-35c", "35-50c", "50-65c", "65-80c", "80-100c")
EDGE_EDGES, EDGE_LABELS = (0.05, 0.10, 0.20, 9.0), ("5-10c", "10-20c", "20c+")


def breakdown(b: pd.DataFrame, col: str) -> dict:
    out = {}
    for k, g in b.groupby(col):
        out[str(k)] = {"bets": int(len(g)), "mean_per_contract": float(g["pnl"].mean()),
                       "win_rate": float((g["pnl"] > 0).mean()), "total": float(g["pnl"].sum())}
    return out


def accuracy(inp: pd.DataFrame, models: pd.DataFrame) -> dict:
    d = inp.merge(models[models["mu"].notna()][["station", "date", "hour", "mu"]], on=["station", "date", "hour"])
    d = d[d["H"].notna()]
    res = {}
    for hour, g in d.groupby("hour"):
        res[int(hour)] = {"station_days": int(len(g)),
                          "hrrr_alone": float((np.maximum(g["M"], g["Xh"]) - g["H"]).abs().mean()),
                          "nbm_alone": float((np.maximum(g["M"], g["Xn"]) - g["H"]).abs().mean()),
                          "blend": float((g["mu"] - g["H"]).abs().mean())}
    return res


# ---------------------------------------------------------------- main
def main():
    os.makedirs(OUT, exist_ok=True)
    markets = pd.read_csv(os.path.join(DATA, "markets.csv"))
    markets["event_date"] = pd.to_datetime(markets["event_date"]).dt.date
    markets, n_filled = s2.fill_missing_strikes(markets)
    c0912 = pd.read_csv(os.path.join(DATA, "candles0912.csv.gz"))
    c15 = pd.read_csv(os.path.join(DATA, "candles15.csv.gz"))
    candles = pd.concat([c0912, c15], ignore_index=True)
    cli = s2.cli_frame(pd.read_csv(os.path.join(DATA, "cli_high.csv.gz")))
    rd = s3.load_readings(os.path.join(DATA, "asos_temps.csv.gz"))
    hv = load_hrrr(os.path.join(DATA, "hrrr_t2m.csv.gz"))
    nb = load_nbm6(os.path.join(DATA, "nbm_tmp.csv.gz"))

    stations = dict(markets.groupby("station")["tz"].first())
    last = max(markets["event_date"])
    inp = build_inputs(rd, hv, nb, cli, stations, FIRST_DAY, last)

    # one row per market and snapshot
    m = pd.concat([markets.assign(hour=h) for h in SNAP_HOURS], ignore_index=True)
    m["snap"] = [snap_ts(d, tz, h) for d, tz, h in zip(m["event_date"], m["tz"], m["hour"])]
    c = candles.merge(m[["ticker", "hour", "snap"]], on="ticker")
    c = c[c["end_ts"] == c["snap"]].drop_duplicates(["ticker", "hour"])
    m = m.merge(c[["ticker", "hour", "yes_bid", "yes_ask"]], on=["ticker", "hour"], how="left")
    m["yes_won"] = (m["result"] == "yes").astype(int)
    m["city"] = m["station"]

    funnel = {"markets": int(len(markets)), "strikes_read_from_ticker": n_filled, "market_snapshots": int(len(m))}
    m = m[m["yes_bid"].notna() & m["yes_ask"].notna()]
    funnel["with_candle"] = int(len(m))
    m = m[(m["yes_bid"] > 0) & (m["yes_ask"] < 1) & (m["yes_ask"] > m["yes_bid"]) & (m["yes_ask"] - m["yes_bid"] <= MAX_SPREAD + 1e-9)].copy()
    funnel["quote_ok"] = int(len(m))
    m = m.merge(inp[["station", "date", "hour", "M", "C", "fresh", "Xh", "Eh", "hrrr_init", "hrrr_back", "Xn", "En",
                     "nbm_run", "pred_ok"]].rename(columns={"date": "event_date"}), on=["station", "event_date", "hour"], how="left")
    m = m[m["M"].notna() & (m["fresh"] == True)]  # noqa: E712
    funnel["fresh_readings"] = int(len(m))
    m = m[m["pred_ok"] == True]  # noqa: E712
    funnel["both_forecasts"] = int(len(m))

    want = set(zip(m["station"], m["event_date"], m["hour"]))
    models = fit_models(inp, want)
    m = m.merge(models.rename(columns={"date": "event_date"}), on=["station", "event_date", "hour"], how="left")
    m = m[m["mu"].notna()].copy()
    funnel["window_60_days"] = int(len(m))
    m["M"] = m["M"].astype(int)

    dists = {}
    qs = []
    for r in m.itertuples(index=False):
        key = (r.station, r.event_date, r.hour)
        if key not in dists:
            dists[key] = high_dist(r.mu, r.sigma, int(r.M))
        hs, p = dists[key]
        qs.append(chance(r.strike_type, r.floor_strike, r.cap_strike, hs, p))
    m["q"] = qs
    m["mid"] = (m["yes_bid"] + m["yes_ask"]) / 2

    a = pd.DataFrame(rule_6a(m))
    b = rule_6b(a)
    bets = pd.concat([a, b], ignore_index=True)
    bets.to_csv(os.path.join(OUT, "study6_bets.csv"), index=False)
    inp.to_csv(os.path.join(OUT, "study6_inputs.csv"), index=False)
    cols = ["ticker", "city", "event_date", "hour", "strike_type", "floor_strike", "cap_strike", "M", "C", "Xh", "Eh",
            "hrrr_init", "hrrr_back", "Xn", "En", "nbm_run", "n_window", "k_h", "b_h", "e_h", "k_n", "b_n", "e_n", "w_h",
            "mu", "sigma", "q", "yes_bid", "yes_ask", "mid", "yes_won", "settle_source"]
    m[cols].to_csv(os.path.join(OUT, "study6_markets.csv"), index=False)

    result = {"funnel": funnel, "rules": {},
              "funnel_by_hour": {int(h): int(n) for h, n in m.groupby("hour").size().items()},
              "calibration_by_hour": {int(h): s2.calibration(g) for h, g in m.groupby("hour")},
              "forecast_miss_F": accuracy(inp, models),
              "fitted": {"k_h": m.drop_duplicates(["city", "event_date", "hour"])["k_h"].value_counts().sort_index().to_dict(),
                         "k_n": m.drop_duplicates(["city", "event_date", "hour"])["k_n"].value_counts().sort_index().to_dict(),
                         "w_h_mean": float(m.drop_duplicates(["city", "event_date", "hour"])["w_h"].mean()),
                         "sigma_mean": float(m.drop_duplicates(["city", "event_date", "hour"])["sigma"].mean())},
              "first_event": str(min(m["event_date"])) if len(m) else None,
              "last_event": str(max(m["event_date"])) if len(m) else None}
    for cal in result["calibration_by_hour"].values():
        cal["model_q"] = cal.pop("forecast_q")
    for rule in ("6a", "6b"):
        rb = bets[bets["rule"] == rule] if len(bets) else pd.DataFrame()
        result["rules"][rule] = verdict(rule, rb)
        if len(rb):
            rb = rb.assign(cost_band=[band(x, COST_EDGES, COST_LABELS) for x in rb["cost"]],
                           edge_band=[band(x, EDGE_EDGES, EDGE_LABELS) for x in rb["edge"]])
            result["rules"][rule]["by"] = {col: breakdown(rb, col) for col in ("hour", "side", "cost_band", "edge_band")}
    with open(os.path.join(OUT, "study6_result.json"), "w") as f:
        json.dump(result, f, indent=2, default=str)
    print(json.dumps({"funnel": funnel, **{k: {kk: v.get(kk) for kk in ("bets", "days", "mean_per_contract", "t_daily", "bar", "verdict")}
                                           for k, v in result["rules"].items()}}, indent=1, default=str))


if __name__ == "__main__":
    sys.exit(main())
