"""Connection test. Checks the key works and can only read, then listens to the live order book for 45 seconds. Places nothing.
The log is public, so no key ID, balance or account detail is printed."""
import asyncio, collections, json, statistics as st, time
import requests, websockets
import kalshi_auth as ka
B = "https://external-api.kalshi.com"; kid, key = ka.load(); print("key file reads fine, type", type(key).__name__)
import re
u = bool(re.fullmatch(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", kid)); print("Key ID has the usual shape:", u, "" if u else {"length": len(kid), "looks like a key block": "BEGIN" in kid, "spaces or quotes": bool(re.search(r"[\\s\"']", kid)), "dashes": kid.count("-")})
if not u: raise SystemExit("KALSHI_KEY_ID is not a Key ID. Nothing was sent.")
for h in (B,):
    q = "/trade-api/v2/portfolio/balance"; x = requests.get(h + q, headers=ka.headers(kid, key, q), timeout=30); print("second check:", x.status_code, "ok" if x.ok else x.text[:160])
p = "/trade-api/v2/api_keys"; r = requests.get(B + p, headers=ka.headers(kid, key, p), timeout=30); print("signed request:", r.status_code, "" if r.ok else r.text[:200])
if not r.ok: raise SystemExit("the key was not accepted")
mine = [k for k in r.json()["api_keys"] if k["api_key_id"] == kid]; sc = mine[0]["scopes"] if mine else None
print("permissions on this key:", sc); bad = sc is None or any(s.startswith("write") for s in sc); print("READ-ONLY" if not bad else "STOP: this key can do more than read")
if bad: raise SystemExit(1)
t = min(requests.get(B + "/trade-api/v2/markets", params={"series_ticker": "KXBTC15M", "status": "open", "limit": 5}, timeout=30).json()["markets"], key=lambda m: m["close_time"])["ticker"]
async def go():
    w = "/trade-api/ws/v2"; n = collections.Counter(); ex = {}; lag = []; seqs = collections.defaultdict(list)
    async with websockets.connect("wss://external-api-ws.kalshi.com" + w, additional_headers=ka.headers(kid, key, w), max_size=None) as ws:
        await ws.send(json.dumps({"id": 1, "cmd": "subscribe", "params": {"channels": ["orderbook_delta", "trade"], "market_tickers": [t]}})); end = time.time() + 45
        while time.time() < end:
            try: m = json.loads(await asyncio.wait_for(ws.recv(), 5))
            except asyncio.TimeoutError: continue
            k = m.get("type"); n[k] += 1
            if "seq" in m: seqs[m["sid"]].append(m["seq"])
            if k == "orderbook_delta" and m["msg"].get("ts_ms"): lag.append(time.time() * 1000 - m["msg"]["ts_ms"])
            if k not in ex: ex[k] = json.dumps(m)[:420]
    print("market", t, "messages in 45 s:", dict(n)); print("feed delay ms: median", lag and round(st.median(lag), 1), "95th", lag and round(sorted(lag)[int(.95 * len(lag))], 1)); print("missed messages:", sum(b - a != 1 for v in seqs.values() for a, b in zip(v, v[1:])))
    for k, v in ex.items(): print("SAMPLE", k, v)
asyncio.run(go())
