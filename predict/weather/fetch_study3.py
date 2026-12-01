"""Download the data for prediction-lab Study 3 (afternoon airport readings vs price).

Public, read-only sources. No account or key is needed.
  - Kalshi trade API: the hourly candle that ends at 15:00 local on the event day,
    for every market in predict/weather/data/markets.csv (the Study 2 market list).
  - Iowa State (IEM): routine and special METAR reports for the 24 stations,
    January 2024 to November 2026, reduced to the temperature in each report's T-group.

Stages (each resumes from what is already on disk):
  python predict/weather/fetch_study3.py candles15 [--shard I --nshards N --workers W]
  python predict/weather/fetch_study3.py asos
  python predict/weather/fetch_study3.py combine

Writes to predict/weather/data/. The rules are in predict/RULES.md (Study 3);
this script only downloads and does not compare any price with any outcome.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_weather as fw  # noqa: E402  (shared helpers; that file is not changed)

DATA, RAW = fw.DATA, fw.RAW
SNAP_HOUR = 15
ASOS_FIRST = dt.date(2024, 1, 1)
ASOS_LAST = dt.date(2026, 11, 30)     # through the last event day (Nov 29) in UTC terms
PROBE_DAY = dt.date(2023, 6, 1)       # outside every period the study uses; checks the format only
T_GROUP = re.compile(r"(?:^|\s)T([01])(\d{3})(?:[01]\d{3})?(?=\s|=|$)")


# ---------------------------------------------------------------- T-group
def t_group_c10(metar: str):
    """Temperature in tenths of a degree C from the remarks T-group, or None."""
    if not metar:
        return None
    rmk = metar.split(" RMK ", 1)
    if len(rmk) < 2:
        return None
    m = T_GROUP.search(rmk[1])
    if not m:
        return None
    v = int(m.group(2))
    return -v if m.group(1) == "1" else v


def c10_to_f(c10: int) -> int:
    """Tenths of a degree C to whole degrees F, ties rounded up (exact integer arithmetic)."""
    return (c10 * 18 + 3200 + 50) // 100


# ---------------------------------------------------------------- stage: 15:00 candles
def fetch_candle15(m: dict):
    day = dt.date.fromisoformat(m["event_date"])
    snap = fw.local_ts(day, SNAP_HOUR, m["tz"])
    if m["source"] == "historical":
        path = f"/historical/markets/{m['ticker']}/candlesticks"
    else:
        path = f"/series/{m['series']}/markets/{m['ticker']}/candlesticks"
    cj = fw.get(fw.KALSHI + path, {"start_ts": snap - 3600, "end_ts": snap, "period_interval": 60})
    return [fw.candle_row(m["ticker"], c) for c in (cj or {}).get("candlesticks") or []]


def stage_candles15(shard: int, nshards: int, workers: int):
    markets = fw.read_csv(os.path.join(DATA, "markets.csv"))
    mine = [m for i, m in enumerate(sorted(markets, key=lambda r: r["ticker"])) if i % nshards == shard]
    out = os.path.join(RAW, f"c15_{shard:02d}_of_{nshards:02d}.jsonl")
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
        futs = {ex.submit(fetch_candle15, m): m for m in todo}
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


# ---------------------------------------------------------------- stage: METAR temperatures
def iem_asos(station_id: str, d1: dt.date, d2: dt.date) -> str:
    params = [("station", station_id), ("data", "tmpf"), ("data", "metar"),
              ("year1", d1.year), ("month1", d1.month), ("day1", d1.day),
              ("year2", d2.year), ("month2", d2.month), ("day2", d2.day),
              ("tz", "Etc/UTC"), ("format", "onlycomma"), ("latlon", "no"), ("elev", "no"),
              ("missing", "M"), ("trace", "T"), ("direct", "no"), ("report_type", "3"), ("report_type", "4")]
    err = ""
    for attempt in range(6):
        fw.IEM_RATE.wait()
        try:
            r = fw.SESSION.get(fw.IEM + "/cgi-bin/request/asos.py", params=params, timeout=300)
        except requests.RequestException as e:
            err = str(e)
        else:
            if r.status_code == 200:
                return r.text
            err = f"HTTP {r.status_code} {r.text[:200]}"
            if 400 <= r.status_code < 500 and r.status_code != 429:
                raise RuntimeError(f"{err} :: {station_id} {d1} {d2}")
        time.sleep(min(60, 5 * 2 ** attempt))
    raise RuntimeError(f"IEM asos failed: {station_id} {d1} {d2} :: {err}")


def parse_asos(text: str, station: str):
    rows = []
    rd = csv.DictReader(io.StringIO(text))
    if not rd.fieldnames or not {"station", "valid", "metar"} <= set(rd.fieldnames):
        raise RuntimeError(f"unexpected IEM header {rd.fieldnames} :: {text[:200]}")
    for r in rd:
        metar = (r.get("metar") or "").strip()
        c10 = t_group_c10(metar)
        rows.append({"station": station, "valid": r["valid"], "tmpf": (r.get("tmpf") or "").strip(),
                     "tc10": "" if c10 is None else c10, "speci": int(metar.startswith("SPECI") or " SPECI " in f" {metar} ")})
    return rows


def stage_asos():
    markets = fw.read_csv(os.path.join(DATA, "markets.csv"))
    stations = sorted({m["station"] for m in markets})
    # the format check, on a day the study never uses
    probe = iem_asos(stations[0][1:], PROBE_DAY, PROBE_DAY + dt.timedelta(days=1))
    lines = probe.splitlines()
    print("probe header:", lines[0] if lines else "(empty)")
    print("probe first row:", lines[1][:160] if len(lines) > 1 else "(none)")
    pr = parse_asos(probe, stations[0])
    print(f"probe rows {len(pr)}, with T-group {sum(1 for r in pr if r['tc10'] != '')}", flush=True)
    out, ids = [], {}
    for st in stations:
        total = 0
        for year in range(ASOS_FIRST.year, ASOS_LAST.year + 1):
            d1 = max(ASOS_FIRST, dt.date(year, 1, 1))
            d2 = min(ASOS_LAST + dt.timedelta(days=1), dt.date(year + 1, 1, 1))
            sid = ids.get(st, st[1:])
            rows = parse_asos(iem_asos(sid, d1, d2), st)
            if not rows and st not in ids:          # try the 4-letter id once
                rows = parse_asos(iem_asos(st, d1, d2), st)
                if rows:
                    ids[st] = st
            ids.setdefault(st, sid)
            out += rows
            total += len(rows)
            print(f"{st} {year}: {len(rows)} reports ({sum(1 for r in rows if r['tc10'] != '')} with T-group) via id {ids[st]}", flush=True)
        if total == 0:
            raise RuntimeError(f"no reports for {st}")
    seen, uniq = set(), []
    for r in out:
        k = (r["station"], r["valid"], r["tc10"], r["tmpf"])
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    fw.write_csv(os.path.join(DATA, "asos_temps.csv.gz"), uniq, ["station", "valid", "tmpf", "tc10", "speci"])
    print(f"reports kept {len(uniq)}")


# ---------------------------------------------------------------- stage: combine
def stage_combine():
    candles, errors, seen = [], [], set()
    for name in sorted(os.listdir(RAW)):
        if not name.startswith("c15_"):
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
    fw.write_csv(os.path.join(DATA, "candles15.csv.gz"), candles, fw.CANDLE_FIELDS)
    with open(os.path.join(DATA, "fetch_errors_15.json"), "w") as f:
        json.dump(errors, f)
    print(f"markets with a candle request {len(seen)}, candles {len(candles)}, errors {len(errors)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["candles15", "asos", "combine"])
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    if a.stage == "candles15":
        stage_candles15(a.shard, a.nshards, a.workers)
    elif a.stage == "asos":
        stage_asos()
    else:
        stage_combine()


if __name__ == "__main__":
    sys.exit(main())
