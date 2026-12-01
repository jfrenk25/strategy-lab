"""Prediction-lab Study 3: afternoon airport readings vs price.

The rules are in predict/RULES.md (Study 3), written before the data was downloaded.
One run:  python predict/weather/study3.py
Writes predict/weather/out/study3_bets.csv, study3_markets.csv and study3_result.json.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import study2 as s2  # noqa: E402  (shared, tested pieces: strikes, fees, forecast index, verdict)

DATA, OUT = s2.DATA, s2.OUT
SNAP_HOUR = 15
CUTOFF_S = 5 * 60            # readings valid at or before 14:55 local
FRESH_S = 90 * 60            # the latest reading must be within 90 minutes of the cutoff
RUN_LAG_S = 2 * 3600         # forecast run issued by 13:00 local
WINDOW_DAYS = 365
MIN_DAYS = 50
EDGE = 0.05
MAX_SPREAD = 0.10
DECIDED_MAX_COST = 0.97
BARS = {"3a": 2.878161739095483, "3b": 2.935199468866699}
ASOS_FIRST = dt.date(2024, 1, 1)


# ---------------------------------------------------------------- readings
def c10_to_f(c10: int) -> int:
    """Tenths of a degree C to whole degrees F, ties rounded up (exact integer arithmetic)."""
    return (int(c10) * 18 + 3200 + 50) // 100


def climate_day_start(day: dt.date, tz: str) -> int:
    """Midnight local standard time on `day`, as a UTC epoch (1:00 a.m. on the clock during DST)."""
    noon = dt.datetime(day.year, day.month, day.day, 12, tzinfo=ZoneInfo(tz))
    std = noon.utcoffset() - (noon.dst() or dt.timedelta(0))
    return int((dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc) - std).timestamp())


def snap_ts(day: dt.date, tz: str) -> int:
    return s2.local_ts(day, SNAP_HOUR, tz)


def load_readings(path: str) -> dict:
    """station -> (sorted epochs, whole-degree F). One reading per time: the highest if a time repeats."""
    a = pd.read_csv(path, dtype={"station": str})
    a = a[pd.to_numeric(a["tc10"], errors="coerce").notna()].copy()
    a["tf"] = [c10_to_f(v) for v in a["tc10"].astype(float).astype(int)]
    a["ts"] = s2.to_epoch(pd.to_datetime(a["valid"], utc=True))
    a = a.groupby(["station", "ts"], as_index=False)["tf"].max().sort_values(["station", "ts"])
    return {st: (g["ts"].to_numpy(dtype=np.int64), g["tf"].to_numpy(dtype=np.int64)) for st, g in a.groupby("station")}


def readings_for(rd: dict, station: str, day: dt.date, tz: str):
    """High so far M, latest C, and whether C is fresh, from the climate-day start to 14:55 local."""
    if station not in rd:
        return None, None, False
    ts, tf = rd[station]
    start = climate_day_start(day, tz)
    cutoff = snap_ts(day, tz) - CUTOFF_S
    lo = int(np.searchsorted(ts, start, side="left"))
    hi = int(np.searchsorted(ts, cutoff, side="right"))
    if hi <= lo:
        return None, None, False
    return int(tf[lo:hi].max()), int(tf[hi - 1]), bool(ts[hi - 1] >= cutoff - FRESH_S)


def forecast_for(index: dict, station: str, day: dt.date, tz: str):
    """Latest NBM run issued by 13:00 local that gives a max for `day` (TXN valid 00 UTC on day+1)."""
    cutoff = snap_ts(day, tz) - RUN_LAG_S
    valid = int(dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc).timestamp()) + 86400
    entry = index.get((station, valid))
    if entry is None:
        return None, None
    runs, vals = entry
    k = int(np.searchsorted(runs, cutoff, side="right")) - 1
    if k < 0:
        return None, None
    return float(vals[k]), int(runs[k])


def g_group(g: int) -> int:
    return 0 if g <= 0 else (1 if g <= 2 else 2)


def u_group(u: float) -> int:
    return 0 if u <= 0 else (1 if u <= 2 else (2 if u <= 4 else 3))


def station_days(rd: dict, index: dict, stations: dict, cli: pd.DataFrame, first: dt.date, last: dt.date) -> pd.DataFrame:
    high = {(s, d): h for s, d, h in zip(cli["station"], cli["date"], cli["high"])}
    rows = []
    for st, tz in stations.items():
        day = first
        while day <= last:
            M, C, fresh = readings_for(rd, st, day, tz)
            F, run = forecast_for(index, st, day, tz)
            H = high.get((st, day))
            rows.append({"station": st, "date": day, "M": M, "C": C, "fresh": fresh, "F": F, "run": run, "H": H})
            day += dt.timedelta(days=1)
    sd = pd.DataFrame(rows)
    ok = sd["M"].notna() & sd["fresh"] & sd["F"].notna()
    sd["cell"] = np.nan
    sd.loc[ok, "cell"] = [g_group(m - c) * 4 + u_group(f - m) for m, c, f in zip(sd.loc[ok, "M"], sd.loc[ok, "C"], sd.loc[ok, "F"])]
    sd["R"] = sd["H"] - sd["M"]
    return sd


def rise_tables(sd: pd.DataFrame, event_days) -> dict:
    """event day -> {cell: (days, {r: share})}, from the 365 days before it at all stations."""
    tr = sd[sd["cell"].notna() & sd["R"].notna()].copy()
    tr["ord"] = [d.toordinal() for d in tr["date"]]
    tr = tr.sort_values("ord")
    ords = tr["ord"].to_numpy()
    cells = tr["cell"].to_numpy(dtype=int)
    rs = tr["R"].to_numpy(dtype=int)
    out = {}
    for d in sorted(set(event_days)):
        j0 = int(np.searchsorted(ords, d.toordinal() - WINDOW_DAYS, side="left"))
        j1 = int(np.searchsorted(ords, d.toordinal(), side="left"))       # strictly before the event day
        tab = {}
        c, r = cells[j0:j1], rs[j0:j1]
        for cell in np.unique(c):
            rr = r[c == cell]
            vals, counts = np.unique(rr, return_counts=True)
            tab[int(cell)] = (int(len(rr)), {int(v): float(k) / len(rr) for v, k in zip(vals, counts)})
        out[d] = tab
    return out


def chance(strike_type, floor, cap, M: int, dist: dict) -> float:
    return float(sum(p for r, p in dist.items() if s2.yes_wins_from_high(strike_type, floor, cap, M + r)))


def decided(strike_type, floor, cap, M: int):
    """'no' if YES can no longer win, 'yes' if YES has already won, else None."""
    if strike_type == "less":
        return "no" if M >= float(cap) else None
    if strike_type == "between":
        return "no" if M > float(cap) else None
    if strike_type == "greater":
        return "yes" if M > float(floor) else None
    raise ValueError(strike_type)


# ---------------------------------------------------------------- the rules
def taker_bet(base: dict, rule: str, side: str, cost: float, yes_won: bool) -> dict:
    fee = s2.taker_fee(cost)
    win = yes_won if side == "yes" else not yes_won
    worse = min(cost + 0.01, 0.99)
    return {**base, "rule": rule, "side": side, "cost": cost, "fee": fee,
            "pnl": (1.0 if win else 0.0) - cost - fee,
            "pnl_worse": (1.0 if win else 0.0) - (cost + 0.01) - s2.taker_fee(worse)}


def rule_3a(m: pd.DataFrame) -> list:
    bets = []
    for r in m.itertuples(index=False):
        base = {"ticker": r.ticker, "city": r.city, "event_date": r.event_date, "q": r.q, "bid": r.yes_bid, "ask": r.yes_ask, "M": r.M}
        no_cost = 1.0 - r.yes_bid
        if r.q - r.yes_ask - s2.taker_fee(r.yes_ask) >= EDGE:
            bets.append(taker_bet(base, "3a", "yes", r.yes_ask, bool(r.yes_won)))
        elif (1.0 - r.q) - no_cost - s2.taker_fee(no_cost) >= EDGE:
            bets.append(taker_bet(base, "3a", "no", no_cost, bool(r.yes_won)))
    return bets


def rule_3b(m: pd.DataFrame) -> list:
    bets = []
    for r in m.itertuples(index=False):
        if r.decided is None:
            continue
        base = {"ticker": r.ticker, "city": r.city, "event_date": r.event_date, "q": np.nan, "bid": r.yes_bid, "ask": r.yes_ask, "M": r.M}
        if r.decided == "no" and pd.notna(r.yes_bid) and r.yes_bid > 0 and 1.0 - r.yes_bid <= DECIDED_MAX_COST + 1e-9:
            bets.append(taker_bet(base, "3b", "no", 1.0 - r.yes_bid, bool(r.yes_won)))
        elif r.decided == "yes" and pd.notna(r.yes_ask) and r.yes_ask < 1 and r.yes_ask <= DECIDED_MAX_COST + 1e-9:
            bets.append(taker_bet(base, "3b", "yes", r.yes_ask, bool(r.yes_won)))
    return bets


def price_band(p: float) -> str:
    c = round(p * 100)
    for lo, hi in ((0, 0), (1, 1), (2, 2), (3, 5), (6, 10), (11, 25), (26, 100)):
        if lo <= c <= hi:
            return f"{lo}-{hi}c" if lo != hi else f"{lo}c"
    return "?"


def decided_report(m: pd.DataFrame) -> dict:
    d = m[m["decided"].notna()]
    out = {"decided_markets": int(len(d)), "yes_cannot_win": int((d["decided"] == "no").sum()),
           "yes_has_won": int((d["decided"] == "yes").sum())}
    no = d[(d["decided"] == "no") & d["yes_bid"].notna()]
    out["cannot_win_yes_bid"] = no["yes_bid"].map(price_band).value_counts().to_dict()
    yes = d[(d["decided"] == "yes") & d["yes_ask"].notna()]
    out["has_won_no_price"] = (1 - yes["yes_ask"]).map(price_band).value_counts().to_dict()
    out["settled_against_readings"] = int(((d["decided"] == "no") & (d["yes_won"] == 1)).sum() + ((d["decided"] == "yes") & (d["yes_won"] == 0)).sum())
    return out


def verdict(rule: str, b: pd.DataFrame) -> dict:
    s2.BARS[rule] = BARS[rule]          # Study 2's verdict code, with this study's bar
    return s2.verdict(rule, b)


def main():
    os.makedirs(OUT, exist_ok=True)
    markets = pd.read_csv(os.path.join(DATA, "markets.csv"))
    markets["event_date"] = pd.to_datetime(markets["event_date"]).dt.date
    markets, n_filled = s2.fill_missing_strikes(markets)
    candles = pd.read_csv(os.path.join(DATA, "candles15.csv.gz"))
    cli = s2.cli_frame(pd.read_csv(os.path.join(DATA, "cli_high.csv.gz")))
    rd = load_readings(os.path.join(DATA, "asos_temps.csv.gz"))
    index = s2.nbm_index(s2.load_nbm())

    stations = dict(markets.groupby("station")["tz"].first())
    first = max(ASOS_FIRST, min(markets["event_date"]) - dt.timedelta(days=WINDOW_DAYS))
    last = max(markets["event_date"])
    sd = station_days(rd, index, stations, cli, first, last)
    tables = rise_tables(sd, markets["event_date"].unique())

    m = markets.merge(sd[["station", "date", "M", "C", "fresh", "F", "run", "cell"]].rename(columns={"date": "event_date"}),
                      on=["station", "event_date"], how="left")
    m["snap"] = [snap_ts(d, tz) for d, tz in zip(m["event_date"], m["tz"])]
    c = candles.merge(m[["ticker", "snap"]], on="ticker")
    c = c[c["end_ts"] == c["snap"]].drop_duplicates("ticker")
    m = m.merge(c[["ticker", "yes_bid", "yes_ask"]], on="ticker", how="left")
    m["yes_won"] = (m["result"] == "yes").astype(int)
    m["city"] = m["station"]

    funnel = {"markets": int(len(m)), "strikes_read_from_ticker": n_filled}
    m = m[m["ticker"].isin(c["ticker"])]
    funnel["with_15h_candle"] = int(len(m))
    m = m[m["M"].notna() & (m["fresh"] == True)].copy()  # noqa: E712  (NaN counts as not fresh)
    funnel["with_fresh_readings"] = int(len(m))
    m["M"] = m["M"].astype(int)
    m["decided"] = [decided(s, fl, cp, M) for s, fl, cp, M in zip(m["strike_type"], m["floor_strike"], m["cap_strike"], m["M"])]

    # rule 3a sample
    a = m[m["yes_bid"].notna() & m["yes_ask"].notna()]
    a = a[(a["yes_bid"] > 0) & (a["yes_ask"] < 1) & (a["yes_ask"] - a["yes_bid"] <= MAX_SPREAD + 1e-9) & (a["yes_ask"] > a["yes_bid"])]
    funnel["3a_quote_ok"] = int(len(a))
    a = a[a["F"].notna()].copy()
    funnel["3a_with_forecast"] = int(len(a))
    a["days_in_group"] = [tables.get(d, {}).get(int(cl), (0, {}))[0] for d, cl in zip(a["event_date"], a["cell"])]
    a = a[a["days_in_group"] >= MIN_DAYS].copy()
    funnel["3a_group_has_50_days"] = int(len(a))
    a["q"] = [chance(s, fl, cp, M, tables[d][int(cl)][1]) for s, fl, cp, M, d, cl in
              zip(a["strike_type"], a["floor_strike"], a["cap_strike"], a["M"], a["event_date"], a["cell"])]
    a["mid"] = (a["yes_bid"] + a["yes_ask"]) / 2

    bets = pd.DataFrame(rule_3a(a) + rule_3b(m))
    funnel["3b_decided"] = int(m["decided"].notna().sum())

    bets.to_csv(os.path.join(OUT, "study3_bets.csv"), index=False)
    cols = ["ticker", "city", "event_date", "strike_type", "floor_strike", "cap_strike", "M", "C", "F", "run", "cell",
            "decided", "yes_bid", "yes_ask", "yes_won", "settle_source"]
    out_m = m[cols].merge(a[["ticker", "days_in_group", "q", "mid"]], on="ticker", how="left")
    out_m.to_csv(os.path.join(OUT, "study3_markets.csv"), index=False)

    result = {"funnel": funnel, "rules": {}, "calibration": s2.calibration(a), "decided_at_15h": decided_report(m),
              "markets_by_city_3a": a.groupby("city").size().to_dict(),
              "first_event": str(min(m["event_date"])) if len(m) else None,
              "last_event": str(max(m["event_date"])) if len(m) else None}
    result["calibration"]["readings_q"] = result["calibration"].pop("forecast_q")
    for rule in ("3a", "3b"):
        b = bets[bets["rule"] == rule] if len(bets) else pd.DataFrame()
        result["rules"][rule] = verdict(rule, b)
    with open(os.path.join(OUT, "study3_result.json"), "w") as f:
        json.dump(result, f, indent=2, default=str)
    print(json.dumps({"funnel": funnel, **{k: {kk: v.get(kk) for kk in ("bets", "days", "mean_per_contract", "t_daily", "bar", "verdict")}
                                           for k, v in result["rules"].items()}}, indent=1, default=str))


if __name__ == "__main__":
    sys.exit(main())
