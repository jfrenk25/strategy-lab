"""Study 9 downloader and run. Reuses Study 8's tested pieces. Rules: predict/RULES.md (Study 9).
  python run9.py markets | shard --shard I --nshards N | combine"""
import argparse, gzip, hashlib, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); DATA, RAW = os.path.join(HERE, "data"), os.path.join(HERE, "data", "raw")
sys.path[:0] = [os.path.join(HERE, "..", "speed"), os.path.join(HERE, "..", "weather")]
import fetch_weather as fw, sim8, run8  # noqa: E402
COINS = {"BTC": "KXBTC15M", "ETH": "KXETH15M", "SOL": "KXSOL15M", "XRP": "KXXRP15M"}
KEEP = [i for i, t in enumerate(sim8.TESTS) if t[0] == "M3"]

def chosen(coin, ticker):
    h = hashlib.sha256(ticker.encode()).digest()
    return (h[0] % 2 == 1 and h[1] % 2 == 1) if coin == "BTC" else h[0] % 2 == 0

def markets():
    out = []
    for coin, s in COINS.items():
        seen = set()
        for path, src, ex in (("/historical/markets", "historical", {}), ("/markets", "live", {"status": "settled"})):
            for m in fw.paged(path, dict(ex, series_ticker=s, limit=1000), "markets"):
                t = m["ticker"]; day = m["close_time"][:10]
                if t in seen: continue
                seen.add(t); o, c = run8.ts(m["open_time"]), run8.ts(m["close_time"])
                if run8.FIRST <= day <= run8.LAST and day not in run8.SKIP and m.get("result") in ("yes", "no") and c - o == 900 and chosen(coin, t):
                    out.append({"coin": coin, "ticker": t, "date": day, "open_ts": int(o), "result": m["result"], "volume": fw.fp(m, "volume"), "source": src})
        print(coin, sum(r["coin"] == coin for r in out), "markets", flush=True)
    out.sort(key=lambda r: (r["coin"], r["open_ts"])); fw.write_csv(os.path.join(DATA, "markets.csv"), out, list(out[0]))

def raw_set(ms):
    k = lambda m: hashlib.sha256(("raw9" + m["ticker"]).encode()).hexdigest()
    return {m["ticker"] for c in COINS for m in sorted((m for m in ms if m["coin"] == c), key=k)[:6]}

def one(m, raws):
    try:
        tr = run8.kalshi_trades(m); a = [x for x in tr if 0 <= x[0] <= 900]
        rows = sim8.run_market([x[0] for x in a], [x[1] for x in a], [x[2] for x in a], m["result"] == "yes", None, None, None) if a else []
        r = {"ticker": m["ticker"], "n": len(a), "outside": len(tr) - len(a), "contracts": round(sum(x[3] for x in a), 2),
             "rows": [[int(i), int(f), int(c), round(float(p), 4)] for i, _, f, c, p in rows if i in KEEP and f]}
        if m["ticker"] in raws: r["raw"] = [[round(x[0], 6), x[1], int(x[2])] for x in a]
        return r
    except Exception as e: return {"ticker": m["ticker"], "error": repr(e)[:300]}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("stage"); ap.add_argument("--shard", type=int, default=0); ap.add_argument("--nshards", type=int, default=1); a = ap.parse_args()
    if a.stage == "markets": return markets()
    if a.stage == "shard":
        ms = fw.read_csv(os.path.join(DATA, "markets.csv")); raws = raw_set(ms); mine = ms[a.shard::a.nshards]; os.makedirs(RAW, exist_ok=True); t0 = time.time()
        with gzip.open(os.path.join(RAW, f"c_{a.shard:02d}.jsonl.gz"), "wt") as f, ThreadPoolExecutor(6) as ex:
            for i, r in enumerate(ex.map(lambda m: one(m, raws), mine), 1):
                f.write(json.dumps(r) + "\n")
                if i % 200 == 0: print(f"{i}/{len(mine)} {time.time() - t0:.0f}s", flush=True)
        return
    cnt, tot, err, raw = [], [], [], {}
    for n in sorted(os.listdir(RAW)):
        for line in gzip.open(os.path.join(RAW, n), "rt"):
            r = json.loads(line)
            if "error" in r: err.append(r); continue
            cnt.append({k: r[k] for k in ("ticker", "n", "outside", "contracts")})
            tot += [dict(zip(("ticker", "test", "fills", "contracts", "profit"), [r["ticker"], *x])) for x in r["rows"]]
            if "raw" in r: raw[r["ticker"]] = r["raw"]
    for rows, n in ((cnt, "counts"), (tot, "totals")):
        rows.sort(key=lambda x: tuple(x.values())[:2]); fw.write_csv(os.path.join(DATA, n + ".csv.gz"), rows, list(rows[0]))
    with gzip.open(os.path.join(DATA, "raw24.json.gz"), "wt") as f: json.dump(raw, f)
    json.dump(err, open(os.path.join(DATA, "errors.json"), "w")); print("markets", len(cnt), "rows", len(tot), "errors", len(err), "raw", len(raw))
if __name__ == "__main__": main()
