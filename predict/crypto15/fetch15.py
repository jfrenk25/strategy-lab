"""Download the data for prediction-lab Study 7 (resting orders, Kalshi 15-minute bitcoin).

Public, read-only Kalshi API, no key. Trades are reduced market by market while downloading, because
the raw trades run to hundreds of millions of rows. Raw trades are kept for 30 markets as a check.
This script never compares a price with an outcome.  Rules: predict/RULES.md (Study 7).

  python predict/crypto15/fetch15.py markets
  python predict/crypto15/fetch15.py trades --shard I --nshards N
  python predict/crypto15/fetch15.py combine
"""
from __future__ import annotations

import argparse, csv, datetime as dt, gzip, hashlib, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, RAW = os.path.join(HERE, "data"), os.path.join(HERE, "data", "raw")
sys.path.insert(0, os.path.join(HERE, "..", "weather"))

SERIES = "KXBTC15M"
FIRST, LAST = "2026-01-01", "2026-12-15"
SKIP_DAYS = {"2026-03-01", "2026-10-01"}
N_RAW = 30
BAND = 500                       # 5 cents, in 1/100 of a cent
M_FIELDS = ["ticker", "date", "open_ts", "close_ts", "result", "volume", "source"]


def ts(s: str) -> float:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def p4(v) -> int:
    """'0.4200' dollars -> 4200 (hundredths of a cent)."""
    return int(round(float(v) * 10000))


def half(ticker: str) -> bool:
    return hashlib.sha256(ticker.encode()).digest()[0] % 2 == 0


def reduce_trades(trades: list, open_ts: int, close_ts: int) -> dict:
    """trades: (time, yes_price4, no_price4, contracts, taker_side, is_block)."""
    cells, lows = {}, {}
    n = outside = blocks = bad = 0
    total = 0.0
    for t, yp, np_, c, taker, blk in trades:
        if blk:
            blocks += 1
            continue
        if not (open_ts <= t <= close_ts):
            outside += 1
            continue
        if taker not in ("yes", "no") or yp + np_ != 10000:
            bad += 1
            continue
        n += 1
        total += c
        side, price = ("no", np_) if taker == "yes" else ("yes", yp)     # what the resting order bought
        off = t - open_ts
        block = min(2, int(off // 300))
        key = (block, side, price // BAND)
        a = cells.setdefault(key, [0, 0.0, 0.0])
        a[0] += 1
        a[1] += c
        a[2] += c * price / 10000
        k = int(off // 60)                                              # decision minute this trade follows
        if 1 <= k <= 13 and off >= 60 * k + 1:
            lows[(k, side)] = min(price, lows.get((k, side), 10 ** 9))
    return {"n": n, "contracts": round(total, 2), "outside": outside, "blocks": blocks, "bad": bad,
            "cells": [[*k, v[0], round(v[1], 2), round(v[2], 6)] for k, v in sorted(cells.items())],
            "lows": [[*k, v] for k, v in sorted(lows.items())]}


def stage_markets():
    import fetch_weather as fw
    rows, seen, drop = [], set(), {"not in period": 0, "no result": 0, "not 15 minutes": 0, "other half": 0}
    for path, source, extra in (("/historical/markets", "historical", {}), ("/markets", "live", {"status": "settled"})):
        for m in fw.paged(path, dict(extra, series_ticker=SERIES, limit=1000), "markets"):
            if m["ticker"] in seen:
                continue
            seen.add(m["ticker"])
            day = m["close_time"][:10]
            o, c = ts(m["open_time"]), ts(m["close_time"])
            if not (FIRST <= day <= LAST) or day in SKIP_DAYS:
                drop["not in period"] += 1
            elif m.get("result") not in ("yes", "no"):
                drop["no result"] += 1
            elif c - o != 900:
                drop["not 15 minutes"] += 1
            elif not half(m["ticker"]):
                drop["other half"] += 1
            else:
                rows.append({"ticker": m["ticker"], "date": day, "open_ts": int(o), "close_ts": int(c),
                             "result": m["result"], "volume": fw.fp(m, "volume"), "source": source})
    rows.sort(key=lambda r: (r["close_ts"], r["ticker"]))
    fw.write_csv(os.path.join(DATA, "markets.csv"), rows, M_FIELDS)
    print("listed", len(seen), "kept", len(rows), "dropped", drop, "days", len({r["date"] for r in rows}))


def raw_set(markets):
    return {m["ticker"] for m in sorted(markets, key=lambda m: hashlib.sha256(("raw" + m["ticker"]).encode()).hexdigest())[:N_RAW]}


def fetch_one(m, keep_raw):
    import fetch_weather as fw
    t, o, c = m["ticker"], int(m["open_ts"]), int(m["close_ts"])
    hist = m["source"] == "historical"
    cp = f"/historical/markets/{t}/candlesticks" if hist else f"/series/{SERIES}/markets/{t}/candlesticks"
    j = fw.get(fw.KALSHI + cp, {"start_ts": o, "end_ts": c, "period_interval": 1}) or {}
    candles = []
    for x in j.get("candlesticks") or []:
        b, a = fw.dollars(x.get("yes_bid") or {}, "close"), fw.dollars(x.get("yes_ask") or {}, "close")
        candles.append([x["end_period_ts"] - o, None if b is None else p4(b), None if a is None else p4(a)])
    tr, ids = [], set()
    for x in fw.paged("/historical/trades" if hist else "/markets/trades", {"ticker": t, "limit": 1000}, "trades"):
        if x["trade_id"] in ids:
            continue
        ids.add(x["trade_id"])
        tr.append((ts(x["created_time"]), p4(fw.dollars(x, "yes_price")), p4(fw.dollars(x, "no_price")), fw.fp(x, "count"),
                   x.get("taker_outcome_side") or x.get("taker_side"), bool(x.get("is_block_trade"))))
    rec = {"ticker": t, "candles": candles, **reduce_trades(tr, o, c)}
    if keep_raw:
        rec["raw"] = tr
    return rec


def stage_trades(shard, nshards, workers):
    import fetch_weather as fw
    markets = fw.read_csv(os.path.join(DATA, "markets.csv"))
    raws = raw_set(markets)
    mine = markets[shard::nshards]
    os.makedirs(RAW, exist_ok=True)
    t0 = time.time()
    with gzip.open(os.path.join(RAW, f"t_{shard:02d}.jsonl.gz"), "wt") as f, ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(fetch_one, m, m["ticker"] in raws): m["ticker"] for m in mine}
        for i, fu in enumerate(as_completed(futs), 1):
            try:
                rec = fu.result()
            except Exception as e:
                rec = {"ticker": futs[fu], "error": str(e)[:300]}
            f.write(json.dumps(rec) + "\n")
            if i % 100 == 0:
                print(f"{i}/{len(mine)} {time.time() - t0:.0f}s", flush=True)


def stage_combine():
    import fetch_weather as fw
    cnt, cells, lows, candles, raw, errors = [], [], [], [], [], []
    for name in sorted(os.listdir(RAW)):
        with gzip.open(os.path.join(RAW, name), "rt") as f:
            for line in f:
                r = json.loads(line)
                t = r["ticker"]
                if "error" in r:
                    errors.append(r)
                    continue
                cnt.append({"ticker": t, **{k: r[k] for k in ("n", "contracts", "outside", "blocks", "bad")}})
                cells += [dict(zip(("ticker", "block", "side", "band", "trades", "contracts", "cost"), [t, *x])) for x in r["cells"]]
                lows += [dict(zip(("ticker", "k", "side", "low"), [t, *x])) for x in r["lows"]]
                candles += [dict(zip(("ticker", "off", "bid", "ask"), [t, *x])) for x in r["candles"]]
                raw += [dict(zip(("ticker", "t", "yes", "no", "contracts", "taker", "block_trade"), [t, *x])) for x in r.get("raw", [])]
    for rows, name, key in ((cnt, "counts", ("ticker",)), (cells, "cells", ("ticker", "block", "side", "band")),
                            (lows, "lows", ("ticker", "k", "side")), (candles, "candles", ("ticker", "off")), (raw, "raw30", ("ticker", "t"))):
        rows.sort(key=lambda r: tuple(r[k] for k in key))
        fw.write_csv(os.path.join(DATA, name + ".csv.gz"), rows, list(rows[0]) if rows else list(key))
        print(name, len(rows))
    json.dump(errors, open(os.path.join(DATA, "fetch_errors.json"), "w"))
    print("errors", len(errors))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["markets", "trades", "combine"])
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    {"markets": stage_markets, "combine": stage_combine, "trades": lambda: stage_trades(a.shard, a.nshards, a.workers)}[a.stage]()
