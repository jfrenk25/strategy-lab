"""Download the data for prediction-lab Study 6 (the Weather Edge Finder scanner, rebuilt).

Public, read-only sources. No account or key is needed.
  - NOAA HRRR on AWS Open Data (Google Cloud's copy as a fallback): the 2 m temperature
    field of the runs made 2 to 4 hours before 09:00, 12:00 and 15:00 local, read at the
    grid point nearest each station. Only that one field's bytes are fetched; the .idx
    file next to each GRIB2 file gives its byte range.
  - Iowa State (IEM): station coordinates, and NBM short-range (NBS) runs with their
    3-hourly temperatures and max temperature.
  - Kalshi trade API: the hourly candles that end at 09:00 and 12:00 local on the event
    day, for every market in predict/weather/data/markets.csv.

Stages (each resumes from what is already on disk):
  python predict/weather/fetch_study6.py probe
  python predict/weather/fetch_study6.py coords
  python predict/weather/fetch_study6.py hrrr --month 2025-01 [--workers 8]
  python predict/weather/fetch_study6.py nbm
  python predict/weather/fetch_study6.py candles --shard I --nshards N [--workers W]
  python predict/weather/fetch_study6.py combine

Writes to predict/weather/data/. The rules are in predict/RULES.md (Study 6);
this script only downloads and does not compare any forecast or price with any outcome.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import math
import multiprocessing as mp
import os
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from zoneinfo import ZoneInfo

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_weather as fw  # noqa: E402  (shared helpers; that file is not changed)

DATA, RAW = fw.DATA, fw.RAW
SNAP_HOURS = (9, 12, 15)
RUN_LAG_H = 2                 # primary HRRR run: 2 hours before the snapshot
FALLBACK_H = (3, 4)           # used only where the primary run is missing a needed hour
HRRR_FIRST = dt.date(2024, 10, 1)     # 90-day windows before the first event day (January 1, 2025)
LAST_EVENT = dt.date(2026, 11, 29)
PROBE_DAY = dt.date(2023, 6, 1)       # outside every period the study uses; checks formats only
HRRR_BASES = ("https://noaa-hrrr-bdp-pds.s3.amazonaws.com",
              "https://storage.googleapis.com/high-resolution-rapid-refresh")
NBM_SPANS = ((dt.date(2024, 9, 1), dt.date(2024, 12, 31)),
             (dt.date(2025, 1, 1), dt.date(2025, 12, 31)),
             (dt.date(2026, 1, 1), dt.date(2026, 11, 30)))


# ---------------------------------------------------------------- time helpers
def climate_day_start(day: dt.date, tz: str) -> int:
    """Midnight local standard time on `day`, as a UTC epoch (1:00 a.m. on the clock during DST)."""
    noon = dt.datetime(day.year, day.month, day.day, 12, tzinfo=ZoneInfo(tz))
    std = noon.utcoffset() - (noon.dst() or dt.timedelta(0))
    return int((dt.datetime(day.year, day.month, day.day, tzinfo=dt.timezone.utc) - std).timestamp())


def max_fhour(init: int) -> int:
    """HRRR runs at 00, 06, 12 and 18 UTC go out 48 hours; the others 18."""
    return 48 if (init // 3600) % 6 == 0 else 18


def snapshot_needs(day: dt.date, tz: str, hour: int, back: int):
    """(init epoch, forecast hours) for one snapshot: a run `back` hours before it, every hour
    from the snapshot to the end of the climate day. None if that run can't reach the end."""
    snap = fw.local_ts(day, hour, tz)
    end = climate_day_start(day + dt.timedelta(days=1), tz)
    init = snap - back * 3600
    last = (end - init) // 3600
    if last > max_fhour(init):
        return None
    return init, list(range(back, last + 1))


def stations_tz() -> dict:
    markets = fw.read_csv(os.path.join(DATA, "markets.csv"))
    out = {}
    for m in markets:
        out.setdefault(m["station"], m["tz"])
    return out


# ---------------------------------------------------------------- HTTP (plain, for HRRR)
_SESSION = None


def session():
    global _SESSION
    if _SESSION is None:
        _SESSION = requests.Session()
        _SESSION.headers["User-Agent"] = fw.SESSION.headers["User-Agent"]
    return _SESSION


def http_get(url: str, rng=None, text: bool = False, tries: int = 5):
    headers = {}
    if rng is not None:
        headers["Range"] = f"bytes={rng[0]}-" + ("" if rng[1] is None else str(rng[1]))
    err = ""
    for attempt in range(tries):
        try:
            r = session().get(url, headers=headers, timeout=90)
        except requests.RequestException as e:
            err = str(e)
        else:
            if r.status_code in (200, 206):
                return r.text if text else r.content
            if r.status_code in (403, 404):
                return None
            err = f"HTTP {r.status_code}"
        time.sleep(min(30, 2 ** attempt))
    raise RuntimeError(f"GET failed: {url} :: {err}")


def hrrr_path(init: int, f: int) -> str:
    t = dt.datetime.fromtimestamp(init, dt.timezone.utc)
    return f"/hrrr.{t:%Y%m%d}/conus/hrrr.t{t:%H}z.wrfsfcf{f:02d}.grib2"


def tmp2m_range(idx_text: str, f: int):
    """Byte range of 'TMP:2 m above ground' for forecast hour f, from a GRIB2 .idx file."""
    want = "anl" if f == 0 else f"{f} hour fcst"
    lines = [ln for ln in idx_text.strip().splitlines() if ln.strip()]
    for i, ln in enumerate(lines):
        p = ln.split(":")
        if len(p) >= 6 and p[3] == "TMP" and p[4] == "2 m above ground" and p[5] == want:
            start = int(p[1])
            end = int(lines[i + 1].split(":")[1]) - 1 if i + 1 < len(lines) else None
            return start, end
    return None


# ---------------------------------------------------------------- HRRR worker (one process each)
_COORDS = None
_PTS = None


def _worker_init(coords: dict):
    global _COORDS
    _COORDS = coords


def _points(msg):
    """station -> (i, j, grid lat, grid lon, km away), the grid point nearest the station."""
    global _PTS
    if _PTS is None:
        import numpy as np
        lats, lons = msg.latlons()
        lons = np.where(lons > 180, lons - 360, lons)
        pts = {}
        for st, (la, lo) in _COORDS.items():
            d2 = (lats - la) ** 2 + ((lons - lo) * math.cos(math.radians(la))) ** 2
            i, j = np.unravel_index(int(np.argmin(d2)), d2.shape)
            pts[st] = (int(i), int(j), float(lats[i, j]), float(lons[i, j]), float(math.sqrt(d2[i, j]) * 111.2))
        _PTS = pts
    return _PTS


def fetch_field(task):
    """One (init, f): the 2 m temperature in F at every station's grid point, 'missing', or 'error'."""
    try:
        return _fetch_field(task)
    except Exception as e:  # recorded and retried by the caller
        return {"init": task[0], "f": task[1], "error": repr(e)[:300]}


def _fetch_field(task):
    import pygrib
    init, f = task
    path = hrrr_path(init, f)
    for base in HRRR_BASES:
        idx = http_get(base + path + ".idx", text=True)
        if not idx:
            continue
        rng = tmp2m_range(idx, f)
        if rng is None:
            continue
        data = http_get(base + path, rng=rng)
        if not data:
            continue
        msg = pygrib.fromstring(data)
        anal = int(msg.analDate.replace(tzinfo=dt.timezone.utc).timestamp())
        if msg.shortName != "2t" or anal != init or int(msg.forecastTime) != f:
            raise RuntimeError(f"wrong field {msg.shortName} {msg.analDate} f{msg.forecastTime} for {path}")
        vals = msg.values
        pts = _points(msg)
        return {"init": init, "f": f, "base": base,
                "t": {st: round(float(vals[i, j]) * 9.0 / 5.0 - 459.67, 2) for st, (i, j, *_r) in pts.items()}}
    return {"init": init, "f": f, "missing": True}


# ---------------------------------------------------------------- stage: probe (formats only)
def iem_coords(station: str):
    params = [("station", station[1:]), ("data", "tmpf"), ("year1", PROBE_DAY.year), ("month1", PROBE_DAY.month),
              ("day1", PROBE_DAY.day), ("year2", PROBE_DAY.year), ("month2", PROBE_DAY.month), ("day2", PROBE_DAY.day + 1),
              ("tz", "Etc/UTC"), ("format", "onlycomma"), ("latlon", "yes"), ("elev", "no"), ("missing", "M"),
              ("trace", "T"), ("direct", "no"), ("report_type", "3")]
    for sid in (station[1:], station):
        params[0] = ("station", sid)
        for attempt in range(8):
            fw.IEM_RATE.wait()
            time.sleep(2)
            r = fw.SESSION.get(fw.IEM + "/cgi-bin/request/asos.py", params=params, timeout=120)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(min(60, 5 * 2 ** attempt))
                continue
            r.raise_for_status()
            break
        else:
            raise RuntimeError(f"IEM kept refusing coordinates for {station}")
        rows = list(csv.DictReader(io.StringIO(r.text)))
        if rows and rows[0].get("lat") not in (None, "", "M"):
            return sid, float(rows[0]["lat"]), float(rows[0]["lon"])
    raise RuntimeError(f"no coordinates for {station}")


def stage_probe():
    import numpy as np
    sts = ["KMDW", "KLAX"]
    coords = {}
    for st in sts:
        sid, la, lo = iem_coords(st)
        coords[st] = (la, lo)
        print(f"coords {st} via {sid}: {la:.4f}, {lo:.4f}", flush=True)
    init = int(dt.datetime(PROBE_DAY.year, PROBE_DAY.month, PROBE_DAY.day, 12, tzinfo=dt.timezone.utc).timestamp())
    for base in HRRR_BASES:
        t0 = time.time()
        idx = http_get(base + hrrr_path(init, 2) + ".idx", text=True)
        print(f"{base}: idx {'ok' if idx else 'MISSING'} ({len(idx or '')} chars, {time.time() - t0:.2f}s)", flush=True)
        if idx:
            for ln in idx.splitlines():
                if ":TMP:2 m above ground:" in ln:
                    print("   idx line:", ln)
            rng = tmp2m_range(idx, 2)
            print("   byte range:", rng, "size", (rng[1] - rng[0] + 1) if rng and rng[1] else None)
    _worker_init(coords)
    t0 = time.time()
    res = fetch_field((init, 2))
    print(f"field fetched and decoded in {time.time() - t0:.2f}s from {res.get('base')}", flush=True)
    for st, v in res["t"].items():
        i, j, gla, glo, km = _PTS[st]
        print(f"   {st}: grid ({i},{j}) at {gla:.4f},{glo:.4f}, {km:.2f} km away, 2 m temp {v} F")
    t0 = time.time()
    for f in (3, 4, 5):
        fetch_field((init, f))
    print(f"3 more fields in {time.time() - t0:.2f}s", flush=True)
    print("f18 of a 13 UTC run:", "ok" if not fetch_field((init + 3600, 18)).get("missing") else "MISSING")
    print("f19 of a 13 UTC run (should be missing):", "ok" if not fetch_field((init + 3600, 19)).get("missing") else "MISSING")
    # NBM short-range bulletin columns, on the probe day only
    text = fw.get(fw.IEM + "/cgi-bin/request/mos.py", {
        "station": "KMDW", "model": "NBS", "year1": PROBE_DAY.year, "month1": PROBE_DAY.month, "day1": PROBE_DAY.day,
        "hour1": 0, "year2": PROBE_DAY.year, "month2": PROBE_DAY.month, "day2": PROBE_DAY.day, "hour2": 23},
        limiter=fw.IEM_RATE, as_json=False)
    lines = (text or "").splitlines()
    print("NBS header:", lines[0] if lines else "(empty)")
    rows = list(csv.DictReader(io.StringIO(text or "")))
    print(f"NBS rows {len(rows)}; runtimes {sorted({r.get('runtime') for r in rows})}")
    one = [r for r in rows if r.get("runtime") == (rows[0].get("runtime") if rows else None)]
    for r in one[:12]:
        print("   ", {k: r.get(k) for k in ("runtime", "ftime", "tmp", "txn", "xnd", "tsd")})
    print("probe done", np.__version__)


# ---------------------------------------------------------------- stage: coordinates
def stage_coords():
    out = []
    for st in sorted(stations_tz()):
        sid, la, lo = iem_coords(st)
        out.append({"station": st, "iem_id": sid, "lat": la, "lon": lo})
        print(st, sid, la, lo, flush=True)
    fw.write_csv(os.path.join(DATA, "station_coords.csv"), out, ["station", "iem_id", "lat", "lon"])


def read_coords() -> dict:
    return {r["station"]: (float(r["lat"]), float(r["lon"])) for r in fw.read_csv(os.path.join(DATA, "station_coords.csv"))}


# ---------------------------------------------------------------- stage: HRRR for one month
def month_days(month: str):
    y, m = (int(x) for x in month.split("-"))
    d = dt.date(y, m, 1)
    while d.month == m:
        if HRRR_FIRST <= d <= LAST_EVENT:
            yield d
        d += dt.timedelta(days=1)


def plan(days, stz: dict, back: int, only=None):
    """init -> forecast hours needed by the snapshots (of `only`, if given) with a run `back` hours old."""
    need = defaultdict(set)
    for day in days:
        for tz in sorted(set(stz.values())):
            for h in SNAP_HOURS:
                if only is not None and (day, tz, h) not in only:
                    continue
                p = snapshot_needs(day, tz, h, back)
                if p is not None:
                    need[p[0]].update(p[1])
    return need


def read_done(out_path: str):
    """(init, f) pairs already in the month's file (values or MISSING; ERROR rows are fetched again),
    and those recorded as missing."""
    done, missing = set(), set()
    if os.path.exists(out_path):
        with open(out_path) as f:
            for row in csv.reader(f):
                key = (int(row[1]), int(row[2]))
                if row[0] in ("MISSING", "ERROR"):
                    missing.add(key)
                if row[0] != "ERROR":
                    done.add(key)
    return done, missing


def run_tasks(tasks, coords, workers, out_path):
    """Every station's value for every field (the file keeps all 24 stations, whatever the time zone).
    Fields that fail with an error get one more try at the end; if that fails too, an ERROR row."""
    ctx = mp.get_context("spawn")
    n, nmiss, t0 = 0, 0, time.time()
    with open(out_path, "a", newline="") as f, ProcessPoolExecutor(max_workers=workers, mp_context=ctx,
                                                                   initializer=_worker_init, initargs=(coords,)) as ex:
        w = csv.writer(f)
        for attempt in (1, 2):
            retry = []
            futs = [ex.submit(fetch_field, t) for t in tasks]
            for fu in as_completed(futs):
                res = fu.result()
                n += 1
                if "error" in res:
                    if attempt == 1:
                        retry.append((res["init"], res["f"]))
                    else:
                        w.writerow(["ERROR", res["init"], res["f"], res["error"]])
                        print("  ERROR", res["init"], res["f"], res["error"], flush=True)
                elif res.get("missing"):
                    nmiss += 1
                    w.writerow(["MISSING", res["init"], res["f"], ""])
                else:
                    for st, v in sorted(res["t"].items()):
                        w.writerow([st, res["init"], res["f"], v])
                if n % 250 == 0:
                    f.flush()
                    print(f"  {n}/{len(tasks)} fields in {time.time() - t0:.0f}s", flush=True)
            if not retry:
                break
            print(f"  {len(retry)} fields failed with an error; trying them once more", flush=True)
            time.sleep(30)
            tasks = retry
    print(f"  {n} fields in {time.time() - t0:.0f}s, {nmiss} missing", flush=True)


def stage_hrrr(month: str, workers: int):
    stz = stations_tz()
    coords = read_coords()
    days = list(month_days(month))
    os.makedirs(RAW, exist_ok=True)
    out_path = os.path.join(RAW, f"hrrr_{month}.csv")
    done, _ = read_done(out_path)
    need = plan(days, stz, RUN_LAG_H)
    tasks = sorted((i, fh) for i, fs in need.items() for fh in fs if (i, fh) not in done)
    print(f"{month}: {len(days)} days, {len(need)} primary runs, {len(tasks)} fields to fetch", flush=True)
    run_tasks(tasks, coords, workers, out_path)
    # fallbacks: runs 3 and 4 hours old, only for snapshots whose primary run is missing a needed hour
    done, missing = read_done(out_path)
    short = set()
    for day in days:
        for tz in sorted(set(stz.values())):
            for h in SNAP_HOURS:
                p = snapshot_needs(day, tz, h, RUN_LAG_H)
                if p is not None and any((p[0], fh) in missing for fh in p[1]):
                    short.add((day, tz, h))
    if short:
        fb = defaultdict(set)
        for back in FALLBACK_H:
            for i, fs in plan(days, stz, back, only=short).items():
                fb[i] |= fs
        tasks = sorted((i, fh) for i, fs in fb.items() for fh in fs if (i, fh) not in done)
        print(f"{month}: {len(short)} snapshots short of a primary hour; {len(tasks)} fallback fields to fetch", flush=True)
        run_tasks(tasks, coords, workers, out_path)


# ---------------------------------------------------------------- stage: NBM temperatures
def stage_nbm():
    rows = []
    for st in sorted(stations_tz()):
        for d1, d2 in NBM_SPANS:
            text = fw.get(fw.IEM + "/cgi-bin/request/mos.py", {
                "station": st, "model": "NBS", "year1": d1.year, "month1": d1.month, "day1": d1.day, "hour1": 0,
                "year2": d2.year, "month2": d2.month, "day2": d2.day, "hour2": 23}, limiter=fw.IEM_RATE, as_json=False)
            n = 0
            for r in csv.DictReader(io.StringIO(text or "")):
                tmp = (r.get("tmp") or "").strip()
                txn = (r.get("txn") or "").strip()
                tmp = "" if tmp in ("None", "nan", "M") else tmp
                txn = "" if txn in ("None", "nan", "M") else txn
                if tmp == "" and txn == "":
                    continue
                rows.append({"station": st, "runtime": r.get("runtime"), "ftime": r.get("ftime"), "tmp": tmp, "txn": txn})
                n += 1
            print(f"{st} {d1}..{d2}: {n} rows", flush=True)
            if n == 0:
                raise RuntimeError(f"no NBS rows for {st} {d1}..{d2}")
    fw.write_csv(os.path.join(DATA, "nbm_tmp.csv.gz"), rows, ["station", "runtime", "ftime", "tmp", "txn"])
    print(f"nbm rows {len(rows)}")


# ---------------------------------------------------------------- stage: 09:00 and 12:00 candles
def fetch_candles(m: dict):
    day = dt.date.fromisoformat(m["event_date"])
    s9, s12 = fw.local_ts(day, 9, m["tz"]), fw.local_ts(day, 12, m["tz"])
    paths = [f"/historical/markets/{m['ticker']}/candlesticks", f"/series/{m['series']}/markets/{m['ticker']}/candlesticks"]
    if m["source"] != "historical":
        paths.reverse()
    for path in paths:          # the market's recorded source first; the archive may have moved since
        cj = fw.get(fw.KALSHI + path, {"start_ts": s9, "end_ts": s12, "period_interval": 60})
        cs = (cj or {}).get("candlesticks") or []
        if cs:
            return [fw.candle_row(m["ticker"], c) for c in cs if c.get("end_period_ts") in (s9, s12)]
    return []


def stage_candles(shard: int, nshards: int, workers: int):
    markets = fw.read_csv(os.path.join(DATA, "markets.csv"))
    mine = [m for i, m in enumerate(sorted(markets, key=lambda r: r["ticker"])) if i % nshards == shard]
    out = os.path.join(RAW, f"c0912_{shard:02d}_of_{nshards:02d}.jsonl")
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
        futs = {ex.submit(fetch_candles, m): m for m in todo}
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


# ---------------------------------------------------------------- stage: combine
def stage_combine():
    candles, errors, seen = [], [], set()
    for name in sorted(os.listdir(RAW)):
        if not name.startswith("c0912_"):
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
    fw.write_csv(os.path.join(DATA, "candles0912.csv.gz"), candles, fw.CANDLE_FIELDS)
    with open(os.path.join(DATA, "fetch_errors_6.json"), "w") as f:
        json.dump(errors, f)
    # HRRR: one file per month, streamed into one gzip file, sorted within each month
    import gzip
    n, missing = 0, set()
    with gzip.open(os.path.join(DATA, "hrrr_t2m.csv.gz"), "wt", newline="") as out:
        w = csv.writer(out)
        w.writerow(["station", "init", "f", "t2m_f"])
        for name in sorted(os.listdir(RAW)):
            if not (name.startswith("hrrr_") and name.endswith(".csv")):
                continue
            rows = {}
            with open(os.path.join(RAW, name)) as f:
                for row in csv.reader(f):
                    if row[0] in ("MISSING", "ERROR"):
                        missing.add((int(row[1]), int(row[2])))
                    else:
                        rows[(row[0], int(row[1]), int(row[2]))] = row[3]
            for k in sorted(rows):
                w.writerow([k[0], k[1], k[2], rows[k]])
            n += len(rows)
            print(f"{name}: {len(rows)} values", flush=True)
    with open(os.path.join(DATA, "hrrr_missing.json"), "w") as f:
        json.dump(sorted(missing), f)
    print(f"markets with a candle request {len(seen)}, candles {len(candles)}, errors {len(errors)}; "
          f"HRRR values {n}, missing fields {len(missing)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["probe", "coords", "hrrr", "nbm", "candles", "combine"])
    ap.add_argument("--month")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    if a.stage == "probe":
        stage_probe()
    elif a.stage == "coords":
        stage_coords()
    elif a.stage == "hrrr":
        stage_hrrr(a.month, a.workers)
    elif a.stage == "nbm":
        stage_nbm()
    elif a.stage == "candles":
        stage_candles(a.shard, a.nshards, a.workers)
    else:
        stage_combine()


if __name__ == "__main__":
    sys.exit(main())
