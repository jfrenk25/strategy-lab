"""Measurement 11's one reading. Rules: predict/RULES.md.   python score11.py BOOKDIR LIVELOGDIR
Fills come from Kalshi (read-only key). The order book comes from Measurement 10's recordings."""
import asyncio, bisect, glob, gzip, json, os, random, sys, time
from datetime import datetime
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "queue"), HERE]
import sim10 as s, study10 as z
REG = (-0.30, 1.61); YEAR = (-0.63, 1.43); START = 1797609600      # 2026-12-18 15:00 UTC
NAMES = ("live", "first", "last") + s.VERSIONS

async def kalshi_fills():
    import bot, kalshi_auth as ka
    api = bot.Api(*ka.load())
    async def pages(path, key):
        out, cur = [], ""
        while True:
            st, r = await api.read(path, {"min_ts": START, "limit": 1000, **({"cursor": cur} if cur else {})})
            if st != 200: raise SystemExit(f"{path} answered {st}")
            out += r.get(key) or []; cur = r.get("cursor") or ""
            if not cur: return out
    O = {o["order_id"] for o in await pages("/portfolio/orders", "orders") if (o.get("client_order_id") or "").startswith(bot.PREFIX)}
    F = [f for f in await pages("/portfolio/fills", "fills") if f["order_id"] in O]; await api.close(); return F

def ms_of(f):
    for k in ("ts_ms", "created_ts_ms"):
        if f.get(k): return int(f[k])
    if f.get("ts"): return int(float(f["ts"]) * 1000) if float(f["ts"]) < 1e11 else int(f["ts"])
    return int(datetime.fromisoformat(f["created_time"].replace("Z", "+00:00")).timestamp() * 1000)

def one(job):
    t, path, fills = job
    try: ev, whole = s.read(path)
    except Exception as e: return t, "broken " + type(e).__name__, None
    if not whole or not ev or ev[0][0] != "S": return t, "not recorded whole", None
    o = z.open_s(t); T, M = [], []; last = None
    for x, m in zip(*s.mids(ev)[:2]): last = m if m is not None else last; T.append(x); M.append(last)
    for i in range(1, len(T)): T[i] = max(T[i], T[i - 1])
    def mark(F):                     # F: (ms, side, price in hundredths of a cent, contracts) -> [contracts, sum of contracts x 10-second move in cents]
        n = a = 0.0
        for ms, k, p, c in F:
            j = bisect.bisect_right(T, ms + 10000) - 1
            if j < 0 or M[j] is None: continue
            n += c; a += c * ((M[j] if k == "y" else 10000 - M[j]) - p) / 100
        return [n, a]
    can = s.cancels(ev); r = dict(live=mark(fills))
    for q in ("first", "last"): r[q] = mark([(x[0], x[1], x[2], 1.0) for x in s.study8(ev, o * 1000, .25, q == "last")])
    for v in s.VERSIONS: r[v] = mark([(x[0], x[1], x[2], 1.0) for x in s.run(ev, can, o * 1000, .25, v)[0]])
    return t, "ok", r

def place(rows, who):
    S = {k: [sum(r[k][0] for r in rows), sum(r[k][1] for r in rows)] for k in ("first", "last", who)}
    if min(v[0] for v in S.values()) == 0: return None
    f, l, x = (S[k][1] / S[k][0] for k in ("first", "last", who)); return (x - l) / (f - l) if f != l else None

def queue(logdir):
    O, Q = {}, {}
    for p in glob.glob(os.path.join(logdir, "**", "live-*.jsonl.gz"), recursive=True):
        for l in gzip.open(p, "rt"):
            x = json.loads(l); key = (p, x.get("t"), x.get("n"))
            if x["k"] == "O": O[key] = x["line"]
            elif x["k"] == "Q" and key not in Q: Q[key] = x["ahead"]
    pairs = sorted((O[k], Q[k]) for k in Q if k in O); med = lambda v: sorted(v)[len(v) // 2] if v else None
    return dict(orders_placed=len(O), orders_with_a_kalshi_count=len(pairs), ahead_on_arrival_median=med([a for a, _ in pairs]), kalshi_ahead_half_second_later_median=med([b for _, b in pairs]),
                share_with_none_ahead=round(sum(b == 0 for _, b in pairs) / max(1, len(pairs)), 3), share_where_fewer_ahead_than_on_arrival=round(sum(b < a for a, b in pairs) / max(1, len(pairs)), 3))

def main(bookdir, logdir):
    out = os.path.join(HERE, "out", "result11.json")
    if os.path.exists(out): sys.exit("Measurement 11 has already been read. One reading only.")
    F = asyncio.run(kalshi_fills()); print("fills from Kalshi:", len(F), "| fields:", sorted(F[0]) if F else None)
    by = {}
    for f in F:
        y = float(f["yes_price_dollars"]); k = "y" if f["outcome_side"] == "yes" else "n"; p = round((y if k == "y" else 1 - y) * 10000)
        by.setdefault(f["ticker"], []).append((ms_of(f), k, p, float(f["count_fp"])))
    paths = {}
    for p in glob.glob(os.path.join(bookdir, "**", "*.gz"), recursive=True):
        t = os.path.basename(p)[:-3]
        if t in by and (t not in paths or os.path.getsize(p) > os.path.getsize(paths[t])): paths[t] = p
    with Pool() as pool: R = pool.map(one, [(t, paths[t], by[t]) for t in sorted(paths)], chunksize=1)
    rows = [r for _, w, r in R if r]; res = dict(markets_with_fills=len(by), recorded_whole=len(rows), left_out={w: sum(x[1] == w for x in R) for w in {x[1] for x in R} if w != "ok"}, not_recorded=len(set(by) - set(paths)))
    res["move10_cents"] = {k: dict(contracts=round(sum(r[k][0] for r in rows), 2), per_contract=round(sum(r[k][1] for r in rows) / max(1e-9, sum(r[k][0] for r in rows)), 3)) for k in NAMES}
    g = random.Random(11); P = {k: place(rows, k) for k in ("live",) + s.VERSIONS}
    B = sorted(x for x in (place([g.choice(rows) for _ in rows], "live") for _ in range(4000)) if x is not None)
    G = sorted((lambda S: S[0] - S[1])([sum(r[k][1] for r in W) / max(1e-9, sum(r[k][0] for r in W)) for k in ("first", "last")]) for W in ([g.choice(rows) for _ in rows] for _ in range(2000)))
    if P["live"] is None or not B: raise SystemExit("place in line could not be computed: " + json.dumps(res))
    p = P["live"]; e = REG[0] + REG[1] * p; res.update(place_in_line=round(p, 3), place_range_90=[round(B[int(len(B) * .05)], 3), round(B[int(len(B) * .95)], 3)], pretend_places={k: P[k] if P[k] is None else round(P[k], 3) for k in s.VERSIONS},
        first_minus_last=[round(G[1000], 3), round(G[100], 3), round(G[1900], 3)], edge_registered=round(e, 3), edge_range_registered=[round(REG[0] + REG[1] * B[int(len(B) * .05)], 3), round(REG[0] + REG[1] * B[int(len(B) * .95)], 3)],
        edge_with_whole_year=round(YEAR[0] + YEAR[1] * p, 3), edge_range_whole_year=[round(YEAR[0] + YEAR[1] * B[int(len(B) * .05)], 3), round(YEAR[0] + YEAR[1] * B[int(len(B) * .95)], 3)])
    n = res["move10_cents"]["live"]["contracts"]; res["reading"] = "too few contracts" if n < 200 else "worth going on" if e >= .30 else "stop" if e <= 0 else "unclear"
    res["kalshi_queue"] = queue(logdir); os.makedirs(os.path.dirname(out), exist_ok=True); json.dump(res, open(out, "w"), indent=1); print(json.dumps(res, indent=1))

if __name__ == "__main__": main(*sys.argv[1:3])
