"""Study 3 checks on the real data, run before the one test run.

Coverage, the T-group reading, the look-ahead rules and the climate-day boundary. It never puts
a price next to an outcome. Two checks use outcomes without prices: how often the official high
is below the high so far (it should almost never be), and how often Kalshi settled a bracket
against what the readings had already decided.

  python predict/weather/study3_datacheck.py     # writes predict/weather/out/study3_datacheck.json
"""
from __future__ import annotations

import datetime as dt
import json
import os
import random
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study2 as s2  # noqa: E402
import study3 as s3  # noqa: E402

DATA, OUT = s3.DATA, s3.OUT


def main():
    os.makedirs(OUT, exist_ok=True)
    rep = {}
    mk = pd.read_csv(os.path.join(DATA, "markets.csv"))
    mk["event_date"] = pd.to_datetime(mk["event_date"]).dt.date
    mk, _ = s2.fill_missing_strikes(mk)
    stations = dict(mk.groupby("station")["tz"].first())

    # ---- the readings file
    a = pd.read_csv(os.path.join(DATA, "asos_temps.csv.gz"), dtype={"station": str})
    a["has_t"] = pd.to_numeric(a["tc10"], errors="coerce").notna()
    a["tmpf_n"] = pd.to_numeric(a["tmpf"], errors="coerce")
    a["valid_ts"] = pd.to_datetime(a["valid"], utc=True)
    rep["reports"] = {"rows": int(len(a)), "with_t_group": int(a["has_t"].sum()), "stations": int(a["station"].nunique()),
                      "first": str(a["valid_ts"].min()), "last": str(a["valid_ts"].max()),
                      "specials": int(pd.to_numeric(a["speci"], errors="coerce").fillna(0).sum())}
    rep["reports_by_station"] = {st: {"rows": int(len(g)), "t_group_share": float(g["has_t"].mean()),
                                      "first": str(g["valid_ts"].min())[:16], "last": str(g["valid_ts"].max())[:16]}
                                 for st, g in a.groupby("station")}
    tt = a[a["has_t"]].copy()
    tt["tf"] = [s3.c10_to_f(v) for v in tt["tc10"].astype(float).astype(int)]
    dup = tt.groupby(["station", "valid"])["tf"].agg(["size", "nunique"])
    rep["same_time_reports"] = {"times_with_2plus": int((dup["size"] > 1).sum()), "with_different_temps": int((dup["nunique"] > 1).sum())}
    t = a[a["has_t"] & a["tmpf_n"].notna()].copy()
    t["tf"] = [s3.c10_to_f(v) for v in t["tc10"].astype(float).astype(int)]
    diff = (t["tf"] - t["tmpf_n"]).abs()
    rep["t_group_vs_iem_tmpf"] = {"compared": int(len(t)), "within_half_degree": float((diff <= 0.5 + 1e-9).mean()),
                                  "largest_gap": float(diff.max()) if len(diff) else None}

    # ---- station-days, built with the study's own code
    cli = s2.cli_frame(pd.read_csv(os.path.join(DATA, "cli_high.csv.gz")))
    rd = s3.load_readings(os.path.join(DATA, "asos_temps.csv.gz"))
    index = s2.nbm_index(s2.load_nbm())
    first = max(s3.ASOS_FIRST, min(mk["event_date"]) - dt.timedelta(days=s3.WINDOW_DAYS))
    last = max(mk["event_date"])
    sd = s3.station_days(rd, index, stations, cli, first, last)

    # look-ahead: no reading after 14:55 local, none before the climate day; forecast run by 13:00 local
    worst_after, worst_before, n = 0, 0, 0
    for r in sd[sd["M"].notna()].itertuples(index=False):
        ts, tf = rd[r.station]
        tz = stations[r.station]
        start, cutoff = s3.climate_day_start(r.date, tz), s3.snap_ts(r.date, tz) - s3.CUTOFF_S
        used = ts[(ts >= start) & (ts <= cutoff)]
        worst_after = max(worst_after, int(used.max()) - cutoff)
        worst_before = max(worst_before, start - int(used.min()))
        if int(tf[(ts >= start) & (ts <= cutoff)].max()) != int(r.M):
            n += 1
    lag = []
    for r in sd[sd["run"].notna()].itertuples(index=False):
        lag.append(s3.snap_ts(r.date, stations[r.station]) - int(r.run))
    rep["lookahead_readings"] = {"station_days_with_M": int(sd["M"].notna().sum()),
                                 "latest_reading_minus_cutoff_s": worst_after, "climate_start_minus_earliest_reading_s": worst_before,
                                 "M_recomputed_differs": n}
    rep["lookahead_forecast"] = {"station_days_with_F": int(sd["F"].notna().sum()),
                                 "min_hours_before_snapshot": float(min(lag)) / 3600 if lag else None}
    sdx = sd[sd["M"].notna()]
    rep["freshness"] = {"station_days_with_M": int(len(sdx)), "fresh": int(sdx["fresh"].sum())}

    # look-ahead: the 365-day window, recomputed from scratch for random event days
    ev_days = sorted(set(mk["event_date"]))
    tables = s3.rise_tables(sd, ev_days)
    tr = sd[sd["cell"].notna() & sd["R"].notna()]
    random.seed(7)
    bad = 0
    for d in random.sample(ev_days, min(40, len(ev_days))):
        w = tr[(tr["date"] < d) & (tr["date"] >= d - dt.timedelta(days=s3.WINDOW_DAYS))]
        for cell, g in w.groupby("cell"):
            n_c, dist = tables[d][int(cell)]
            want = (g["R"].astype(int).value_counts() / len(g)).to_dict()
            if n_c != len(g) or any(abs(dist.get(int(k), 0) - v) > 1e-12 for k, v in want.items()):
                bad += 1
    rep["lookahead_window"] = {"event_days_sampled": min(40, len(ev_days)), "tables_that_differ": bad}
    cells = tr.groupby("cell").size()
    rep["training_days_by_group"] = {int(k): int(v) for k, v in cells.items()}

    # outcomes without prices: the official high should not be below the high so far
    o = sd[sd["M"].notna() & sd["H"].notna()]
    rep["official_high_vs_high_so_far"] = {"station_days": int(len(o)), "high_below_M": int((o["H"] < o["M"]).sum()),
                                           "by_station_high_below_M": {k: int(v) for k, v in (o[o["H"] < o["M"]].groupby("station").size()).items()},
                                           "R_distribution": {int(k): int(v) for k, v in o["R"].astype(int).value_counts().sort_index().items()}}

    # candles: only times
    c = pd.read_csv(os.path.join(DATA, "candles15.csv.gz"), usecols=["ticker", "end_ts"])
    mk["snap"] = [s3.snap_ts(d, tz) for d, tz in zip(mk["event_date"], mk["tz"])]
    cc = c.merge(mk[["ticker", "snap"]], on="ticker", how="left")
    rep["candles"] = {"rows": int(len(c)), "markets_with_any": int(c["ticker"].nunique()), "unknown_ticker": int(cc["snap"].isna().sum()),
                      "after_snapshot": int((cc["end_ts"] > cc["snap"]).sum()),
                      "markets_with_candle_at_15h": int(cc.loc[cc["end_ts"] == cc["snap"], "ticker"].nunique())}
    errs = json.load(open(os.path.join(DATA, "fetch_errors_15.json")))
    rep["candle_fetch_errors"] = len(errs)

    # outcomes without prices: did Kalshi ever settle against a bracket the readings had decided?
    m = mk.merge(sd[["station", "date", "M", "fresh"]].rename(columns={"date": "event_date"}), on=["station", "event_date"], how="left")
    m = m[m["M"].notna() & (m["fresh"] == True)].copy()  # noqa: E712
    m["decided"] = [s3.decided(s, fl, cp, int(M)) for s, fl, cp, M in zip(m["strike_type"], m["floor_strike"], m["cap_strike"], m["M"])]
    dd = m[m["decided"].notna()]
    against = dd[((dd["decided"] == "no") & (dd["result"] == "yes")) | ((dd["decided"] == "yes") & (dd["result"] == "no"))]
    rep["decided_vs_settlement"] = {"decided_markets": int(len(dd)), "settled_against_readings": int(len(against)),
                                    "examples": against[["ticker", "M", "settle_source"]].head(10).to_dict("records")}

    with open(os.path.join(OUT, "study3_datacheck.json"), "w") as f:
        json.dump(rep, f, indent=1, default=str)
    print(json.dumps(rep, indent=1, default=str))


if __name__ == "__main__":
    sys.exit(main())
