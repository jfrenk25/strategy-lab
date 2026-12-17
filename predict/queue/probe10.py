"""Can the live order book and trades of the current KXBTC15M market be read with no key, and how fast? Prints field names, sizes at the best bid, and timings. Places nothing."""
import json, statistics as st, time, requests
K = "https://api.elections.kalshi.com/trade-api/v2"; S = requests.Session()
r = S.get(K + "/markets", params={"series_ticker": "KXBTC15M", "status": "open", "limit": 5}, timeout=30); ms = r.json().get("markets", []); print("open markets", r.status_code, [(m["ticker"], m["open_time"], m["close_time"]) for m in ms])
t = min(ms, key=lambda m: m["close_time"])["ticker"]
r = S.get(f"{K}/markets/{t}/orderbook", timeout=30); print("orderbook without a key:", r.status_code, r.text[:250])
if r.status_code == 200:
    lat, codes, changed, last, sizes = [], {}, 0, None, []
    t0 = time.time()
    for i in range(120):
        a = time.perf_counter(); r = S.get(f"{K}/markets/{t}/orderbook", timeout=10); lat.append(1000 * (time.perf_counter() - a)); codes[r.status_code] = codes.get(r.status_code, 0) + 1
        if r.status_code == 200:
            b = r.json(); b = b.get("orderbook_fp") or b.get("orderbook"); k = [x for x in b if "yes" in x][0]; y = b[k]
            if y: sizes.append(float(y[-1][1]))
            changed += json.dumps(b) != last; last = json.dumps(b)
    el = time.time() - t0; print("120 reads in", round(el, 1), "s; status", codes, "; median ms", round(st.median(lat)), "95th", round(sorted(lat)[113]), "; reads that differ from the one before", changed)
    if sizes: print("contracts waiting at the best YES bid: median", st.median(sizes), "min", min(sizes), "max", max(sizes), "levels", len(y))
r = S.get(K + "/markets/trades", params={"ticker": t, "limit": 5}, timeout=30); print("trades without a key:", r.status_code, "newest", [x["created_time"] for x in r.json().get("trades", [])][:2], "now", time.strftime("%FT%TZ", time.gmtime()))
