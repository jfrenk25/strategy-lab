"""Download the data for prediction-lab Study 2 (weather forecast vs price).

Public, read-only sources. No account or key is needed.
  - Kalshi trade API: daily high-temperature markets, the hourly candle that
    ends at 10:00 local on the event day, and trades from 10:00 to 12:00 local.
  - Iowa State (IEM): National Blend of Models station runs (NBS) and the
    NWS Daily Climate Report highs.

Stages (run in order; each one resumes from what is already on disk):
  python predict/weather/fetch_weather.py markets
  python predict/weather/fetch_weather.py quotes  [--shard I --nshards N]
  python predict/weather/fetch_weather.py iem
  python predict/weather/fetch_weather.py combine

Writes to predict/weather/data/.  The rules are in predict/RULES.md (Study 2);
this script only downloads and does not compare any price with any outcome.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import io
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from zoneinfo import ZoneInfo

import requests

KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
IEM = "https://mesonet.agron.iastate.edu"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
RAW = os.path.join(DATA, "raw")

FIRST_EVENT = dt.date(2025, 1, 1)
LAST_EVENT = dt.date(2026, 11, 29)
CAL_FIRST = FIRST_EVENT - dt.timedelta(days=366)   # error window needs the 365 days before

# NWS climate stations that Kalshi's US daily-high markets name (CLIxxx -> Kxxx), with time zones.
STATION_TZ = {
    "KNYC": "America/New_York", "KLGA": "America/New_York", "KJFK": "America/New_York",
    "KEWR": "America/New_York", "KTTN": "America/New_York", "KPHL": "America/New_York",
    "KBOS": "America/New_York", "KDCA": "America/New_York", "KIAD": "America/New_York",
    "KBWI": "America/New_York", "KATL": "America/New_York", "KMIA": "America/New_York",
    "KSDF": "America/Kentucky/Louisville", "KDTW": "America/Detroit",
    "KMDW": "America/Chicago", "KORD": "America/Chicago", "KAUS": "America/Chicago",
    "KHOU": "America/Chicago", "KIAH": "America/Chicago", "KDFW": "America/Chicago",
    "KDAL": "America/Chicago", "KSAT": "America/Chicago", "KOKC": "America/Chicago",
    "KMSP": "America/Chicago", "KMSY": "America/Chicago", "KSTL": "America/Chicago",
    "KDEN": "America/Denver", "KPHX": "America/Phoenix", "KLAS": "America/Los_Angeles",
    "KLAX": "America/Los_Angeles", "KSFO": "America/Los_Angeles", "KSAN": "America/Los_Angeles",
    "KSEA": "America/Los_Angeles",
}
EXCLUDE_SERIES = {"HIGHUS", "KXHIGHUS", "KXDVHIGH"}
MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


# ---------------------------------------------------------------- HTTP helpers
class RateLimiter:
    def __init__(self, per_sec: float):
        self.gap = 1.0 / per_sec
        self.lock = threading.Lock()
        self.next = 0.0

    def wait(self):
        with self.lock:
            now = time.monotonic()
            if now < self.next:
                time.sleep(self.next - now)
            self.next = max(now, self.next) + self.gap


SESSION = requests.Session()
SESSION.headers["User-Agent"] = "strategy-lab prediction study (github.com/jfrenk25/strategy-lab)"
KALSHI_RATE = RateLimiter(float(os.environ.get("KALSHI_RPS", "8")))
IEM_RATE = RateLimiter(1.0)


def get(url: str, params=None, limiter=KALSHI_RATE, tries: int = 6, as_json: bool = True):
    for attempt in range(tries):
        limiter.wait()
        try:
            r = SESSION.get(url, params=params, timeout=60)
        except requests.RequestException as e:  # network hiccup
            err = str(e)
        else:
            if r.status_code == 200:
                return r.json() if as_json else r.text
            if r.status_code == 404:
                return None
            err = f"HTTP {r.status_code} {r.text[:200]}"
            if 400 <= r.status_code < 500 and r.status_code != 429:
                raise RuntimeError(f"{err} :: {url} {params}")   # a bad request will not get better
            if r.status_code == 429:
                time.sleep(min(60, 5 * (attempt + 1)))
        time.sleep(min(30, 2 ** attempt))
    raise RuntimeError(f"GET failed after {tries} tries: {url} {params} :: {err}")


def paged(path: str, params: dict, key: str):
    params = dict(params)
    cursor = None
    while True:
        if cursor:
            params["cursor"] = cursor
        j = get(KALSHI + path, params)
        if not j:
            return
        for row in j.get(key) or []:
            yield row
        cursor = j.get("cursor")
        if not cursor:
            return


def dollars(obj: dict, name: str):
    """Price fields come as '0.4200' strings (new API) or integer cents (old API)."""
    if obj is None:
        return None
    v = obj.get(name + "_dollars")
    if v is not None:
        return float(v)
    v = obj.get(name)
    if v is None:
        return None
    if isinstance(v, int):          # old API: integer cents
        return v / 100.0
    return float(v)


def fp(obj: dict, name: str):
    v = obj.get(name + "_fp", obj.get(name))
    return None if v is None else float(v)


# ---------------------------------------------------------------- helpers
def event_date(event_ticker: str):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})$", event_ticker)
    if not m:
        return None
    yy, mon, dd = m.groups()
    if mon not in MONTHS:
        return None
    return dt.date(2000 + int(yy), MONTHS[mon], int(dd))


def cli_station(rules: str):
    m = re.search(r"\bCLI([A-Z]{3})\b", rules or "")
    return ("K" + m.group(1)) if m else None


def rules_place(rules: str):
    m = re.search(r"recorded (?:at|in) (.+?) for ", rules or "")
    return m.group(1).strip() if m else ""


def series_link_station(series: dict):
    for s in series.get("settlement_sources") or []:
        m = re.search(r"issuedby=([A-Z]{3})", s.get("url") or "", re.I)
        if m:
            return "K" + m.group(1).upper()
    return None


def local_ts(day: dt.date, hour: int, tz: str) -> int:
    return int(dt.datetime(day.year, day.month, day.day, hour, 0, tzinfo=ZoneInfo(tz)).timestamp())


def write_csv(path: str, rows: list[dict], fields: list[str]):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def read_csv(path: str) -> list[dict]:
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- stage: markets
MARKET_FIELDS = ["ticker", "event_ticker", "series", "station", "station_from", "place", "tz", "event_date",
                 "strike_type", "floor_strike", "cap_strike", "open_time", "close_time", "result", "source",
                 "volume", "market_type", "settle_source"]


def stage_markets():
    """Station (Study 2 amendment of Dec 1, 2026, made before any prices or outcomes were downloaded):
    the CLI code in the market's rules (CLINYC -> KNYC); for markets whose rules name the station
    only by place, the station the same series names by CLI code in its other markets; failing
    that, the station in the series' NWS settlement link (issuedby=XXX)."""
    j = get(KALSHI + "/series", {"category": "Climate and Weather"})
    series = [s for s in (j.get("series") or []) if s.get("frequency") == "daily"
              and "HIGH" in s.get("ticker", "") and s["ticker"] not in EXCLUDE_SERIES]
    os.makedirs(RAW, exist_ok=True)
    with open(os.path.join(RAW, "series.json"), "w") as f:
        json.dump(series, f)
    rows = []
    for s in sorted(series, key=lambda x: x["ticker"]):
        st = s["ticker"]
        link = series_link_station(s)
        mine = []
        for path, source in (("/markets", "live"), ("/historical/markets", "historical")):
            params = {"series_ticker": st, "limit": 1000}
            if source == "live":
                params["status"] = "settled"
            for m in paged(path, params, "markets"):
                ed = event_date(m.get("event_ticker", ""))
                if ed is None or not (FIRST_EVENT <= ed <= LAST_EVENT):
                    continue
                if m.get("result") not in ("yes", "no"):
                    continue
                rules = m.get("rules_primary") or ""
                mine.append({
                    "ticker": m["ticker"], "event_ticker": m["event_ticker"], "series": st,
                    "code_station": cli_station(rules), "place": rules_place(rules), "event_date": ed.isoformat(),
                    "strike_type": m.get("strike_type"), "floor_strike": m.get("floor_strike"),
                    "cap_strike": m.get("cap_strike"), "open_time": m.get("open_time"),
                    "close_time": m.get("close_time"), "result": m.get("result"), "source": source,
                    "volume": fp(m, "volume"), "market_type": m.get("market_type"),
                    "settle_source": "weather.com" if "weather.com" in rules.lower() or "weather company" in rules.lower() else "nws",
                })
        coded = {r["code_station"] for r in mine if r["code_station"]}
        series_station = next(iter(coded)) if len(coded) == 1 else None
        kept = 0
        for r in mine:
            if r["code_station"]:
                station, how = r["code_station"], "rules_code"
            elif series_station:
                station, how = series_station, "series_code"
            elif link:
                station, how = link, "series_link"
            else:
                continue
            if station not in STATION_TZ:
                continue
            r.update(station=station, station_from=how, tz=STATION_TZ[station])
            rows.append(r)
            kept += 1
        print(f"{st}: {len(mine)} markets in period, kept {kept}; coded stations {sorted(coded)}; link {link}", flush=True)
    seen, uniq = set(), []
    for r in rows:
        if r["ticker"] not in seen:
            seen.add(r["ticker"])
            uniq.append(r)
    write_csv(os.path.join(DATA, "markets.csv"), uniq, MARKET_FIELDS)
    # one line per (series, station, how, place) for the hand check of place names
    combos = {}
    for r in uniq:
        k = (r["series"], r["station"], r["station_from"], r["place"])
        combos.setdefault(k, [0, r["event_date"], r["event_date"]])
        c = combos[k]
        c[0] += 1
        c[1] = min(c[1], r["event_date"])
        c[2] = max(c[2], r["event_date"])
    write_csv(os.path.join(DATA, "station_map.csv"),
              [{"series": k[0], "station": k[1], "station_from": k[2], "place": k[3], "markets": v[0], "first": v[1], "last": v[2]}
               for k, v in sorted(combos.items())],
              ["series", "station", "station_from", "place", "markets", "first", "last"])
    print(f"markets kept {len(uniq)}")


# ---------------------------------------------------------------- stage: quotes (candle + trades)
CANDLE_FIELDS = ["ticker", "end_ts", "yes_bid", "yes_ask", "price_close", "volume"]
TRADE_FIELDS = ["ticker", "created_time", "yes_price", "no_price", "count", "taker_outcome_side", "taker_side"]


def candle_row(ticker: str, c: dict):
    return {"ticker": ticker, "end_ts": c.get("end_period_ts"),
            "yes_bid": dollars(c.get("yes_bid") or {}, "close"),
            "yes_ask": dollars(c.get("yes_ask") or {}, "close"),
            "price_close": dollars(c.get("price") or {}, "close"),
            "volume": fp(c, "volume")}


def trade_row(t: dict):
    side = t.get("taker_outcome_side")
    if side is None:
        side = t.get("taker_side")
    return {"ticker": t.get("ticker"), "created_time": t.get("created_time"),
            "yes_price": dollars(t, "yes_price"), "no_price": dollars(t, "no_price"),
            "count": fp(t, "count"), "taker_outcome_side": side, "taker_side": t.get("taker_side")}


def fetch_market_quotes(m: dict):
    """Hourly candle ending 10:00 local, and trades 10:00-12:00 local, for one market."""
    day = dt.date.fromisoformat(m["event_date"])
    snap = local_ts(day, 10, m["tz"])
    noon = local_ts(day, 12, m["tz"])
    hist = m["source"] == "historical"
    if hist:
        cpath = f"/historical/markets/{m['ticker']}/candlesticks"
    else:
        cpath = f"/series/{m['series']}/markets/{m['ticker']}/candlesticks"
    cj = get(KALSHI + cpath, {"start_ts": snap - 3600, "end_ts": snap, "period_interval": 60})
    candles = [candle_row(m["ticker"], c) for c in (cj or {}).get("candlesticks") or []]
    tpath = "/historical/trades" if hist else "/markets/trades"
    trades = [trade_row(t) for t in paged(tpath, {"ticker": m["ticker"], "min_ts": snap, "max_ts": noon, "limit": 1000}, "trades")]
    return candles, trades


def stage_quotes(shard: int, nshards: int, workers: int):
    markets = read_csv(os.path.join(DATA, "markets.csv"))
    mine = [m for i, m in enumerate(sorted(markets, key=lambda r: r["ticker"])) if i % nshards == shard]
    out = os.path.join(RAW, f"quotes_{shard:02d}_of_{nshards:02d}.jsonl")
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
        futs = {ex.submit(fetch_market_quotes, m): m for m in todo}
        for fu in as_completed(futs):
            m = futs[fu]
            try:
                candles, trades = fu.result()
                rec = {"ticker": m["ticker"], "candles": candles, "trades": trades}
            except Exception as e:
                rec = {"ticker": m["ticker"], "error": str(e)[:300]}
            with lock:
                f.write(json.dumps(rec) + "\n")
                n += 1
                if n % 500 == 0:
                    f.flush()
                    print(f"  {n}/{len(todo)} in {time.time() - t0:.0f}s", flush=True)
    print(f"shard {shard} done: {n} fetched in {time.time() - t0:.0f}s")


# ---------------------------------------------------------------- stage: IEM (NBM runs and climate highs)
def stage_iem():
    markets = read_csv(os.path.join(DATA, "markets.csv"))
    stations = sorted({m["station"] for m in markets})
    nbm_rows, cli_rows = [], []
    for st in stations:
        for year in range(CAL_FIRST.year, LAST_EVENT.year + 1):
            text = get(IEM + "/cgi-bin/request/mos.py", {
                "station": st, "model": "NBS", "year1": year, "month1": 1, "day1": 1, "hour1": 0,
                "year2": year, "month2": 12, "day2": 31, "hour2": 23}, limiter=IEM_RATE, as_json=False)
            n = 0
            for r in csv.DictReader(io.StringIO(text or "")):
                txn = (r.get("txn") or "").strip()
                if txn in ("", "None", "nan", "M"):
                    continue
                nbm_rows.append({"station": st, "runtime": r.get("runtime"), "ftime": r.get("ftime"),
                                 "txn": txn, "xnd": (r.get("xnd") or "").strip()})
                n += 1
            j = get(IEM + "/json/cli.py", {"station": st, "year": year}, limiter=IEM_RATE)
            for r in (j or {}).get("results") or []:
                cli_rows.append({"station": st, "date": r.get("valid"), "high": r.get("high")})
            print(f"{st} {year}: nbm txn rows {n}", flush=True)
    write_csv(os.path.join(DATA, "nbm_txn.csv.gz"), nbm_rows, ["station", "runtime", "ftime", "txn", "xnd"])
    write_csv(os.path.join(DATA, "cli_high.csv.gz"), cli_rows, ["station", "date", "high"])
    print(f"nbm rows {len(nbm_rows)}, cli rows {len(cli_rows)}")


# ---------------------------------------------------------------- stage: combine shard files
def stage_combine():
    candles, trades, errors, seen = [], [], [], set()
    for name in sorted(os.listdir(RAW)):
        if not name.startswith("quotes_"):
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
                trades += rec["trades"]
    write_csv(os.path.join(DATA, "candles.csv.gz"), candles, CANDLE_FIELDS)
    write_csv(os.path.join(DATA, "trades.csv.gz"), trades, TRADE_FIELDS)
    with open(os.path.join(DATA, "fetch_errors.json"), "w") as f:
        json.dump(errors, f)
    print(f"markets with quotes {len(seen)}, candles {len(candles)}, trades {len(trades)}, errors {len(errors)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["markets", "quotes", "iem", "combine"])
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    if a.stage == "markets":
        stage_markets()
    elif a.stage == "quotes":
        stage_quotes(a.shard, a.nshards, a.workers)
    elif a.stage == "iem":
        stage_iem()
    else:
        stage_combine()


if __name__ == "__main__":
    sys.exit(main())
