"""Kalshi KXBTC15M test bot for prediction-lab Measurement 11. Rules and limits: predict/RULES.md.
PRACTICE (default): real feed, pretend orders, read-only key.   LIVE: real orders. Only Jeff starts it, by typing LIVE in the workflow form.
One post-only order of 1 contract at a time on the favourite's best bid. It never prints balances, keys or order IDs."""
import asyncio, gzip, json, os, signal, sys, time, uuid
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "queue"))
import sim10
BASE = "https://external-api.kalshi.com"; V = "/trade-api/v2"; WSS = "wss://external-api-ws.kalshi.com"; WSP = "/trade-api/ws/v2"; PREFIX = "lab11-"; EPS = 0.001
FATAL = ("insufficient_balance", "insufficient_shard_balance", "permission_denied", "trading_blocked", "decrease_position_only", "subaccount_is_restricted", "deprecated", "location", "region", "unauthorized")

class Limits:
    size = 1.0; per_market = 3.0; max_loss = 25.0; hours = 72; gap = 180.0; first = 60.0; last = 840.0; length = 900.0; stale = 2.0; pace = 0.25; settle_wait = 1200.0; poll = 5.0

class Unknown(Exception): "The request may or may not have reached the exchange."
class Fatal(Exception): "Stop the whole bot."

class Api:
    """Real REST calls. Used for orders only in LIVE mode."""
    def __init__(s, kid, key): s.kid, s.key, s.http = kid, key, None
    async def call(s, method, path, body=None, q=None, timeout=4):
        import aiohttp, kalshi_auth as ka
        if s.http is None: s.http = aiohttp.ClientSession(BASE, connector=aiohttp.TCPConnector(limit=8, keepalive_timeout=60))
        try:
            async with s.http.request(method, V + path, json=body, params=q, headers=ka.headers(s.kid, s.key, V + path, method), timeout=aiohttp.ClientTimeout(total=timeout)) as r:
                t = await r.text()
                if r.status in (408, 500, 502, 503, 504): raise Unknown(str(r.status))
                try: return r.status, json.loads(t) if t else {}
                except ValueError: return r.status, {"message": t[:200]}
        except (aiohttp.ClientError, asyncio.TimeoutError) as e: raise Unknown(type(e).__name__)
    async def read(s, path, q=None, tries=12):
        """A read at start-up: waits its turn when Kalshi says to slow down."""
        for k in range(tries):
            try:
                st, r = await s.call("GET", path, q=q)
                if st != 429: return st, r
            except Unknown: st, r = 0, {}
            await asyncio.sleep(min(3, 0.5 * (k + 1)))
        return st, r
    async def close(s):
        if s.http: await s.http.close()

class Paper:
    """Pretend orders against the real feed: joins the back, every cancellation counted as behind us (the worst version)."""
    def __init__(s): s.o, s.f, s.book, s.push = {}, [], None, None
    def see(s, m):
        if m["type"] != "trade": return
        x = m["msg"]; y = sim10.p4(x["yes_price_dollars"]); k, p = ("n", 10000 - y) if (x.get("taker_outcome_side") or x["taker_side"])[0] == "y" else ("y", y); c = float(x["count_fp"])
        for oid, o in s.o.items():
            if o["status"] != "resting" or o["k"] != k or p > o["p"]: continue
            if p < o["p"]: o["ahead"] = 0.0; take = o["left"]
            else: take = min(o["left"], max(0.0, c - o["ahead"])); o["ahead"] = max(0.0, o["ahead"] - c)
            if take > EPS:
                o["left"] -= take; o["status"] = "executed" if o["left"] <= EPS else "resting"; y = o["p"] if k == "y" else 10000 - o["p"]
                r = dict(trade_id=uuid.uuid4().hex, order_id=oid, ticker=o["t"], outcome_side="yes" if k == "y" else "no", yes_price_dollars=f"{y / 10000:.4f}", count_fp=f"{take:.2f}", fee_cost="0.0000", is_taker=False, ts_ms=x["ts_ms"]); s.f.append(r); s.push({"type": "fill", "msg": r})
    async def call(s, method, path, body=None, q=None, timeout=4):
        await asyncio.sleep(0.03); parts = path.strip("/").split("/")
        if method == "POST":
            y = sim10.p4(body["price"]); k, p = ("y", y) if body["side"] == "bid" else ("n", 10000 - y); b = s.book(); oid = uuid.uuid4().hex; other = b.b["n" if k == "y" else "y"]
            if other and p >= 10000 - other: return 400, {"code": "invalid_order", "details": "post only cross"}
            s.o[oid] = dict(cid=body["client_order_id"], t=body["ticker"], k=k, p=p, left=float(body["count"]), ahead=b.q[k].get(p, 0.0), status="resting"); return 201, dict(order_id=oid, fill_count="0.00", remaining_count=body["count"], ts_ms=int(time.time() * 1000))
        if method == "DELETE":
            o = s.o.get(parts[-1])
            if not o or o["status"] != "resting": return 404, {"code": "not_found"}
            o["status"] = "canceled"; return 200, dict(order_id=parts[-1], reduced_by=f"{o['left']:.2f}")
        if parts[-1] == "queue_positions": return 200, {"queue_positions": [dict(order_id=i, queue_position_fp=f"{o['ahead']:.2f}") for i, o in s.o.items() if o["status"] == "resting"]}
        if parts[-1] == "orders": return 200, {"orders": [dict(order_id=i, client_order_id=o["cid"], ticker=o["t"], status=o["status"]) for i, o in s.o.items() if (not q.get("ticker") or q["ticker"] == o["t"]) and (not q.get("status") or q["status"] == o["status"])], "cursor": ""}
        if parts[-1] == "fills": return 200, {"fills": [f for f in s.f if f["ticker"] == q["ticker"]], "cursor": ""}
        raise Fatal("unknown pretend call " + path)
    async def close(s): pass

class Ledger:
    """Money across markets. Every unsettled contract counts as a full loss until it settles, so the stop cannot be passed."""
    def __init__(s, pnl=0.0, fills=0, markets=0): s.pnl, s.fills, s.markets, s.open = pnl, fills, markets, {}
    def worst(s): return s.pnl - sum(s.open.values())

class Market:
    def __init__(s, api, feed, ticker, opened, led, lim, log, stop):
        s.api, s.feed, s.t, s.o, s.led, s.L, s.log, s.stop = api, feed, ticker, opened, led, lim, log, stop
        s.book = None; s.seen = 0.0; s.late = 0; s.ev = asyncio.Event(); s.order = None; s.oids, s.fills, s.expect, s.price = set(), {}, {}, {}; s.lastfill = 0.0; s.lastplace = 0.0; s.n = 0; s.errors = 0; s.over = False; s.known = []
    # --- what the market looks like
    def on(s, m):
        k = m["type"]; x = m.get("msg", {}); now = time.time()
        if k == "down": s.book = None
        elif k == "orderbook_snapshot":
            b = sim10.Book(); b.snap(x.get("yes_dollars_fp") or [], x.get("no_dollars_fp") or []); s.book = b; s.seen = now
        elif k == "orderbook_delta" and s.book: s.book.add(x["side"][0], sim10.p4(x["price_dollars"]), float(x["delta_fp"])); s.seen = now; s.late = now * 1000 - x["ts_ms"]
        elif k == "trade": s.seen = now
        elif k == "fill": s.take(x)
        s.ev.set()
    def take(s, x):
        if x["trade_id"] in s.fills or (x.get("ticker") or x.get("market_ticker")) != s.t: return
        side = x.get("outcome_side") or x.get("purchased_side") or x["side"]; y = float(x["yes_price_dollars"]); s.fills[x["trade_id"]] = dict(oid=x["order_id"], side=side[0], price=y if side == "yes" else 1 - y, count=float(x["count_fp"]), fee=float(x.get("fee_cost") or 0), taker=bool(x.get("is_taker")), ms=x.get("ts_ms") or 0)
        if x["order_id"] in s.oids: s.settle_order(x["order_id"])
    def got(s, oid): return sum(f["count"] for f in s.fills.values() if f["oid"] == oid)
    def settle_order(s, oid):
        s.lastfill = time.time(); f = [x for x in s.fills.values() if x["oid"] == oid][-1]; s.write("F", n=s.price.get(oid, (0, 0, 0))[2], side=f["side"], price=round(f["price"], 4), count=f["count"], ms=f["ms"], taker=f["taker"])
        if s.order and s.order["oid"] == oid and s.got(oid) >= s.order["count"] - EPS: s.order = None
        s.mark()
    def held(s):                                                    # contracts bought, counted the careful way: what we know, or what the exchange implied, whichever is more
        return sum(max(s.got(i), s.expect.get(i, 0.0)) for i in s.oids | set(s.expect))
    def mark(s):                                                    # money at risk in this market
        s.led.open[s.t] = sum(max(s.got(i), s.expect.get(i, 0.0)) * s.price[i][1] for i in s.oids | set(s.expect))
    def write(s, k, **a): s.log(dict(k=k, t=s.t, at=int(time.time() * 1000), **a))
    def best(s, k):
        b = s.book.b[k]; o = s.order
        if o and o["k"] == k and o["p"] == b and s.book.q[k].get(b, 0.0) <= o["count"] - s.got(o["oid"]) + EPS: return max((p for p in s.book.q[k] if p != b), default=0)
        return b
    def want(s):
        now = time.time(); e = now - s.o
        if s.stop.is_set() or s.over or not s.book or now - s.seen > s.L.stale or s.late > 1000 or not s.L.first <= e < s.L.last: return None
        y, n = s.best("y"), s.best("n")
        if not y or not n or not 0 < 10000 - y - n <= 500: return None
        return ("y", y) if 6000 <= y <= 9500 else ("n", n) if 6000 <= n <= 9500 else None
    # --- orders: one at a time, one request at a time
    async def place(s, k, p):
        count = min(s.L.size, round(s.L.per_market - s.held(), 2)); now = time.time()
        if count < 0.01 or now - s.lastfill < s.L.gap or now - s.lastplace < s.L.pace: return
        if s.led.worst() - count * p / 10000 < -s.L.max_loss + 1e-9: s.over = True; s.write("LIMIT"); return
        cid = PREFIX + uuid.uuid4().hex[:24]; s.n += 1; s.lastplace = now; line = s.book.q[k].get(p, 0.0)
        body = dict(ticker=s.t, side="bid" if k == "y" else "ask", count=f"{count:.2f}", price=f"{(p if k == 'y' else 10000 - p) / 10000:.4f}", time_in_force="good_till_canceled", expiration_time=int(s.o + s.L.last + 1), post_only=True, cancel_order_on_pause=True, self_trade_prevention_type="taker_at_cross", client_order_id=cid)
        s.expect[cid] = count; s.price[cid] = (k, p / 10000, s.n); s.mark()                # counted as bought until the exchange says otherwise
        try: st, r = await s.api.call("POST", "/portfolio/events/orders", body)
        except Unknown as e: s.write("O?", n=s.n, why=str(e)); await s.resync(cid); return
        if st == 201:
            oid = r["order_id"]; s.oids.add(oid); s.price[oid] = s.price[cid]; s.expect.pop(cid); s.order = dict(oid=oid, k=k, p=p, count=count, n=s.n)
            s.write("O", n=s.n, side=k, price=p, count=count, line=line, sent=int(now * 1000), ms=r.get("ts_ms"), filled=r.get("fill_count"))
            if s.got(oid) > EPS: s.settle_order(oid)
            s.mark(); return
        s.expect.pop(cid); s.mark(); why = json.dumps(r).lower(); s.write("X", n=s.n, status=st, why=why[:160])
        if st in (401, 403) or any(w in why for w in FATAL): raise Fatal(f"Kalshi refused an order ({st}): {why[:200]}")
        if "cross" in why: await asyncio.sleep(0.05); return
        s.errors += st != 429; await asyncio.sleep(1 if st != 429 else 0.5)
        if s.errors > 10: s.over = True; s.write("TOO MANY ERRORS")
    async def cancel(s):
        o = s.order
        for k in range(6):
            if s.order is not o: return                              # it filled while we waited
            try: st, r = await s.api.call("DELETE", "/portfolio/events/orders/" + o["oid"], q={"market_ticker": s.t})
            except Unknown: await asyncio.sleep(0.2 * (k + 1)); continue
            if st == 200: s.done(o, o["count"] - float(r["reduced_by"])); s.write("C", n=o["n"], ms=r.get("ts_ms"), left=r["reduced_by"]); return
            if st == 404: s.done(o, o["count"]); s.write("C404", n=o["n"]); await s.refresh(); return         # filled, expired or already cancelled: count it as filled until the fills say otherwise
            if st in (401, 403): raise Fatal(f"Kalshi refused a cancel ({st})")
            await asyncio.sleep(0.3 * (k + 1))
        raise Fatal("could not cancel an order; it expires by itself before the market closes")
    def done(s, o, filled):
        if filled > EPS: s.expect[o["oid"]] = filled; s.lastfill = max(s.lastfill, time.time())
        if s.order is o: s.order = None
        s.mark()
    async def pages(s, path, key, q):
        out, cur = [], ""
        for _ in range(30):
            for k in range(6):
                try:
                    st, r = await s.api.call("GET", path, q={**q, "limit": 1000, **({"cursor": cur} if cur else {})})
                    if st == 200: break
                except Unknown: pass
                await asyncio.sleep(0.4 * (k + 1))
            else: raise Fatal("could not read orders back from Kalshi")
            out += r.get(key) or []; cur = r.get("cursor") or ""
            if not cur: break
        return out
    async def refresh(s):
        """Kalshi's own record replaces our guesses."""
        for o in await s.pages("/portfolio/orders", "orders", {"ticker": s.t}):
            c = o.get("client_order_id") or ""
            if c.startswith(PREFIX) and c in s.price and o["order_id"] not in s.oids: s.oids.add(o["order_id"]); s.price[o["order_id"]] = s.price[c]; s.expect.pop(c, None)
        for f in await s.pages("/portfolio/fills", "fills", {"ticker": s.t}): s.take(f)
        s.mark()
    async def resync(s, cid):
        """After an unclear answer: find the order by our own name for it, cancel it, and count it as bought if it cannot be found."""
        await asyncio.sleep(0.5); L = [o for o in await s.pages("/portfolio/orders", "orders", {"ticker": s.t}) if o.get("client_order_id") == cid]
        if L:
            oid = L[0]["order_id"]; s.oids.add(oid); s.price[oid] = s.price[cid]; s.expect.pop(cid, None); s.order = dict(oid=oid, k=s.price[cid][0], p=int(round(s.price[cid][1] * 10000)), count=s.L.size, n=s.n)
            if L[0].get("status") == "resting": await s.cancel()
            else: s.order = None; s.expect[oid] = s.L.size; await s.refresh()
            if oid in s.expect and s.got(oid) >= s.expect[oid] - EPS: s.expect.pop(oid)
        s.mark()
    async def sweep(s):
        for o in await s.pages("/portfolio/orders", "orders", {"ticker": s.t, "status": "resting"}):
            if (o.get("client_order_id") or "").startswith(PREFIX):
                for k in range(5):
                    try:
                        if (await s.api.call("DELETE", "/portfolio/events/orders/" + o["order_id"], q={"market_ticker": s.t}))[0] in (200, 404): break
                    except Unknown: pass
                    await asyncio.sleep(0.3 * (k + 1))
    # --- the market from start to finish
    async def line(s):
        while True:
            await asyncio.sleep(0.5); o = s.order
            if not o: continue
            try:
                st, r = await s.api.call("GET", "/portfolio/orders/queue_positions", q={"market_tickers": s.t})
                for x in (r.get("queue_positions") or []) if st == 200 else []:
                    if x["order_id"] == o["oid"]: s.write("Q", n=o["n"], ahead=float(x["queue_position_fp"]), level=s.book.q[o["k"]].get(o["p"], 0.0) if s.book else None)
            except Unknown: pass
    async def listen(s):
        async for m in s.feed(s.t, s.o + s.L.length):
            if hasattr(s.api, "see"): s.api.see(m)
            s.on(m)
    async def run(s):
        if hasattr(s.api, "see"): s.api.book, s.api.push = (lambda: s.book), s.on
        s.mark(); side = [asyncio.create_task(s.listen()), asyncio.create_task(s.line())]
        try:
            while time.time() < s.o + s.L.last and not s.stop.is_set():
                try: await asyncio.wait_for(s.ev.wait(), 0.25)
                except asyncio.TimeoutError: pass
                s.ev.clear(); w = s.want()
                if s.order and w != (s.order["k"], s.order["p"]): await s.cancel(); w = s.want()
                if not s.order and w and s.book: await s.place(*w)
        finally:
            try:
                if s.order: await s.cancel()
            finally:
                try: await s.sweep()
                finally:
                    for x in side: x.cancel()
                    await asyncio.gather(*side, return_exceptions=True)
        await asyncio.sleep(min(2.0, s.L.length / 100)); await s.refresh(); s.known = [f for f in s.fills.values() if f["oid"] in s.oids]
        lost = {c: v for c, v in s.expect.items() if v - s.got(c) > EPS and c not in s.oids}                         # orders Kalshi has no record of were never placed
        for c in lost: s.expect.pop(c)
        for i in list(s.expect): s.expect.pop(i)                      # Kalshi's fills are the record now
        s.mark(); return s

async def finish(m, result, led, lim, log, say):
    """Wait for the result, then book the profit or loss."""
    if m.known:
        end = time.time() + lim.settle_wait
        while (r := await result(m.t)) not in ("yes", "no"):
            if time.time() > end: raise Fatal(f"{m.t} had not settled after {lim.settle_wait / 60:.0f} minutes")
            await asyncio.sleep(lim.poll)
        p = sum(((1 if f["side"] == r[0] else 0) - f["price"]) * f["count"] - f["fee"] for f in m.known); led.pnl += p; led.fills += len(m.known)
    else: p, r = 0.0, "-"
    led.open.pop(m.t, None); led.markets += 1; log(dict(k="M", t=m.t, at=int(time.time() * 1000), result=r, pnl=round(p, 4), contracts=round(sum(f["count"] for f in m.known), 2), orders=m.n, total=round(led.pnl, 4)))
    say(f"{m.t}: {m.n} orders, {sum(f['count'] for f in m.known):g} bought, result {r}, {p:+.2f}; total so far {led.pnl:+.2f}, {led.markets} markets" + (f"  WARNING taker fills {sum(f['taker'] for f in m.known)}" if any(f["taker"] for f in m.known) else ""))

def kalshi_feed(kid, key, channels):
    import websockets, kalshi_auth as ka
    async def feed(t, until):
        while time.time() < until:
            try:
                async with websockets.connect(WSS + WSP, additional_headers=ka.headers(kid, key, WSP), max_size=None, max_queue=None, open_timeout=10) as ws:
                    await ws.send(json.dumps({"id": 1, "cmd": "subscribe", "params": {"channels": channels, "market_tickers": [t]}})); seq = {}
                    while time.time() < until:
                        try: m = json.loads(await asyncio.wait_for(ws.recv(), 1))
                        except asyncio.TimeoutError: continue
                        if m["type"] == "error": raise ConnectionError("feed error")
                        if "seq" in m:
                            if m["sid"] in seq and m["seq"] != seq[m["sid"]] + 1: raise ConnectionError("missed message")
                            seq[m["sid"]] = m["seq"]
                        yield m
            except (OSError, ConnectionError, asyncio.TimeoutError, websockets.WebSocketException) as e: yield {"type": "down", "why": type(e).__name__}; await asyncio.sleep(1)
    return feed

async def session(api, feed, result, ticker, led, lim, log, say, stop, started, minutes, clock0=None):
    """Markets one after another. Returns (carry on later?, why)."""
    Q = int(lim.length); until = time.time() + minutes * 60; o = (int(time.time() + 12) // Q + 1) * Q if clock0 is None else clock0; jobs = []; why = "this run's time is up"; go = True
    try:
        while True:
            for j in [j for j in jobs if j.done()]: j.result(); jobs.remove(j)
            if time.time() > started + lim.hours * 3600: go, why = False, f"the {lim.hours} hours are over"; break
            if led.worst() - lim.size * 0.60 < -lim.max_loss:                                 # no room for one more order: settle what is open, then decide
                for j in jobs: await j
                jobs = []
                if led.worst() - lim.size * 0.60 < -lim.max_loss: go, why = False, f"the ${lim.max_loss:.0f} loss limit is reached"; break
                if clock0 is None: o = (int(time.time() + 12) // Q + 1) * Q
            if o + lim.length > until: break
            while time.time() < o - 8 * lim.length / 900 and not stop.is_set(): await asyncio.sleep(min(1, max(0.01, o - 8 * lim.length / 900 - time.time())))
            if stop.is_set(): go, why = False, "it was stopped by hand"; break
            m = await Market(api, feed, ticker(o + lim.length), o, led, lim, log, stop).run(); jobs.append(asyncio.create_task(finish(m, result, led, lim, log, say))); o += Q if clock0 is None else lim.length
        for j in jobs: await j
    except Fatal as e: go, why = False, str(e)
    finally:
        for j in jobs: j.cancel()
    return go, why

async def main():
    import aiohttp, kalshi_auth as ka, record
    live = os.environ.get("MODE") == "LIVE"; minutes = float(os.environ.get("MINUTES") or 335); started = float(os.environ.get("STARTED") or 0) or time.time(); led = Ledger(float(os.environ.get("PNL") or 0), int(os.environ.get("FILLS") or 0), int(os.environ.get("MARKETS") or 0)); lim = Limits(); stop = asyncio.Event()
    for g in (signal.SIGINT, signal.SIGTERM): asyncio.get_running_loop().add_signal_handler(g, stop.set)
    kid, key = ka.load(); api = Api(kid, key) if live else Paper(); os.makedirs(os.path.join(HERE, "log"), exist_ok=True); f = gzip.open(os.path.join(HERE, "log", f"{'live' if live else 'practice'}-{int(time.time())}.jsonl.gz"), "wt"); say = lambda x: print(x, flush=True)
    async with aiohttp.ClientSession() as pub:
        async def result(t):
            try:
                async with pub.get(BASE + V + "/markets/" + t, timeout=aiohttp.ClientTimeout(total=10)) as r: return (await r.json())["market"]["result"] if r.status == 200 else ""
            except (aiohttp.ClientError, asyncio.TimeoutError, KeyError, ValueError): return ""
        probe = api if live else Api(kid, key); st, r = await probe.read("/portfolio/balance"); have = float(r.get("balance_dollars") or r.get("balance", 0) / 100) if st == 200 else 0
        if not live or st != 200 or have < 3: await probe.close()
        if st != 200: raise SystemExit(f"Kalshi did not answer the first request properly ({st})")
        if have < 3: raise SystemExit("not enough cash in the account for one market")
        say(f"{'LIVE, REAL MONEY' if live else 'PRACTICE, no real orders'}: {lim.size:g} contract an order, at most {lim.per_market:g} a market, stops before a ${lim.max_loss:.0f} loss, started {time.strftime('%b %d %H:%M UTC', time.gmtime(started))}, so far {led.pnl:+.2f}")
        go, why = await session(api, kalshi_feed(kid, key, ["orderbook_delta", "trade", "fill"]), result, record.ticker, led, lim, lambda x: f.write(json.dumps(x, separators=(",", ":")) + "\n"), say, stop, started, minutes)
    f.close(); await api.close(); say((f"Still open when it stopped: ${sum(led.open.values()):.2f} at risk. " if sum(led.open.values()) > EPS else "") + f"Finished: {why}. Total {led.pnl:+.2f} over {led.markets} markets and {led.fills} fills.")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as g: g.write(f"again={'yes' if go else 'no'}\nstarted={started:.0f}\npnl={led.pnl:.4f}\nfills={led.fills}\nmarkets={led.markets}\n")

async def check():
    """Read-only look at the calls the bot needs. Prints status codes and yes/no answers only."""
    import kalshi_auth as ka, record
    live = os.environ.get("MODE") == "LIVE"; api = Api(*ka.load()); t = record.ticker((int(time.time()) // 900 + 1) * 900); ok = True
    for p, q in (("/portfolio/balance", None), ("/portfolio/orders", {"ticker": t, "limit": 5}), ("/portfolio/fills", {"ticker": t, "limit": 5}), ("/portfolio/orders/queue_positions", {"market_tickers": t}), ("/markets/" + t, None), ("/account/limits", None), ("/account/endpoint_costs", None), ("/api_keys", None)):
        await asyncio.sleep(0.4); st, r = await api.read(p, q); print(p.replace(t, "<market>"), st, sorted(r)[:8]); ok &= st == 200 or p in ("/account/endpoint_costs", "/account/limits", "/api_keys")
        if st != 200: continue
        if p.endswith("balance"): bal = r
        if p.startswith("/markets"):
            m = r["market"]; i = m.get("exchange_index") or 0; B = {x["exchange_index"]: float(x["balance"]) for x in bal.get("balance_breakdown") or []}; have = B.get(i, 0.0) if B else float(bal.get("balance_dollars") or 0)
            print("   market status", m.get("status"), "| smallest price steps", m.get("price_level_structure"), "| part contracts allowed", m.get("fractional_trading_enabled"), "| this market's shard", m.get("exchange_index"), "| shards holding at least $3:", sorted(k for k, v in B.items() if v >= 3), "of", sorted(B), "| enough cash where this market trades:", have >= 3); ok &= have >= 3
        if p == "/account/endpoint_costs": print("   default", r.get("default_cost"), "|", [(x["method"], x["path"].replace("/trade-api/v2", ""), x["cost"]) for x in r.get("endpoint_costs") or [] if "/portfolio/" in x["path"] and "margin" not in x["path"]])
        if p == "/account/limits": print("   tier", r.get("usage_tier"), "| write", r.get("write"))
        if p == "/api_keys":
            for x in r.get("api_keys") or []:
                if x.get("api_key_id") != api.kid: continue
                sc = x.get("scopes") or []; print("   this key may:", sc)
                if live and sc and not {"write", "write::trade"} & set(sc): print("   this key cannot trade: check the KALSHI_TRADE_KEY_ID and KALSHI_TRADE_PRIVATE_KEY secrets"); ok = False
                print("   WARNING: this key can also move money. A trade-only key is safer." if live and (not sc or "write" in sc or "write::transfer" in sc) else "")
    from collections import Counter
    n = Counter(); why = ""
    async for m in kalshi_feed(api.kid, api.key, ["orderbook_delta", "trade", "fill"])(t, time.time() + 4): n[m["type"]] += 1; why = m.get("why") or why
    print("live feed, 4 seconds:", dict(n), why); ok &= n["orderbook_snapshot"] > 0 and n["subscribed"] == 3 and not n["down"]
    await api.close(); print("ready" if ok else "NOT READY")
    if live and not ok: raise SystemExit(1)

async def clean():
    """Cancel every resting order this bot made, and nothing else."""
    import kalshi_auth as ka
    api = Api(*ka.load()); m = Market(api, None, "", 0, Ledger(), Limits(), lambda x: None, asyncio.Event()); n = 0
    for o in await m.pages("/portfolio/orders", "orders", {"status": "resting"}):
        if (o.get("client_order_id") or "").startswith(PREFIX):
            n += 1
            for k in range(5):
                try:
                    if (await api.call("DELETE", "/portfolio/events/orders/" + o["order_id"], q={"market_ticker": o["ticker"]}))[0] in (200, 404): break
                except Unknown: pass
                await asyncio.sleep(0.5)
    await api.close(); print("leftover orders cancelled:", n)

if __name__ == "__main__": asyncio.run(clean() if "--clean" in sys.argv else check() if "--check" in sys.argv else main())
