"""Download the data for prediction-lab Study 4 (options-implied price vs Kalshi's daily crypto markets).

Public, read-only sources. No account or key is needed.
  - Kalshi trade API: every market of the daily 5 p.m. ET KXBTCD and KXETHD events,
    January 1, 2025 to November 30, 2026, and each market's hourly candle ending 12:00 ET.
  - Deribit: the DVOL index for BTC and ETH, hourly, from January 2024.
  - Coinbase: BTC-USD and ETH-USD hourly candles, from January 2024.

Stages (each resumes from what is already on disk):
  python predict/crypto/fetch_crypto.py markets
  python predict/crypto/fetch_crypto.py candles --shard I --nshards N --workers W
  python predict/crypto/fetch_crypto.py sources
  python predict/crypto/fetch_crypto.py combine

Writes to predict/crypto/data/. The rules are in predict/RULES.md (Study 4); this script
only downloads and does not compare any price with any outcome.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from zoneinfo import ZoneInfo

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "weather"))
import fetch_weather as fw  # noqa: E402  (shared Kalshi helpers; that file is not changed)

DATA = os.path.join(HERE, "data")
RAW = os.path.join(DATA, "raw")
SERIES = {"KXBTCD": "BTC", "KXETHD": "ETH"}
FIRST_EVENT = dt.date(2025, 1, 1)
LAST_EVENT = dt.date(2026, 11, 30)
SOURCE_FIRST = dt.datetime(2024, 1, 1, tzinfo=dt.timezone.utc)
SOURCE_LAST = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
NY = ZoneInfo("America/New_York")
SNAP_HOUR, SETTLE_HOUR = 12, 17
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
MARKET_FIELDS = ["ticker", "event_ticker", "series", "coin", "event_date", "strike_type", "floor_strike", "cap_strike",
                 "open_time", "close_time", "result", "source", "volume", "market_type"]
OTHER_RATE = fw.RateLimiter(3.0)


def ny_ts(day: dt.date, hour: int) -> int:
    return int(dt.datetime(day.year, day.month, day.day, hour, tzinfo=NY).timestamp())


def event_ticker(series: str, day: dt.date) -> str:
    return f"{series}-{day:%y}{MON[day.month - 1]}{day:%d}{SETTLE_HOUR:02d}"


# ---------------------------------------------------------------- stage: markets
def event_markets(e: str):
    for source, path in (("live", "/markets"), ("historical", "/historical/markets")):
        j = fw.get(fw.KALSHI + path, {"event_ticker": e, "limit": 1000})
        ms = (j or {}).get("markets") or []
        if ms:
            return source, ms
    return None, []


def stage_markets():
    jobs = []
    day = FIRST_EVENT
    while day <= LAST_EVENT:
        for s in SERIES:
            jobs.append((s, day))
        day += dt.timedelta(days=1)
    rows, missing = [], []
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(event_markets, event_ticker(s, d)): (s, d) for s, d in jobs}
        for n, fu in enumerate(as_completed(futs), 1):
            s, d = futs[fu]
            source, ms = fu.result()
            if not ms:
                missing.append(event_ticker(s, d))
            for m in ms:
                if m.get("result") not in ("yes", "no") or m.get("market_type", "binary") != "binary":
                    continue
                rows.append({"ticker": m["ticker"], "event_ticker": m["event_ticker"], "series": s, "coin": SERIES[s],
                             "event_date": d.isoformat(), "strike_type": m.get("strike_type"),
                             "floor_strike": m.get("floor_strike"), "cap_strike": m.get("cap_strike"),
                             "open_time": m.get("open_time"), "close_time": m.get("close_time"), "result": m.get("result"),
                             "source": source, "volume": fw.fp(m, "volume"), "market_type": m.get("market_type", "binary")})
            if n % 200 == 0:
                print(f"  {n}/{len(jobs)} events, {len(rows)} markets", flush=True)
    rows.sort(key=lambda r: r["ticker"])
    fw.write_csv(os.path.join(DATA, "markets.csv"), rows, MARKET_FIELDS)
    with open(os.path.join(DATA, "missing_events.json"), "w") as f:
        json.dump(sorted(missing), f)
    print(f"markets {len(rows)} in {len({r['event_ticker'] for r in rows})} events; events not found {len(missing)}")


# ---------------------------------------------------------------- stage: candles at 12:00 ET
def fetch_candle(m: dict):
    snap = ny_ts(dt.date.fromisoformat(m["event_date"]), SNAP_HOUR)
    if m["source"] == "historical":
        path = f"/historical/markets/{m['ticker']}/candlesticks"
    else:
        path = f"/series/{m['series']}/markets/{m['ticker']}/candlesticks"
    cj = fw.get(fw.KALSHI + path, {"start_ts": snap - 3600, "end_ts": snap, "period_interval": 60})
    return [fw.candle_row(m["ticker"], c) for c in (cj or {}).get("candlesticks") or []]


def stage_candles(shard: int, nshards: int, workers: int):
    markets = fw.read_csv(os.path.join(DATA, "markets.csv"))
    mine = [m for i, m in enumerate(sorted(markets, key=lambda r: r["ticker"])) if i % nshards == shard]
    out = os.path.join(RAW, f"cc_{shard:02d}_of_{nshards:02d}.jsonl")
    os.makedirs(RAW, exist_ok=True)
    done = set()
    if os.path.exists(out):
        with open(out) as f:
            for line in f:
                try:
                    done.add(json.loads(line)["ticker"])
                except Exception:
                    pass
    todo = [m for m in mine if m["ticker"] not in done]
    print(f"shard {shard}/{nshards}: {len(mine)} markets, {len(done)} done, {len(todo)} to fetch", flush=True)
    lock = threading.Lock()
    t0, n = time.time(), 0
    with open(out, "a") as f, ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fetch_candle, m): m for m in todo}
        for fu in as_completed(futs):
            m = futs[fu]
            try:
                rec = {"ticker": m["ticker"], "candles": fu.result()}
            except Exception as e:
                rec = {"ticker": m["ticker"], "error": str(e)[:300]}
            with lock:
                f.write(json.dumps(rec) + "\n")
                n += 1
                if n % 1000 == 0:
                    f.flush()
                    print(f"  {n}/{len(todo)} in {time.time() - t0:.0f}s", flush=True)
    print(f"shard {shard} done: {n} fetched in {time.time() - t0:.0f}s")


# ---------------------------------------------------------------- stage: DVOL and Coinbase
def other_get(url, params):
    err = ""
    for attempt in range(6):
        OTHER_RATE.wait()
        try:
            r = fw.SESSION.get(url, params=params, timeout=60)
        except requests.RequestException as e:
            err = str(e)
        else:
            if r.status_code == 200:
                return r.json()
            err = f"HTTP {r.status_code} {r.text[:200]}"
            if 400 <= r.status_code < 500 and r.status_code != 429:
                raise RuntimeError(f"{err} :: {url} {params}")
        time.sleep(min(60, 3 * 2 ** attempt))
    raise RuntimeError(f"GET failed: {url} {params} :: {err}")


def fetch_dvol(coin: str):
    rows = {}
    start = SOURCE_FIRST
    while start < SOURCE_LAST:
        end = min(start + dt.timedelta(days=20), SOURCE_LAST)
        e_ms = int(end.timestamp() * 1000)
        while True:
            j = other_get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                          {"currency": coin, "start_timestamp": int(start.timestamp() * 1000), "end_timestamp": e_ms,
                           "resolution": "3600"})
            res = j.get("result") or {}
            for ts, o, h, lo, c in res.get("data") or []:
                rows[int(ts) // 1000] = {"coin": coin, "ts": int(ts) // 1000, "open": o, "high": h, "low": lo, "close": c}
            cont = res.get("continuation")
            if not cont or int(cont) <= int(start.timestamp() * 1000) or int(cont) >= e_ms:
                break
            e_ms = int(cont)
        start = end
    print(f"DVOL {coin}: {len(rows)} hours")
    return [rows[k] for k in sorted(rows)]


def fetch_spot(coin: str):
    rows = {}
    start = SOURCE_FIRST
    step = dt.timedelta(hours=290)          # Coinbase returns at most 300 candles a request
    while start < SOURCE_LAST:
        end = min(start + step, SOURCE_LAST)
        j = other_get(f"https://api.exchange.coinbase.com/products/{coin}-USD/candles",
                      {"granularity": 3600, "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "end": end.strftime("%Y-%m-%dT%H:%M:%SZ")})
        for t, lo, hi, o, c, v in j or []:
            rows[int(t)] = {"coin": coin, "ts": int(t), "open": o, "high": hi, "low": lo, "close": c, "volume": v}
        start = end
    print(f"Coinbase {coin}-USD: {len(rows)} hours")
    return [rows[k] for k in sorted(rows)]


def stage_sources():
    fw.write_csv(os.path.join(DATA, "dvol.csv.gz"), fetch_dvol("BTC") + fetch_dvol("ETH"), ["coin", "ts", "open", "high", "low", "close"])
    fw.write_csv(os.path.join(DATA, "spot.csv.gz"), fetch_spot("BTC") + fetch_spot("ETH"), ["coin", "ts", "open", "high", "low", "close", "volume"])


# ---------------------------------------------------------------- stage: combine
def stage_combine():
    candles, errors, seen = [], [], set()
    for name in sorted(os.listdir(RAW)):
        if not name.startswith("cc_"):
            continue
        with open(os.path.join(RAW, name)) as f:
            for line in f:
                rec = json.loads(line)
                if rec["ticker"] in seen:
                    continue
                if "error" in rec:
                    errors.append(rec)
                    continue
                seen.add(rec["ticker"])
                candles += rec["candles"]
    fw.write_csv(os.path.join(DATA, "candles12.csv.gz"), candles, fw.CANDLE_FIELDS)
    with open(os.path.join(DATA, "fetch_errors.json"), "w") as f:
        json.dump(errors, f)
    print(f"markets with a candle request {len(seen)}, candles {len(candles)}, errors {len(errors)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["markets", "candles", "sources", "combine"])
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    if a.stage == "markets":
        stage_markets()
    elif a.stage == "candles":
        stage_candles(a.shard, a.nshards, a.workers)
    elif a.stage == "sources":
        stage_sources()
    else:
        stage_combine()


if __name__ == "__main__":
    sys.exit(main())
