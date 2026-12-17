"""Records Kalshi's live order book and trades for KXBTC15M. Read-only: there is no order code here.
Rules: predict/RULES.md (Measurement 10).   python record.py --minutes 340
One gzip file a market. Lines: S = snapshot, B = book change [exchange ms, received ms, side, price, change], T = trade [exchange ms, received ms, YES price, contracts, taker side]."""
import argparse, asyncio, datetime as dt, gzip, json, os, time
from zoneinfo import ZoneInfo
import websockets
import kalshi_auth as ka
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw"); END = dt.datetime(2026, 12, 25, 0, 16, tzinfo=dt.timezone.utc).timestamp(); Q = 900
WS = "wss://external-api-ws.kalshi.com"; PATH = "/trade-api/ws/v2"

def ticker(close_ts):
    c = dt.datetime.fromtimestamp(close_ts, ZoneInfo("America/New_York"))
    return f"KXBTC15M-{c:%y}{c:%b}".upper() + f"{c:%d%H%M}-{c:%M}"

async def one(kid, key, o):
    t = ticker(o + Q); await asyncio.sleep(max(0, o - 8 - time.time())); st = dict(ticker=t, open=o, book=0, trades=0, gaps=0, drops=0, first_ms=None, last_ms=None)
    with gzip.open(os.path.join(OUT, t + ".gz"), "wt", compresslevel=5) as f:
        while time.time() < o + Q + 2:
            try:
                async with websockets.connect(WS + PATH, additional_headers=ka.headers(kid, key, PATH), max_size=None, max_queue=None, open_timeout=10) as ws:
                    await ws.send(json.dumps({"id": 1, "cmd": "subscribe", "params": {"channels": ["orderbook_delta", "trade"], "market_tickers": [t]}})); seq = {}
                    while time.time() < o + Q + 2:
                        try: m = json.loads(await asyncio.wait_for(ws.recv(), 1))
                        except asyncio.TimeoutError: continue
                        r = int(time.time() * 1000); k = m["type"]; x = m.get("msg", {})
                        if "seq" in m:
                            if m["sid"] in seq and m["seq"] != seq[m["sid"]] + 1: st["gaps"] += 1; f.write("G\n")
                            seq[m["sid"]] = m["seq"]
                        if k == "orderbook_delta": st["book"] += 1; f.write(f'B {x["ts_ms"]} {r} {x["side"][0]} {x["price_dollars"]} {x["delta_fp"]}\n')
                        elif k == "trade": st["trades"] += 1; st["first_ms"] = st["first_ms"] or x["ts_ms"]; st["last_ms"] = x["ts_ms"]; f.write(f'T {x["ts_ms"]} {r} {x["yes_price_dollars"]} {x["count_fp"]} {(x.get("taker_outcome_side") or x["taker_side"])[0]} {x["trade_id"]}\n')
                        elif k == "orderbook_snapshot": f.write(f"S {r} " + json.dumps([x.get("yes_dollars_fp") or [], x.get("no_dollars_fp") or []], separators=(",", ":")) + "\n")
                        elif k == "error": st["error"] = str(x)[:150]; raise ConnectionError("feed error")
            except Exception as e:
                if time.time() < o + Q: st["drops"] += 1; st["last_error"] = type(e).__name__; f.write("D\n"); await asyncio.sleep(1)
    st["whole"] = st["gaps"] == 0 and st["drops"] == 0 and st["trades"] > 0; print(json.dumps(st), flush=True); return st

async def main(minutes):
    os.makedirs(OUT, exist_ok=True); kid, key = ka.load(); stop = min(time.time() + 60 * minutes, END); o = (int(time.time() + 12) // Q + 1) * Q; jobs = []
    while o + Q + 2 <= stop: jobs.append(asyncio.create_task(one(kid, key, o))); o += Q
    print(len(jobs), "markets in this run", flush=True); r = await asyncio.gather(*jobs)
    if r: json.dump(r, open(os.path.join(OUT, "health.json"), "w")); print("whole markets", sum(x["whole"] for x in r), "of", len(r))

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--minutes", type=float, default=340); asyncio.run(main(a.parse_args().minutes))
