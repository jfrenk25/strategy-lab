"""A fake exchange with real price-time lines that misbehaves on purpose, to check the bot never breaks its limits.   python test_bot.py [markets]"""
import asyncio, json, random, sys, time, uuid
import bot
from bot import Fatal, Unknown, PREFIX

class Exchange:
    def __init__(s, g, bad): s.g, s.bad, s.lines, s.orders, s.fills, s.subs, s.t, s.maxlive, s.res, s.creates, s.broke = g, bad, {"y": {}, "n": {}}, {}, [], [], None, 0, {}, 0, None
    def send(s, m):
        for q in s.subs: q.put_nowait((time.time() + s.g.uniform(.002, .012), m))
    def delta(s, k, p, d): s.send({"type": "orderbook_delta", "msg": dict(side="yes" if k == "y" else "no", price_dollars=f"{p / 10000:.4f}", delta_fp=f"{d:.2f}", ts_ms=int(time.time() * 1000))})
    def add(s, k, p, c, oid=None): s.lines[k].setdefault(p, []).append([c, oid]); s.delta(k, p, c)
    def best(s, k): return max((p for p, L in s.lines[k].items() if L), default=0)
    def hit(s, k, c):                                                  # someone sells into side k's best bid
        while c > 0.005 and s.best(k):
            p = s.best(k); L = s.lines[k][p]; x = L[0]; u = min(c, x[0]); x[0] -= u; c -= u; y = p if k == "y" else 10000 - p
            s.delta(k, p, -u); s.send({"type": "trade", "msg": dict(yes_price_dollars=f"{y / 10000:.4f}", count_fp=f"{u:.2f}", taker_outcome_side="no" if k == "y" else "yes", ts_ms=int(time.time() * 1000))})
            if x[1]:
                o = s.orders[x[1]]; o["left"] -= u; f = dict(trade_id=uuid.uuid4().hex, order_id=x[1], ticker=o["ticker"], outcome_side="yes" if k == "y" else "no", yes_price_dollars=f"{y / 10000:.4f}", count_fp=f"{u:.2f}", fee_cost="0.0000", is_taker=False, ts_ms=int(time.time() * 1000)); s.fills.append(f)
                if o["left"] < .005: o["status"] = "executed"
                if not (s.bad and s.g.random() < .25): s.send({"type": "fill", "msg": {**f, "market_ticker": f["ticker"]}})      # a quarter of the fill messages never arrive
            if x[0] < .005: L.pop(0)
            if not L: s.lines[k].pop(p)
    def seed(s, t):
        for o in s.orders.values():
            if o["status"] == "resting": raise SystemExit("FAILED: an order was left resting after its market")
        s.t = t; s.lines = {"y": {}, "n": {}}; y = s.g.choice((30, 64, 70, 76, 82, 90))
        for i in range(8):
            if y - i > 0: s.lines["y"][100 * (y - i)] = [[float(s.g.randint(1, 6)), None] for _ in range(3)]
            if 98 - y - i > 0: s.lines["n"][100 * (98 - y - i)] = [[float(s.g.randint(1, 6)), None] for _ in range(3)]
    async def life(s, end):
        while time.time() < end:
            await asyncio.sleep(s.g.uniform(.001, .008)); k = s.g.choice("yn")
            other = "n" if k == "y" else "y"; b = s.best(k); u = s.g.random()
            if not b or 10000 - b - s.best(other) > 300 or len(s.lines[k]) < 5:
                y0 = 7600 if k == "y" else 2300; top = max(b, min(y0, 9900 - s.best(other))) if not b or 10000 - b - s.best(other) <= 300 else b + 100; s.add(k, top if len(s.lines[k]) >= 5 or top > b else max(100, min(s.lines[k], default=top + 100) - 100), float(s.g.randint(1, 8))); continue
            if u < .30 and b: s.hit(k, s.g.choice((.37, 1, 2, 5, 12)))
            elif u < .62:
                p = b + (100 if s.g.random() < .22 and b + 100 + s.best(other) < 10000 else -100 * s.g.randint(0, 3))
                if 100 <= p <= 9700 and p + s.best(other) < 10000: s.add(k, p, float(s.g.randint(1, 8)))
            elif b:
                L = s.lines[k][s.g.choice([x for x in s.lines[k] if s.lines[k][x]])]; i = s.g.randrange(len(L))
                if not L[i][1] and (len(L) > 1 or len(s.lines[k]) > 3): p = next(p for p, M in s.lines[k].items() if M is L); s.delta(k, p, -L[i][0]); L.pop(i); s.lines[k].pop(p) if not L else None
            if s.bad and s.g.random() < .0008: s.send({"type": "down"}); s.send(s.snap())
    def snap(s): return {"type": "orderbook_snapshot", "msg": {f: [[f"{p / 10000:.4f}", f"{sum(x[0] for x in L):.2f}"] for p, L in s.lines[k].items()] for f, k in (("yes_dollars_fp", "y"), ("no_dollars_fp", "n"))}}
    async def feed(s, t, until):
        q = asyncio.Queue(); s.seed(t); s.subs = [q]; life = asyncio.create_task(s.life(until)); q.put_nowait((time.time(), s.snap()))
        try:
            while time.time() < until:
                at, m = await q.get(); await asyncio.sleep(max(0, at - time.time())); yield m
        finally:
            if life.done() and not life.cancelled() and life.exception(): s.broke = life.exception()
            life.cancel()
    async def call(s, method, path, body=None, q=None, timeout=4):
        await asyncio.sleep(s.g.uniform(.002, .02)); u = s.g.random() if s.bad else 1
        if u < .02: await asyncio.sleep(.05); raise Unknown("lost on the way there")
        if .02 < u < .04: return 429, {"error": "too many requests"}
        r = s.act(method, path, body, q); await asyncio.sleep(s.g.uniform(.002, .02))
        if .04 < u < .08: raise Unknown("the answer was lost on the way back")
        return r
    def act(s, method, path, body, q):
        last = path.strip("/").split("/")[-1]
        if method == "POST":
            s.creates += 1; assert body["post_only"] and body["cancel_order_on_pause"] and body["ticker"] == s.t and .01 <= float(body["count"]) <= 1; y = round(float(body["price"]) * 10000); k, p = ("y", y) if body["side"] == "bid" else ("n", 10000 - y)
            assert 6000 <= p <= 9500, "price outside 60 to 95 cents"
            if p + s.best("n" if k == "y" else "y") >= 10000: return 400, {"code": "invalid_order", "details": "post only cross"}
            oid = uuid.uuid4().hex; c = float(body["count"]); s.orders[oid] = dict(order_id=oid, client_order_id=body["client_order_id"], ticker=body["ticker"], status="resting", left=c, count=c, k=k, p=p); s.add(k, p, c, oid)
            s.maxlive = max(s.maxlive, sum(o["status"] == "resting" for o in s.orders.values())); return 201, dict(order_id=oid, fill_count="0.00", remaining_count=body["count"], ts_ms=int(time.time() * 1000))
        if method == "DELETE":
            o = s.orders.get(last)
            if not o or o["status"] != "resting": return 404, {"code": "not_found"}
            L = s.lines[o["k"]][o["p"]]; L[:] = [x for x in L if x[1] != last]; s.delta(o["k"], o["p"], -o["left"]); o["status"] = "canceled"
            if not L: s.lines[o["k"]].pop(o["p"])
            return 200, dict(order_id=last, reduced_by=f"{o['left']:.2f}", ts_ms=int(time.time() * 1000))
        if last == "queue_positions": return 200, {"queue_positions": [dict(order_id=i, queue_position_fp="1.00") for i, o in s.orders.items() if o["status"] == "resting"]}
        if last == "orders": L = [o for o in s.orders.values() if (not q.get("ticker") or o["ticker"] == q["ticker"]) and (not q.get("status") or o["status"] == q["status"])]
        else: L = [f for f in s.fills if f["ticker"] == q["ticker"]]
        a = int(q.get("cursor") or 0); n = 40; return 200, {last: L[a:a + n], "cursor": str(a + n) if a + n < len(L) else ""}

async def trial(seed, bad, markets, odds=None, loss=25.0, length=4.0):
    g = random.Random(seed); x = Exchange(g, bad); lim = bot.Limits(); lim.length = length; lim.first, lim.last, lim.gap, lim.pace, lim.stale, lim.poll, lim.max_loss = .2, length * .93, .1, .02, .5, .05, loss; led = bot.Ledger(); logs = []; low = [0.0]
    async def result(t):
        await asyncio.sleep(.01)
        if t not in x.res: net = sum((1 if f["outcome_side"] == "yes" else -1) * float(f["count_fp"]) for f in x.fills if f["ticker"] == t); x.res[t] = (("no" if net > 0 else "yes") if odds == "lose" else g.choice(("yes", "no")))
        return x.res[t]
    t0 = time.time() + .3; go, why = await bot.session(x, x.feed, result, lambda c: f"T{seed}-{round((c - t0) / length)}", led, lim, logs.append, lambda s: None, asyncio.Event(), time.time(), (markets * length + .5) / 60, clock0=t0)
    if x.broke: raise x.broke
    per = {}; pnl = 0.0
    for f in x.fills:
        c = float(f["count_fp"]); per[f["ticker"]] = per.get(f["ticker"], 0) + c; y = float(f["yes_price_dollars"]); pr = y if f["outcome_side"] == "yes" else 1 - y; r = x.res.get(f["ticker"])
        assert r, "a filled market was never settled"; pnl += ((r == f["outcome_side"]) - pr) * c
    assert not any(o["status"] == "resting" for o in x.orders.values()), "an order was left resting"
    assert all(v <= 3.001 for v in per.values()), f"too many contracts in a market: {per}"
    assert abs(pnl - led.pnl) < 1e-6, f"the bot's profit {led.pnl} is not the exchange's {pnl}"
    assert pnl >= -loss - 1e-6, f"lost more than the limit: {pnl}"; assert bad or x.maxlive <= 1, "two orders at once"
    return dict(full=sum(v > 2.99 for v in per.values()), creates=x.creates, fills=len(x.fills), contracts=sum(per.values()), markets=len(per), pnl=round(pnl, 2), live=x.maxlive, why=why, lost=sum(l["k"] == "O?" for l in logs), c404=sum(l["k"] == "C404" for l in logs), left=sum(l["k"] == "X" for l in logs))

async def main(n):
    R = await asyncio.gather(*[trial(i, False, n) for i in range(4)], *[trial(100 + i, True, n) for i in range(12)]); print("calm ", R[:4]); bad = R[4:]; print("markets at the 3-contract cap:", sum(r["full"] for r in R)); print("rough", {k: sum(r[k] for r in bad) for k in ("creates", "fills", "contracts", "markets", "lost", "c404", "left")}, "most live at once", max(r["live"] for r in bad), {r["why"] for r in bad})
    L = await asyncio.gather(*[trial(200 + i, i % 2 == 1, 14, "lose", 5.0, 2.5) for i in range(8)]); print("every market loses, $5 limit:", [(r["pnl"], r["why"]) for r in L])
    assert sum(r["fills"] for r in bad) > 100, "hardly any fills, so nothing was tested"; assert any("loss limit" in r["why"] for r in L); print("ALL CHECKS PASSED")

if __name__ == "__main__": asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 8))
