"""Study 6 data checks, run before the one run of study6.py. Uses no price together with any outcome.

  python predict/weather/study6_datacheck.py     # writes predict/weather/out/study6_datacheck.json
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study2 as s2  # noqa: E402
import study3 as s3  # noqa: E402
import study6 as s6  # noqa: E402

DATA, OUT = s6.DATA, s6.OUT


def main():
    os.makedirs(OUT, exist_ok=True)
    res = {}
    markets = pd.read_csv(os.path.join(DATA, "markets.csv"))
    markets["event_date"] = pd.to_datetime(markets["event_date"]).dt.date
    stations = dict(markets.groupby("station")["tz"].first())

    # ---------------- downloads
    coords = pd.read_csv(os.path.join(DATA, "station_coords.csv"))
    res["coords"] = coords.to_dict("records")
    h = pd.read_csv(os.path.join(DATA, "hrrr_t2m.csv.gz"), dtype={"station": str})
    with open(os.path.join(DATA, "hrrr_missing.json")) as f:
        miss = json.load(f)
    inits = pd.to_datetime(h["init"], unit="s", utc=True)
    res["hrrr"] = {"values": int(len(h)), "runs": int(h["init"].nunique()), "stations": int(h["station"].nunique()),
                   "first_run": str(inits.min()), "last_run": str(inits.max()), "missing_fields": len(miss),
                   "f_range": [int(h["f"].min()), int(h["f"].max())],
                   "t2m_f_range": [float(h["t2m_f"].min()), float(h["t2m_f"].max())]}
    n = pd.read_csv(os.path.join(DATA, "nbm_tmp.csv.gz"), dtype={"station": str})
    rt = pd.to_datetime(n["runtime"])
    res["nbm"] = {"rows": int(len(n)), "stations": int(n["station"].nunique()), "runs": int(n.groupby("station")["runtime"].nunique().sum()),
                  "run_hours": rt.dt.hour.value_counts().sort_index().to_dict(), "first_run": str(rt.min()), "last_run": str(rt.max())}
    with open(os.path.join(DATA, "fetch_errors_6.json")) as f:
        errs = json.load(f)
    c0912 = pd.read_csv(os.path.join(DATA, "candles0912.csv.gz"))
    res["candles0912"] = {"candles": int(len(c0912)), "markets": int(c0912["ticker"].nunique()), "fetch_errors": len(errs)}

    # every 09:00/12:00 candle ends at one of its market's snapshots
    mk = markets.set_index("ticker")
    cc = c0912.join(mk[["event_date", "tz"]], on="ticker")
    s9 = [s6.snap_ts(d, tz, 9) for d, tz in zip(cc["event_date"], cc["tz"])]
    s12 = [s6.snap_ts(d, tz, 12) for d, tz in zip(cc["event_date"], cc["tz"])]
    at = (cc["end_ts"].to_numpy() == np.array(s9)) | (cc["end_ts"].to_numpy() == np.array(s12))
    res["candles0912"]["not_at_a_snapshot"] = int((~at).sum())
    res["candles0912"]["markets_with_9"] = int(cc.loc[cc["end_ts"].to_numpy() == np.array(s9), "ticker"].nunique())
    res["candles0912"]["markets_with_12"] = int(cc.loc[cc["end_ts"].to_numpy() == np.array(s12), "ticker"].nunique())

    # ---------------- inputs
    cli = s2.cli_frame(pd.read_csv(os.path.join(DATA, "cli_high.csv.gz")))
    rd = s3.load_readings(os.path.join(DATA, "asos_temps.csv.gz"))
    hv = s6.load_hrrr(os.path.join(DATA, "hrrr_t2m.csv.gz"))
    nb = s6.load_nbm6(os.path.join(DATA, "nbm_tmp.csv.gz"))
    inp = s6.build_inputs(rd, hv, nb, cli, stations, s6.FIRST_DAY, max(markets["event_date"]))
    cov = {}
    for hour, g in inp.groupby("hour"):
        cov[int(hour)] = {"station_days": int(len(g)), "fresh_readings": int((g["M"].notna() & g["fresh"]).sum()),
                          "hrrr": int(g["Xh"].notna().sum()), "nbm": int(g["Xn"].notna().sum()),
                          "all_inputs": int(g["pred_ok"].sum()), "with_official_high": int(g["train_ok"].sum()),
                          "hrrr_run_hours_back": g["hrrr_back"].value_counts().sort_index().to_dict(),
                          "nbm_run_age_hours": ((g["snap"] - g["nbm_run"]) / 3600).value_counts().sort_index().to_dict()}
    res["coverage_by_hour"] = cov

    # ---------------- look-ahead
    la = {}
    hh = inp[inp["hrrr_init"].notna()]
    la["hrrr_run_2h_before"] = bool((hh["hrrr_init"] <= hh["snap"] - 7200).all())
    nn = inp[inp["nbm_run"].notna()]
    la["nbm_run_2h_before"] = bool((nn["nbm_run"] <= nn["snap"] - 7200).all())
    # readings rebuilt from scratch for 300 random station-day-snapshots
    rng = np.random.default_rng(6)
    a = pd.read_csv(os.path.join(DATA, "asos_temps.csv.gz"), dtype={"station": str})
    a = a[pd.to_numeric(a["tc10"], errors="coerce").notna()].copy()
    a["tf"] = [s3.c10_to_f(v) for v in a["tc10"].astype(float).astype(int)]
    a["ts"] = s2.to_epoch(pd.to_datetime(a["valid"], utc=True))
    samp = inp.iloc[rng.choice(len(inp), 300, replace=False)]
    bad = 0
    for r in samp.itertuples(index=False):
        tz = stations[r.station]
        start, cut = s3.climate_day_start(r.date, tz), r.snap - 300
        w = a[(a["station"] == r.station) & (a["ts"] >= start) & (a["ts"] <= cut)]
        M = float(w["tf"].max()) if len(w) else np.nan
        if not ((np.isnan(M) and pd.isna(r.M)) or M == r.M):
            bad += 1
        if len(w) and w["ts"].max() > cut:
            bad += 1
    la["readings_rebuilt_300_mismatches"] = bad
    # the 90-day windows end the day before, on 40 random event days with every input
    ev = inp[inp["pred_ok"] & inp["date"].isin(set(markets["event_date"]))]
    pick = ev.iloc[rng.choice(len(ev), 40, replace=False)]
    models = s6.fit_models(inp, set(zip(pick["station"], pick["date"], pick["hour"])))
    fitted = models[models["mu"].notna()]
    la["windows_checked"] = int(len(fitted))
    la["window_ends_before_event_day"] = bool((fitted["win_last"] < [d.toordinal() for d in fitted["date"]]).all())
    la["window_starts_within_90_days"] = bool((fitted["win_first"] >= [d.toordinal() - 90 for d in fitted["date"]]).all())
    res["look_ahead"] = la

    # ---------------- sanity: forecast at the snapshot vs the reading at the snapshot (inputs only)
    ok = inp[inp["pred_ok"]]
    sanity = {}
    for (hour), g in ok.groupby("hour"):
        sanity[int(hour)] = {"hrrr_minus_reading_mean": float((g["Eh"] - g["C"]).mean()),
                             "hrrr_minus_reading_abs": float((g["Eh"] - g["C"]).abs().mean()),
                             "nbm_minus_reading_mean": float((g["En"] - g["C"]).mean()),
                             "nbm_minus_reading_abs": float((g["En"] - g["C"]).abs().mean())}
    res["forecast_vs_reading_at_snapshot"] = sanity
    by_st = ok[ok["hour"] == 12].groupby("station").apply(lambda g: round(float((g["Eh"] - g["C"]).mean()), 2), include_groups=False)
    res["hrrr_minus_reading_noon_by_station"] = by_st.to_dict()

    with open(os.path.join(OUT, "study6_datacheck.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    print(json.dumps({k: v for k, v in res.items() if k != "coords"}, indent=1, default=str))


if __name__ == "__main__":
    sys.exit(main())
