"""Looks at the live bot from outside with the read-only key: what Kalshi itself says the bot ordered, bought, won and lost. Places nothing.   python status.py HOURS"""
import asyncio, os, sys, time
from collections import defaultdict
import bot
import kalshi_auth as ka

async def main(hours):
    api = bot.Api(*ka.load()); t0 = int(time.time() - hours * 3600)
    async def pages(path, key):
        out, cur = [], ""
        while True:
            st, r = await api.read(path, {"min_ts": t0, "limit": 1000, **({"cursor": cur} if cur else {})})
            if st != 200: raise SystemExit(f"{path} answered {st}")
            out += r.get(key) or []; cur = r.get("cursor") or ""
            if not cur: return out
            await asyncio.sleep(.2)
    O = {o["order_id"]: o for o in await pages("/portfolio/orders", "orders") if (o.get("client_order_id") or "").startswith(bot.PREFIX)}; F = [f for f in await pages("/portfolio/fills", "fills") if f["order_id"] in O]
    M = defaultdict(lambda: dict(orders=0, resting=0, fills=[])); taker = 0
    for o in O.values(): M[o["ticker"]]["orders"] += 1; M[o["ticker"]]["resting"] += o["status"] == "resting"
    for f in F: M[f["ticker"]]["fills"].append(f); taker += f["is_taker"]
    total = open_ = 0.0; won = n = 0
    for t in sorted(M, key=lambda t: min(o["created_time"] for o in O.values() if o["ticker"] == t)):
        m = M[t]; res = ""
        if m["fills"]: st, r = await api.read("/markets/" + t); res = r["market"]["result"] if st == 200 else "?"; await asyncio.sleep(.1)
        c = sum(float(f["count_fp"]) for f in m["fills"]); pl = cost = 0.0; line = []
        for f in m["fills"]:
            y = float(f["yes_price_dollars"]); p = y if f["outcome_side"] == "yes" else 1 - y; k = float(f["count_fp"]); cost += p * k; line.append(f"{k:g} {f['outcome_side']} at {p * 100:g}c")
            if res in ("yes", "no"): pl += ((res == f["outcome_side"]) - p) * k - float(f["fee_cost"]); won += k * (res == f["outcome_side"]); n += k
        if res in ("yes", "no"): total += pl
        else: open_ += cost
        print(f"{t}: orders {m['orders']}, resting now {m['resting']}, bought {c:g} [{', '.join(line)}]" + (f", result {res}, {pl:+.2f}" if res in ("yes", "no") else ", not settled yet" if c else "") + ("  OVER THE CAP" if c > 3.001 else ""))
    from datetime import datetime
    sec = lambda x: datetime.fromisoformat(x.replace("Z", "+00:00")).timestamp()
    for f in sorted(F, key=lambda f: f["created_time"]):
        y = float(f["yes_price_dollars"]); a = sec(f["created_time"]); print(f"FILL {f['ticker'][-5:]} {f['created_time'][11:19]} {f['outcome_side']} {(y if f['outcome_side'] == 'yes' else 1 - y) * 100:.1f} x{f['count_fp']} second {a % 900:.0f} waited {a - sec(O[f['order_id']]['created_time']):.1f}s")
    print(f"TOTAL {total:+.2f} settled, {open_:.2f} still open, {won:g} of {n:g} contracts won, {len(O)} orders, {taker} taker fills, most resting in one market {max((m['resting'] for m in M.values()), default=0)}"); await api.close()

if __name__ == "__main__": asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 6))
