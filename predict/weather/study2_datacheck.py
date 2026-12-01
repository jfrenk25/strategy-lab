"""Study 2 checks on the real data, run before the one test run.

Looks at coverage, the station mapping and the look-ahead rules. It never puts a price
next to an outcome. One check does use outcomes (no prices): whether each market's Kalshi
result agrees with the bracket that the station's official high falls in. That tests the
station mapping and the strike reading together.

  python predict/weather/study2_datacheck.py     # writes predict/weather/out/study2_datacheck.json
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

DATA, OUT = s2.DATA, s2.OUT


def main():
    os.makedirs(OUT, exist_ok=True)
    rep = {}
    mk = pd.read_csv(os.path.join(DATA, "markets.csv"))
    mk["event_date"] = pd.to_datetime(mk["event_date"]).dt.date
    cli = s2.cli_frame(pd.read_csv(os.path.join(DATA, "cli_high.csv.gz")))
    nbm = s2.load_nbm()

    # ---- what was downloaded
    rep["markets"] = {"rows": int(len(mk)), "series": int(mk["series"].nunique()), "stations": int(mk["station"].nunique()),
                      "first_event": str(mk["event_date"].min()), "last_event": str(mk["event_date"].max()),
                      "market_type": mk["market_type"].value_counts().to_dict(),
                      "strike_type": mk["strike_type"].value_counts().to_dict(),
                      "settle_source": mk["settle_source"].value_counts().to_dict(),
                      "result": {k: int(v) for k, v in mk["result"].value_counts().items()}}

    # ---- strikes: where both exist, the ticker states the same strike as the fields
    known = mk["strike_type"].notna() & ~(mk["floor_strike"].isna() & mk["cap_strike"].isna())
    der = s2.strike_from_ticker(mk)

    def same(a, b):
        return (a == b) | (a.isna() & b.isna())

    match = same(der["strike_type"], mk["strike_type"]) & same(der["floor_strike"], mk["floor_strike"]) & same(der["cap_strike"], mk["cap_strike"])
    rep["strikes"] = {"blank_in_archive": int((~known).sum()),
                      "blank_results": {k: int(v) for k, v in mk.loc[~known, "result"].value_counts().items()},
                      "blank_event_dates": [str(mk.loc[~known, "event_date"].min()), str(mk.loc[~known, "event_date"].max())],
                      "with_fields": int(known.sum()), "ticker_matches_fields": int((match & known).sum())}
    mk, _ = s2.fill_missing_strikes(mk)

    # ---- forecast runs: schedule before and after May 5, 2026
    hrs = nbm.assign(period=np.where(nbm["runtime"] < pd.Timestamp("2026-05-05", tz="UTC"), "before_2026-05-05", "after"))
    rep["nbm_run_hours"] = {p: g["runtime"].dt.hour.value_counts().sort_index().to_dict() for p, g in hrs.groupby("period")}
    rep["nbm_range"] = {st: [str(g["runtime"].min()), str(g["runtime"].max()), int(len(g))] for st, g in nbm.groupby("station")}

    # ---- daily forecasts and error window, built with the study's own code
    stations = dict(mk.groupby("station")["tz"].first())
    first = mk["event_date"].min() - dt.timedelta(days=s2.WINDOW_DAYS + 1)
    last = mk["event_date"].max()
    daily = s2.build_daily_forecasts(nbm, stations, first, last)
    stats = s2.error_stats(daily, cli)

    # look-ahead 1: run issued at or before 10:00 local minus 2 h
    d = daily.dropna(subset=["run"]).copy()
    d["cutoff"] = [s2.local_ts(x, s2.SNAP_HOUR, stations[st]) - s2.RUN_LAG_S for x, st in zip(d["date"], d["station"])]
    late = int((d["run"] > d["cutoff"]).sum())
    lag_h = (d["cutoff"] + s2.RUN_LAG_S - d["run"]) / 3600
    rep["lookahead_run"] = {"station_days_with_forecast": int(len(d)), "runs_after_cutoff": late,
                            "hours_before_snapshot": {"min": float(lag_h.min()), "median": float(lag_h.median()), "max": float(lag_h.max())}}

    # runs before the cutoff that give no max for the event day (so an earlier run is used)
    runs_all = {st: np.sort(s2.to_epoch(g["runtime"]).unique()) for st, g in nbm.groupby("station")}
    latest = [runs_all[st][np.searchsorted(runs_all[st], c, side="right") - 1] for st, c in zip(d["station"], d["cutoff"])]
    d["latest_any"] = latest
    skipped = d[d["latest_any"] != d["run"]]
    hour = lambda s: pd.to_datetime(s, unit="s", utc=True).dt.hour  # noqa: E731
    rep["run_choice"] = {"chosen_run_hour": {int(k): int(v) for k, v in hour(d["run"]).value_counts().sort_index().items()},
                         "station_days_where_latest_run_had_no_same_day_max": int(len(skipped)),
                         "that_latest_run_hour": {int(k): int(v) for k, v in hour(skipped["latest_any"]).value_counts().sort_index().items()}}

    # look-ahead 2: error window D-365..D-1, recomputed from scratch for a random sample
    random.seed(7)
    m = daily.merge(cli, on=["station", "date"], how="left")
    m["err"] = m["high"] - m["f"]
    st_ok = stats.dropna(subset=["bias"])
    sample = st_ok.sample(min(300, len(st_ok)), random_state=7)
    worst = 0.0
    for r in sample.itertuples(index=False):
        w = m[(m["station"] == r.station) & (m["date"] < r.date) & (m["date"] >= r.date - dt.timedelta(days=s2.WINDOW_DAYS))]["err"].dropna()
        worst = max(worst, abs(w.mean() - r.bias), abs(w.std(ddof=1) - r.spread), abs(len(w) - r.pairs))
    rep["lookahead_error_window"] = {"sampled": int(len(sample)), "largest_difference": float(worst)}

    # coverage of the forecast inputs on event days
    ev = mk[["station", "event_date"]].drop_duplicates().rename(columns={"event_date": "date"})
    ev = ev.merge(daily, on=["station", "date"], how="left").merge(stats, on=["station", "date"], how="left")
    rep["event_days"] = {"station_days": int(len(ev)), "with_forecast": int(ev["f"].notna().sum()),
                         "with_120_error_days": int(ev["bias"].notna().sum())}
    rep["event_days_by_station"] = {st: {"days": int(len(g)), "forecast": int(g["f"].notna().sum()),
                                         "error_window_ok": int(g["bias"].notna().sum()),
                                         "median_spread": float(g["spread"].median()) if g["spread"].notna().any() else None,
                                         "median_bias": float(g["bias"].median()) if g["bias"].notna().any() else None}
                                    for st, g in ev.groupby("station")}

    # ---- candles: only times, never prices
    c = pd.read_csv(os.path.join(DATA, "candles.csv.gz"), usecols=["ticker", "end_ts"])
    mk["snap"] = [s2.local_ts(x, s2.SNAP_HOUR, tz) for x, tz in zip(mk["event_date"], mk["tz"])]
    mk["noon"] = [s2.local_ts(x, s2.CANCEL_HOUR, tz) for x, tz in zip(mk["event_date"], mk["tz"])]
    cc = c.merge(mk[["ticker", "snap"]], on="ticker", how="left")
    rep["candles"] = {"rows": int(len(c)), "markets_with_any": int(c["ticker"].nunique()),
                      "unknown_ticker": int(cc["snap"].isna().sum()),
                      "after_snapshot": int((cc["end_ts"] > cc["snap"]).sum()),
                      "markets_with_candle_at_snapshot": int(cc.loc[cc["end_ts"] == cc["snap"], "ticker"].nunique())}

    # ---- trades: times and sides only
    t = pd.read_csv(os.path.join(DATA, "trades.csv.gz"), usecols=["ticker", "created_time", "taker_outcome_side", "taker_side"])
    t["ts"] = s2.to_epoch(pd.to_datetime(t["created_time"], utc=True, format="ISO8601"))
    tt = t.merge(mk[["ticker", "snap", "noon"]], on="ticker", how="left")
    rep["trades"] = {"rows": int(len(t)), "markets_with_any": int(t["ticker"].nunique()),
                     "before_snapshot": int((tt["ts"] < tt["snap"]).sum()), "after_noon": int((tt["ts"] > tt["noon"]).sum()),
                     "missing_outcome_side": int(t["taker_outcome_side"].isna().sum()),
                     "missing_both_sides": int((t["taker_outcome_side"].isna() & t["taker_side"].isna()).sum()),
                     "outcome_side_vs_taker_side_disagree": int(((t["taker_outcome_side"].notna()) & (t["taker_side"].notna()) & (t["taker_outcome_side"] != t["taker_side"])).sum())}

    # ---- settlement agreement: Kalshi result vs the bracket the official high falls in (no prices)
    a = mk.merge(cli.rename(columns={"date": "event_date"}), on=["station", "event_date"], how="left")
    a = a[a["high"].notna() & a["result"].isin(["yes", "no"])].copy()
    a["cli_says_yes"] = [s2.yes_wins_from_high(st, fl, cp, int(round(h))) for st, fl, cp, h in zip(a["strike_type"], a["floor_strike"], a["cap_strike"], a["high"])]
    a["agree"] = a["cli_says_yes"] == (a["result"] == "yes")
    # an event agrees when every one of its markets agrees
    ev_agree = a.groupby(["series", "place", "event_ticker"])["agree"].all().reset_index()
    rep["settlement_agreement_by_series_place"] = {
        f"{s} | {p}": {"events": int(len(g)), "events_agree": float(g["agree"].mean())}
        for (s, p), g in ev_agree.groupby(["series", "place"])}
    ev_src = a.groupby(["settle_source", "event_ticker"])["agree"].all().reset_index()
    rep["settlement_agreement_by_source"] = {k: {"events": int(len(g)), "events_agree": float(g["agree"].mean())} for k, g in ev_src.groupby("settle_source")}
    rep["markets_without_cli_high"] = int(len(mk) - len(a))

    with open(os.path.join(OUT, "study2_datacheck.json"), "w") as f:
        json.dump(rep, f, indent=1, default=str)
    print(json.dumps(rep, indent=1, default=str))


if __name__ == "__main__":
    sys.exit(main())
