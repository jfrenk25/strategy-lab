"""Prediction-lab Study 2: weather forecast vs price (rules in predict/RULES.md).

Reads the files written by fetch_weather.py and applies rules 2a, 2b and 2c
exactly as registered on December 1, 2026. Run once:

  python predict/weather/study2.py            # writes predict/weather/out/

Nothing here is tuned after seeing a result.
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import math
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "out")

SNAP_HOUR, CANCEL_HOUR = 10, 12
RUN_LAG_S = 2 * 3600
MAX_SPREAD = 0.10
EDGE = 0.05
MIN_WIDTH = 1.0
WINDOW_DAYS, MIN_PAIRS = 365, 120
DEAD_Q, DEAD_LO, DEAD_HI = 0.02, 0.90, 0.98
BARS = {"2a": 2.5758293035489004, "2b": 2.7130518, "2c": 2.8070337683438042}


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def taker_fee(p: float) -> float:
    return 0.07 * p * (1.0 - p)


def local_ts(day: dt.date, hour: int, tz: str) -> int:
    return int(dt.datetime(day.year, day.month, day.day, hour, 0, tzinfo=ZoneInfo(tz)).timestamp())


EPOCH = pd.Timestamp("1970-01-01", tz="UTC")


def to_epoch(s: pd.Series) -> pd.Series:
    """Whole seconds since 1970 UTC, whatever unit pandas stores the times in."""
    return ((s - EPOCH) // pd.Timedelta(seconds=1)).astype("int64")


def bracket_prob(strike_type: str, floor, cap, centre: float, width: float) -> float:
    """Chance that the whole-degree high lands in the market's YES range.

    'less' (cap):      YES if high < cap      -> top whole degree k = ceil(cap) - 1, P = Phi((k + .5 - c)/w)
    'greater' (floor): YES if high > floor    -> lowest whole degree k = floor(floor) + 1, P = 1 - Phi((k - .5 - c)/w)
    'between':         YES if floor <= high <= cap -> whole degrees ceil(floor)..floor(cap)
    For whole-number strikes this is exactly the formula written in the rules."""
    if strike_type == "less":
        k = math.ceil(float(cap)) - 1
        return norm_cdf((k + 0.5 - centre) / width)
    if strike_type == "greater":
        k = math.floor(float(floor)) + 1
        return 1.0 - norm_cdf((k - 0.5 - centre) / width)
    if strike_type == "between":
        lo, hi = math.ceil(float(floor)), math.floor(float(cap))
        return norm_cdf((hi + 0.5 - centre) / width) - norm_cdf((lo - 0.5 - centre) / width)
    raise ValueError(strike_type)


def yes_wins_from_high(strike_type: str, floor, cap, high: int) -> bool:
    """Used only by the checks (made-up data); real outcomes come from Kalshi's result field."""
    if strike_type == "less":
        return high < float(cap)
    if strike_type == "greater":
        return high > float(floor)
    return float(floor) <= high <= float(cap)


def strike_from_ticker(mk: pd.DataFrame) -> pd.DataFrame:
    """The strike as the ticker states it. B70.5 is 70 to 71; a T market above the event's
    brackets is 'above T' (greater, floor T); one below them is 'below T' (less, cap T)."""
    suf = mk["ticker"].str.rsplit("-", n=1).str[1]
    kind = suf.str[0]
    num = pd.to_numeric(suf.str[1:], errors="coerce")
    b = num.where(kind == "B")
    hi = b.groupby(mk["event_ticker"]).transform("max")
    lo = b.groupby(mk["event_ticker"]).transform("min")
    st = np.select([kind == "B", (kind == "T") & (num > hi), (kind == "T") & (num < lo)],
                   ["between", "greater", "less"], default="")
    floor = np.where(st == "between", num - 0.5, np.where(st == "greater", num, np.nan))
    cap = np.where(st == "between", num + 0.5, np.where(st == "less", num, np.nan))
    return pd.DataFrame({"strike_type": pd.Series(st, index=mk.index).replace("", np.nan),
                         "floor_strike": floor, "cap_strike": cap}, index=mk.index)


def fill_missing_strikes(mk: pd.DataFrame):
    """Kalshi's archive returned some markets without strike fields (all from Jan 16 to Feb 9,
    2025, and every one settled YES, so dropping them would drop only winners). Their tickers
    carry the strike, read the same way as every other market's."""
    mk = mk.copy()
    miss = mk["strike_type"].isna() | (mk["floor_strike"].isna() & mk["cap_strike"].isna())
    if miss.any():
        d = strike_from_ticker(mk)
        for col in ("strike_type", "floor_strike", "cap_strike"):
            mk.loc[miss, col] = d.loc[miss, col]
    if mk["strike_type"].isna().any():
        raise ValueError(f"{int(mk['strike_type'].isna().sum())} markets still have no strike")
    return mk, int(miss.sum())


def cli_frame(cli: pd.DataFrame) -> pd.DataFrame:
    cli = cli.copy()
    cli["date"] = pd.to_datetime(cli["date"]).dt.date
    cli["high"] = pd.to_numeric(cli["high"], errors="coerce")
    return cli.dropna(subset=["high"]).drop_duplicates(["station", "date"], keep="last")


# ---------------------------------------------------------------- forecast and error window
def load_nbm() -> pd.DataFrame:
    df = pd.read_csv(os.path.join(DATA, "nbm_txn.csv.gz"))
    df["runtime"] = pd.to_datetime(df["runtime"], utc=True)
    df["ftime"] = pd.to_datetime(df["ftime"], utc=True)
    df["txn"] = pd.to_numeric(df["txn"], errors="coerce")
    df = df.dropna(subset=["txn"])
    # the max-temperature value for event day D is the one valid at 00:00 UTC on D+1
    df = df[df["ftime"].dt.hour == 0]
    return df


def forecast_for(index: dict, station: str, day: dt.date, tz: str):
    """Latest run issued at or before 10:00 local minus 2 h on `day`; its TXN valid 00 UTC on day+1.

    index[(station, valid_epoch)] = (sorted runtime epochs, txn values)."""
    cutoff = local_ts(day, SNAP_HOUR, tz) - RUN_LAG_S
    valid = int(dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc).timestamp()) + 86400
    entry = index.get((station, valid))
    if entry is None:
        return None, None
    runs, vals = entry
    k = int(np.searchsorted(runs, cutoff, side="right")) - 1
    if k < 0:
        return None, None
    return float(vals[k]), int(runs[k])


def nbm_index(nbm: pd.DataFrame) -> dict:
    df = nbm.assign(r=to_epoch(nbm["runtime"]), v=to_epoch(nbm["ftime"]))
    df = df.sort_values(["station", "v", "r"]).drop_duplicates(["station", "v", "r"], keep="last")
    out = {}
    for (st, v), g in df.groupby(["station", "v"]):
        out[(st, int(v))] = (g["r"].to_numpy(dtype=np.int64), g["txn"].to_numpy(dtype=float))
    return out


def build_daily_forecasts(nbm: pd.DataFrame, stations: dict, first: dt.date, last: dt.date) -> pd.DataFrame:
    index = nbm_index(nbm)
    out = []
    for st, tz in stations.items():
        day = first
        while day <= last:
            f, run = forecast_for(index, st, day, tz)
            out.append({"station": st, "date": day, "f": f, "run": run})
            day += dt.timedelta(days=1)
    return pd.DataFrame(out)


def error_stats(daily: pd.DataFrame, cli: pd.DataFrame) -> pd.DataFrame:
    """For each station and day D: bias and spread of (high - forecast) over D-365..D-1."""
    m = daily.merge(cli, on=["station", "date"], how="left")
    m["err"] = m["high"] - m["f"]
    res = []
    for st, g in m.groupby("station"):
        g = g.sort_values("date").set_index("date")
        dates = list(g.index)
        d64 = np.array(dates, dtype="datetime64[D]")
        arr = g["err"].to_numpy(dtype=float)
        for i, d in enumerate(dates):
            lo = d - dt.timedelta(days=WINDOW_DAYS)
            # window D-365 .. D-1, strictly before the event day
            j0 = int(np.searchsorted(d64, np.datetime64(lo), side="left"))
            w = arr[j0:i]
            w = w[~np.isnan(w)]
            if len(w) >= MIN_PAIRS:
                res.append({"station": st, "date": d, "bias": float(w.mean()), "spread": float(w.std(ddof=1)), "pairs": len(w)})
            else:
                res.append({"station": st, "date": d, "bias": np.nan, "spread": np.nan, "pairs": len(w)})
    return pd.DataFrame(res)


# ---------------------------------------------------------------- the rules
def apply_rules(mk: pd.DataFrame, trades: pd.DataFrame):
    """mk: one row per market with q, yes_bid, yes_ask, yes_won, city, event_date, snap, noon."""
    bets = []
    tr_by = {t: g for t, g in trades.groupby("ticker")} if len(trades) else {}
    for r in mk.itertuples(index=False):
        q, bid, ask = r.q, r.yes_bid, r.yes_ask
        yes_won = bool(r.yes_won)
        base = {"ticker": r.ticker, "city": r.city, "event_date": r.event_date, "q": q, "bid": bid, "ask": ask}
        # 2a: take the price
        fee_y = taker_fee(ask)
        no_cost = 1.0 - bid
        fee_n = taker_fee(no_cost)
        if q - ask - fee_y >= EDGE:
            bets.append({**base, "rule": "2a", "side": "yes", "cost": ask, "fee": fee_y,
                         "pnl": (1.0 if yes_won else 0.0) - ask - fee_y,
                         "pnl_worse": (1.0 if yes_won else 0.0) - (ask + 0.01) - taker_fee(min(ask + 0.01, 0.99))})
        elif (1.0 - q) - no_cost - fee_n >= EDGE:
            bets.append({**base, "rule": "2a", "side": "no", "cost": no_cost, "fee": fee_n,
                         "pnl": (0.0 if yes_won else 1.0) - no_cost - fee_n,
                         "pnl_worse": (0.0 if yes_won else 1.0) - (no_cost + 0.01) - taker_fee(min(no_cost + 0.01, 0.99))})
        # 2c: dead brackets
        if q <= DEAD_Q and DEAD_LO <= no_cost <= DEAD_HI:
            bets.append({**base, "rule": "2c", "side": "no", "cost": no_cost, "fee": fee_n,
                         "pnl": (0.0 if yes_won else 1.0) - no_cost - fee_n,
                         "pnl_worse": (0.0 if yes_won else 1.0) - (no_cost + 0.01) - taker_fee(min(no_cost + 0.01, 0.99))})
        # 2b: rest orders until 12:00 local
        tr = tr_by.get(r.ticker)
        if tr is not None:
            tr = tr[(tr["ts"] >= r.snap) & (tr["ts"] < r.noon)]
        b_y = math.floor(round((q - EDGE) * 100, 6)) / 100.0
        b_n = math.floor(round(((1.0 - q) - EDGE) * 100, 6)) / 100.0
        if b_y >= 0.01 and b_y < ask:
            filled = tr is not None and ((tr["side"] == "no") & (tr["yes_price"] < b_y - 1e-9)).any()
            if filled:
                bets.append({**base, "rule": "2b", "side": "yes", "cost": b_y, "fee": 0.0,
                             "pnl": (1.0 if yes_won else 0.0) - b_y,
                             "pnl_worse": (1.0 if yes_won else 0.0) - (b_y + 0.01),
                             "pnl_makerfee": (1.0 if yes_won else 0.0) - b_y - 0.0175 * b_y * (1 - b_y)})
        if b_n >= 0.01 and b_n < no_cost:
            filled = tr is not None and ((tr["side"] == "yes") & (tr["no_price"] < b_n - 1e-9)).any()
            if filled:
                bets.append({**base, "rule": "2b", "side": "no", "cost": b_n, "fee": 0.0,
                             "pnl": (0.0 if yes_won else 1.0) - b_n,
                             "pnl_worse": (0.0 if yes_won else 1.0) - (b_n + 0.01),
                             "pnl_makerfee": (0.0 if yes_won else 1.0) - b_n - 0.0175 * b_n * (1 - b_n)})
    return pd.DataFrame(bets)


def daily_t(df: pd.DataFrame, col: str = "pnl"):
    d = df.groupby("event_date")[col].mean()
    n = len(d)
    if n < 2 or d.std(ddof=1) == 0:
        return float(d.mean()) if n else float("nan"), float("nan"), n
    return float(d.mean()), float(d.mean() / (d.std(ddof=1) / math.sqrt(n))), n


def verdict(rule: str, b: pd.DataFrame) -> dict:
    out = {"rule": rule, "bets": len(b)}
    if b.empty:
        out.update(verdict="FAIL", reasons=["no bets"])
        return out
    days = sorted(b["event_date"].unique())
    mean_bet = float(b["pnl"].mean())
    dmean, t, ndays = daily_t(b)
    half = days[len(days) // 2]
    first, second = b[b["event_date"] < half], b[b["event_date"] >= half]
    by_city = b.groupby("city")["pnl"].sum().sort_values(ascending=False)
    best_city = by_city.index[0]
    rest = b[b["city"] != best_city]
    checks = {
        "1_enough": len(b) >= 300 and ndays >= 60,
        "2_tstat": mean_bet > 0 and not math.isnan(t) and t >= BARS[rule],
        "3_halves": (first["pnl"].mean() > 0 if len(first) else False) and (second["pnl"].mean() > 0 if len(second) else False),
        "4_worse_costs": float(b["pnl_worse"].mean()) > 0,
        "5_without_best_city": (float(rest["pnl"].mean()) > 0) if len(rest) else False,
    }
    cum = b.sort_values(["event_date", "ticker"])["pnl"].cumsum()
    dd = float((cum.cummax() - cum).max())
    losing = 0
    worst_run = 0
    for v in b.sort_values(["event_date", "ticker"])["pnl"]:
        losing = losing + 1 if v < 0 else 0
        worst_run = max(worst_run, losing)
    out.update({
        "days": ndays, "mean_per_contract": mean_bet, "daily_mean": dmean, "t_daily": t, "bar": BARS[rule],
        "win_rate": float((b["pnl"] > 0).mean()), "total_pnl": float(b["pnl"].sum()),
        "first_half_mean": float(first["pnl"].mean()) if len(first) else None,
        "second_half_mean": float(second["pnl"].mean()) if len(second) else None,
        "mean_worse_costs": float(b["pnl_worse"].mean()),
        "best_city": best_city, "mean_without_best_city": float(rest["pnl"].mean()) if len(rest) else None,
        "max_drawdown_contracts": dd, "longest_losing_run": worst_run,
        "by_city": {k: {"bets": int((b["city"] == k).sum()), "pnl": float(v)} for k, v in by_city.items()},
        "checks": checks,
        "verdict": "PASS" if all(checks.values()) else "FAIL",
    })
    if rule == "2b" and "pnl_makerfee" in b:
        out["mean_with_standard_maker_fee"] = float(b["pnl_makerfee"].mean())
    return out


def calibration(mk: pd.DataFrame) -> dict:
    res = {}
    for name, col in (("forecast_q", "q"), ("market_mid", "mid")):
        bins = np.linspace(0, 1, 11)
        idx = np.clip(np.digitize(mk[col], bins) - 1, 0, 9)
        table = []
        for k in range(10):
            s = mk[idx == k]
            table.append({"band": f"{bins[k]:.1f}-{bins[k + 1]:.1f}", "n": int(len(s)),
                          "mean_prob": float(s[col].mean()) if len(s) else None,
                          "came_true": float(s["yes_won"].mean()) if len(s) else None})
        res[name] = {"brier": float(((mk[col] - mk["yes_won"]) ** 2).mean()), "table": table}
    return res


def main():
    os.makedirs(OUT, exist_ok=True)
    markets = pd.read_csv(os.path.join(DATA, "markets.csv"))
    markets["event_date"] = pd.to_datetime(markets["event_date"]).dt.date
    markets, n_filled = fill_missing_strikes(markets)
    candles = pd.read_csv(os.path.join(DATA, "candles.csv.gz"))
    trades = pd.read_csv(os.path.join(DATA, "trades.csv.gz"))
    cli = cli_frame(pd.read_csv(os.path.join(DATA, "cli_high.csv.gz")))
    nbm = load_nbm()

    stations = dict(markets.groupby("station")["tz"].first())
    first = min(markets["event_date"]) - dt.timedelta(days=WINDOW_DAYS + 1)
    last = max(markets["event_date"])
    daily = build_daily_forecasts(nbm, stations, first, last)
    stats = error_stats(daily, cli)
    fc = daily.merge(stats, on=["station", "date"], how="left")

    m = markets.merge(fc.rename(columns={"date": "event_date"}), on=["station", "event_date"], how="left")
    m["snap"] = [local_ts(d, SNAP_HOUR, tz) for d, tz in zip(m["event_date"], m["tz"])]
    m["noon"] = [local_ts(d, CANCEL_HOUR, tz) for d, tz in zip(m["event_date"], m["tz"])]
    c = candles.merge(m[["ticker", "snap"]], on="ticker")
    c = c[c["end_ts"] == c["snap"]].drop_duplicates("ticker")
    m = m.merge(c[["ticker", "yes_bid", "yes_ask"]], on="ticker", how="left")

    funnel = {"markets": int(len(m)), "strikes_read_from_ticker": n_filled}
    m = m[m["yes_bid"].notna() & m["yes_ask"].notna()]
    funnel["with_10am_candle"] = int(len(m))
    m = m[(m["yes_bid"] > 0) & (m["yes_ask"] < 1) & (m["yes_ask"] - m["yes_bid"] <= MAX_SPREAD + 1e-9) & (m["yes_ask"] > m["yes_bid"])]
    funnel["quote_ok"] = int(len(m))
    m = m[m["f"].notna() & m["bias"].notna()]
    funnel["forecast_and_120_error_days"] = int(len(m))
    m["centre"] = m["f"] + m["bias"]
    m["width"] = np.maximum(m["spread"], MIN_WIDTH)
    m["q"] = [bracket_prob(s, fl, cp, ce, w) for s, fl, cp, ce, w in zip(m["strike_type"], m["floor_strike"], m["cap_strike"], m["centre"], m["width"])]
    m["yes_won"] = (m["result"] == "yes").astype(int)
    m["mid"] = (m["yes_bid"] + m["yes_ask"]) / 2
    m["city"] = m["station"]

    t = trades.copy()
    t["ts"] = to_epoch(pd.to_datetime(t["created_time"], utc=True, format="ISO8601"))
    t["side"] = t["taker_outcome_side"].fillna(t.get("taker_side"))
    bets = apply_rules(m, t)
    bets.to_csv(os.path.join(OUT, "study2_bets.csv"), index=False)
    m[["ticker", "city", "event_date", "strike_type", "floor_strike", "cap_strike", "f", "bias", "spread", "pairs",
       "centre", "width", "q", "yes_bid", "yes_ask", "mid", "yes_won", "settle_source"]].to_csv(os.path.join(OUT, "study2_markets.csv"), index=False)

    result = {"funnel": funnel, "rules": {}, "calibration": calibration(m),
              "markets_by_city": m.groupby("city").size().to_dict(),
              "first_event": str(min(m["event_date"])) if len(m) else None,
              "last_event": str(max(m["event_date"])) if len(m) else None}
    for rule in ("2a", "2b", "2c"):
        b = bets[bets["rule"] == rule] if len(bets) else pd.DataFrame()
        result["rules"][rule] = verdict(rule, b)
    with open(os.path.join(OUT, "study2_result.json"), "w") as f:
        json.dump(result, f, indent=2, default=str)
    print(json.dumps({"funnel": funnel, **{k: {kk: v.get(kk) for kk in ("bets", "days", "mean_per_contract", "t_daily", "bar", "verdict")} for k, v in result["rules"].items()}}, indent=1, default=str))


if __name__ == "__main__":
    sys.exit(main())
