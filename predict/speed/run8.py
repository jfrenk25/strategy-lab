"""Study 8 downloader and run. Public sources, no keys: Kalshi's trade API and Binance's public data files.
  python run8.py trial                          two excluded days, prints counts only
  python run8.py markets
  python run8.py shard --shard I --nshards N    downloads, then applies the rules once to each market
  python run8.py combine
Rules: predict/RULES.md (Study 8)."""
from __future__ import annotations
import argparse, csv, datetime as dt, gzip, hashlib, io, json, os, sys, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
DATA, RAW = os.path.join(HERE, "data"), os.path.join(HERE, "data", "raw")
sys.path[:0] = [HERE, os.path.join(HERE, "..", "weather")]
import fetch_weather as fw  # noqa: E402
import sim8  # noqa: E402

SERIES, FIRST, LAST = "KXBTC15M", "2026-01-01", "2026-12-15"
SKIP = {"2026-03-01", "2026-10-01"}
BIN = "https://data.binance.vision/data/spot/daily/aggTrades/BTCUSDT/BTCUSDT-aggTrades-{}.zip"
DS = 864000


def ts(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
def p4(v): return int(round(float(v) * 10000))
def group(t):
    h = hashlib.sha256(t.encode()).digest()
    return "study7" if h[0] % 2 == 0 else ("study8" if h[1] % 2 == 0 else "reserve")


def list_markets(keep_day, want=("study8",)):
    rows, seen = [], set()
    for path, src, ex in (("/historical/markets", "historical", {}), ("/markets", "live", {"status": "settled"})):
        for m in fw.paged(path, dict(ex, series_ticker=SERIES, limit=1000), "markets"):
            if m["ticker"] in seen: continue
            seen.add(m["ticker"])
            day = m["close_time"][:10]; o, c = ts(m["open_time"]), ts(m["close_time"])
            if keep_day(day) and m.get("result") in ("yes", "no") and c - o == 900 and group(m["ticker"]) in want:
                rows.append({"ticker": m["ticker"], "date": day, "open_ts": int(o), "result": m["result"], "volume": fw.fp(m, "volume"), "source": src})
    return sorted(rows, key=lambda r: (r["open_ts"], r["ticker"]))


def kalshi_trades(m):
    path = "/historical/trades" if m["source"] == "historical" else "/markets/trades"
    out, ids = [], set(); o = int(m["open_ts"])
    for x in fw.paged(path, {"ticker": m["ticker"], "limit": 1000}, "trades"):
        if x["trade_id"] in ids or x.get("is_block_trade"): continue
        ids.add(x["trade_id"])
        out.append((ts(x["created_time"]) - o, p4(fw.dollars(x, "yes_price")), (x.get("taker_outcome_side") or x.get("taker_side")) == "no", fw.fp(x, "count")))
    out.sort(key=lambda r: r[0])
    return out


def binance_day(day):
    """Last price (NaN where no trade), taker buy volume and taker sell volume in each tenth of a second of a UTC day."""
    for k in range(5):
        try:
            r = fw.SESSION.get(BIN.format(day), timeout=300)
            if r.status_code == 200: break
            err = r.status_code
        except Exception as e: err = e
        time.sleep(5 * (k + 1))
    else: raise RuntimeError(f"Binance {day}: {err}")
    z = zipfile.ZipFile(io.BytesIO(r.content))
    d = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[1, 2, 5, 6], names=list("ipqflTmb"), low_memory=False)
    if not str(d.iloc[0, 0]).replace(".", "").isdigit(): d = d.iloc[1:]
    d = d.astype({"p": float, "q": float, "T": np.int64})
    sc = 1e6 if d["T"].iloc[0] > 1e14 else 1e3
    base = int(dt.datetime.fromisoformat(day + "T00:00:00+00:00").timestamp() * sc)
    i = ((d["T"].to_numpy() - base) // int(sc / 10)).astype(np.int64)
    ok = (i >= 0) & (i < DS); i = i[ok]; p = d["p"].to_numpy()[ok]; q = d["q"].to_numpy()[ok]
    maker_buy = d["m"].astype(str).str.lower().eq("true").to_numpy()[ok]
    px = np.full(DS, np.nan); px[i] = p                      # files are in time order, so the last trade wins
    return px, np.bincount(i[~maker_buy], q[~maker_buy], DS), np.bincount(i[maker_buy], q[maker_buy], DS)


class Bitcoin:
    def __init__(self): self.c = {}
    def window(self, open_ts):
        a, b = open_ts * 10 - sim8.PRE, open_ts * 10 + 9000
        parts = []
        for dn in range(a // DS, (b - 1) // DS + 1):
            if dn not in self.c:
                self.c = {k: v for k, v in self.c.items() if k >= dn - 1}
                self.c[dn] = binance_day((dt.date(1970, 1, 1) + dt.timedelta(days=dn)).isoformat())
            lo, hi = max(a, dn * DS) - dn * DS, min(b, (dn + 1) * DS) - dn * DS
            parts.append([v[lo:hi] for v in self.c[dn]])
        px, bv, sv = (np.concatenate([p[k] for p in parts]) for k in range(3))
        empty = float(np.isnan(px).mean())
        px = pd.Series(px).ffill().bfill().to_numpy()
        return px, bv, sv, empty


def do(markets, workers, raws=(), quiet=False):
    btc = Bitcoin(); t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        q = []; it = iter(markets)
        for m in it:
            q.append((m, ex.submit(kalshi_trades, m)))
            if len(q) < workers * 3: continue
            yield from _one(q.pop(0), btc, raws)
        while q: yield from _one(q.pop(0), btc, raws)


def _one(item, btc, raws):
    m, fu = item
    try:
        tr = fu.result()
        px, bv, sv, empty = btc.window(int(m["open_ts"]))
        inside = [x for x in tr if 0 <= x[0] <= 900]
        rows = sim8.run_market([x[0] for x in inside], [x[1] for x in inside], [x[2] for x in inside], m["result"] == "yes", px, bv, sv)
        rec = {"ticker": m["ticker"], "n": len(inside), "outside": len(tr) - len(inside), "contracts": round(sum(x[3] for x in inside), 2), "empty": round(empty, 4),
               "lead": int((np.mean(px[sim8.PRE + 8400:]) >= np.mean(px[sim8.PRE - 600:sim8.PRE])) == (m["result"] == "yes")),
               "rows": [[int(a), int(b), int(c), int(d), round(float(e), 4)] for a, b, c, d, e in rows if b or c]}
        if m["ticker"] in raws:
            rec["raw"] = [[round(x[0], 6), x[1], int(x[2])] for x in inside]; rec["btc"] = [px.tolist(), bv.tolist(), sv.tolist()]
    except Exception as e:
        rec = {"ticker": m["ticker"], "error": repr(e)[:300]}
    yield rec


def raw_set(ms): return {m["ticker"] for m in sorted(ms, key=lambda m: hashlib.sha256(("raw8" + m["ticker"]).encode()).hexdigest())[:24]}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("stage"); ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1); ap.add_argument("--workers", type=int, default=5); a = ap.parse_args()
    if a.stage == "trial":
        ms = list_markets(lambda d: d in SKIP, ("study7", "study8", "reserve"))
        print("markets on the two excluded days:", len(ms)); t0 = time.time()
        for r in do(ms[::16], a.workers):
            print(r["ticker"], r.get("error") or {k: r[k] for k in ("n", "outside", "empty")},
                  {"/".join(map(str, sim8.TESTS[x[0]])): x[1:3] for x in r.get("rows", []) if sim8.TESTS[x[0]][1] == 0.25}, f"{time.time() - t0:.0f}s", flush=True)
    elif a.stage == "markets":
        ms = list_markets(lambda d: FIRST <= d <= LAST and d not in SKIP)
        fw.write_csv(os.path.join(DATA, "markets.csv"), ms, list(ms[0])); print(len(ms), "markets", len({m["date"] for m in ms}), "days")
    elif a.stage == "shard":
        ms = fw.read_csv(os.path.join(DATA, "markets.csv")); raws = raw_set(ms)
        days = sorted({m["date"] for m in ms}); mine = set(days[a.shard::a.nshards]); ms = [m for m in ms if m["date"] in mine]
        os.makedirs(RAW, exist_ok=True); t0 = time.time()
        with gzip.open(os.path.join(RAW, f"s_{a.shard:02d}.jsonl.gz"), "wt") as f:
            for i, r in enumerate(do(ms, a.workers, raws), 1):
                f.write(json.dumps(r) + "\n")
                if i % 50 == 0: print(f"{i}/{len(ms)} {time.time() - t0:.0f}s", flush=True)
    else:
        cnt, res, err = [], [], []
        for name in sorted(os.listdir(RAW)):
            for line in gzip.open(os.path.join(RAW, name), "rt"):
                r = json.loads(line)
                if "error" in r: err.append(r); continue
                cnt.append({k: r[k] for k in ("ticker", "n", "outside", "contracts", "empty", "lead")})
                res += [dict(zip(("ticker", "test", "orders", "fills", "contracts", "profit"), [r["ticker"], *x])) for x in r["rows"]]
                if "raw" in r:
                    os.makedirs(os.path.join(DATA, "raw24"), exist_ok=True)
                    with gzip.open(os.path.join(DATA, "raw24", r["ticker"] + ".json.gz"), "wt") as g: json.dump({"trades": r["raw"], "btc": r["btc"]}, g)
        for rows, n in ((cnt, "counts"), (res, "totals")):
            rows.sort(key=lambda x: tuple(x.values())[:2]); fw.write_csv(os.path.join(DATA, n + ".csv.gz"), rows, list(rows[0]))
        json.dump(err, open(os.path.join(DATA, "errors.json"), "w")); print("markets", len(cnt), "rows", len(res), "errors", len(err))


if __name__ == "__main__": main()
