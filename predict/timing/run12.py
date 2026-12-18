"""Look 12: is the bitcoin favourite edge different early and late in a market? Used data only. Rules: predict/RULES.md (Look 12).
  python run12.py shard I N | combine | check"""
import csv, gzip, json, os, random, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(HERE, ".."); RAW = os.path.join(HERE, "raw")
sys.path[:0] = [os.path.join(P, "speed"), os.path.join(P, "weather")]
import sim8  # noqa: E402
D = 0.25

@njit(cache=True)
def m3(t, y, sell, ps, pb, res, last, mins, slot, side3):
    """mins[minute] = fills, profit for every fill (Study 8's M3). slot[k] = the bot's 1st, 2nd, 3rd buy. side3[0] = bought with the first side again, [1] = after a switch."""
    c = np.full(2, -1e9); nxt = 60.0; k = 0; s0 = -1
    for i in range(len(t)):
        ti = t[i]
        if ti < 60 or ti > 840: continue
        side = 1 if sell[i] else 0; p = y[i] if side == 1 else 10000 - y[i]; b, a = sim8.seen(t, y, ps, pb, ti - D)
        if b < 0 or a < 0 or a <= b or a - b > 500: continue
        bid = b if side == 1 else 10000 - a
        if not (p < bid or (p == bid and not last)) or not 6000 <= bid <= 9500: continue
        g = (10000 if res == side else 0) - bid
        if ti - c[side] >= 1: c[side] = ti; m = min(13, int(ti // 60)); mins[m, 0] += 1; mins[m, 1] += g
        if k < 3 and ti >= nxt:
            slot[k, 0] += 1; slot[k, 1] += g
            if k == 0: s0 = side
            else: z = 0 if side == s0 else 1; side3[z, 0] += 1; side3[z, 1] += g
            k += 1; nxt = ti + 180

def market(tr, yes):
    a = [x for x in tr if 0 <= x[0] <= 900]; out = {}
    if not a: return out
    t = np.array([x[0] for x in a], np.float64); y = np.array([x[1] for x in a], np.int64); s = np.array([x[2] for x in a], np.bool_); ps, pb = sim8.prevs(s)
    for q in ("first", "last"):
        M, S, Z = np.zeros((14, 2)), np.zeros((3, 2)), np.zeros((2, 2)); m3(t, y, s, ps, pb, int(yes), q == "last", M, S, Z); out[q] = [M.astype(int).tolist(), S.astype(int).tolist(), Z.astype(int).tolist()]
    return out

def used():
    R = []
    for f, st in ((os.path.join(P, "speed", "data", "markets.csv"), 8), (os.path.join(P, "coins", "data", "markets.csv"), 9)):
        for r in csv.DictReader(open(f)):
            if r.get("coin", "BTC") == "BTC": R.append(dict(ticker=r["ticker"], date=r["date"], open_ts=int(r["open_ts"]), result=r["result"], source=r["source"], study=st))
    return R

def shard(i, n):
    import run8
    os.makedirs(RAW, exist_ok=True); mine = used()[i::n]; t0 = time.time()
    def one(m):
        for k in range(3):
            try: return {**{x: m[x] for x in ("ticker", "date", "study")}, "r": market(run8.kalshi_trades(m), m["result"] == "yes")}
            except Exception as e: err = repr(e)[:200]; time.sleep(5)
        return {"ticker": m["ticker"], "error": err}
    with gzip.open(os.path.join(RAW, f"t_{i:02d}.jsonl.gz"), "wt") as f, ThreadPoolExecutor(6) as ex:
        for j, r in enumerate(ex.map(one, mine), 1):
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
            if j % 100 == 0: print(f"{j}/{len(mine)} {time.time() - t0:.0f}s", flush=True)

def edge(rows):
    """Cents a contract over all contracts, with a standard error that treats each day as one piece."""
    d = {}
    for date, n, g in rows: x = d.setdefault(date, [0, 0.0]); x[0] += n; x[1] += g / 100
    N = sum(x[0] for x in d.values()); G = sum(x[1] for x in d.values())
    if not N: return dict(contracts=0)
    r = G / N; k = len(d); se = (sum((x[1] - r * x[0]) ** 2 for x in d.values()) * k / (k - 1)) ** .5 / N; return dict(contracts=N, edge=round(r, 3), se=round(se, 3))

def combine():
    R = [json.loads(l) for n in sorted(os.listdir(RAW)) for l in gzip.open(os.path.join(RAW, n), "rt")]; bad = [r for r in R if "error" in r]; R = [r for r in R if r.get("r")]; res = dict(markets=len(R), errors=len(bad), days=len({r["date"] for r in R}))
    for q in ("first", "last"):
        M = lambda a, b: edge([(r["date"], sum(x[0] for x in r["r"][q][0][a:b]), sum(x[1] for x in r["r"][q][0][a:b])) for r in R]); S = lambda j, a, b: edge([(r["date"], sum(x[0] for x in r["r"][q][j][a:b]), sum(x[1] for x in r["r"][q][j][a:b])) for r in R])
        e, l = M(1, 8), M(8, 14); o = dict(all=M(1, 14), early=e, late=l, by_minute={m: M(m, m + 1) for m in range(1, 14)}, bot=S(1, 0, 3), bot_buy1=S(1, 0, 1), bot_buy2=S(1, 1, 2), bot_buy3=S(1, 2, 3), same_side_again=S(2, 0, 1), after_a_switch=S(2, 1, 2))
        W = [(r["date"], r["r"][q][0]) for r in R]; day = {}
        for dt, x in W: z = day.setdefault(dt, [0, 0, 0, 0]); z[0] += sum(v[0] for v in x[1:8]); z[1] += sum(v[1] for v in x[1:8]) / 100; z[2] += sum(v[0] for v in x[8:]); z[3] += sum(v[1] for v in x[8:]) / 100
        u = [(z[3] - l["edge"] * z[2]) / l["contracts"] - (z[1] - e["edge"] * z[0]) / e["contracts"] for z in day.values()]; k = len(u); se = (sum(v * v for v in u) * k / (k - 1)) ** .5
        o["late_minus_early"] = dict(edge=round(l["edge"] - e["edge"], 3), se=round(se, 3), t=round((l["edge"] - e["edge"]) / se, 2)); o["by_study"] = {s: edge([(r["date"], sum(x[0] for x in r["r"][q][0]), sum(x[1] for x in r["r"][q][0])) for r in R if r["study"] == s]) for s in (8, 9)}; res[q] = o
    # against the totals the earlier studies saved, market by market
    T = {}
    i8 = {q: sim8.TESTS.index(("M3", D, q)) for q in ("first", "last")}
    for f in (os.path.join(P, "speed", "data", "totals.csv.gz"), os.path.join(P, "coins", "data", "totals.csv.gz")):
        for r in csv.DictReader(gzip.open(f, "rt")):
            for q in i8:
                if int(r["test"]) == i8[q]: T[r["ticker"], q] = (int(r["fills"]), round(float(r["profit"])))
    mis = sum((sum(x[0] for x in r["r"][q][0]), sum(x[1] for x in r["r"][q][0])) != T.get((r["ticker"], q), (0, 0)) for r in R for q in i8); res["markets_that_differ_from_the_earlier_studies"] = mis
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True); json.dump(res, open(os.path.join(HERE, "out", "look12.json"), "w"), indent=1)
    with gzip.open(os.path.join(HERE, "data", "markets12.jsonl.gz"), "wt") as f:
        for r in R: f.write(json.dumps(r, separators=(",", ":")) + "\n")
    print(json.dumps(res, indent=1))

def check():
    """A slow plain-Python version on made-up trades."""
    g = random.Random(4); n = 0
    for trial in range(40):
        tr = []; y = g.randint(3000, 9000) // 100 * 100; t = 0.0
        while t < 900:
            t += g.expovariate(4 if trial % 2 else .5); y = min(9600, max(400, y + g.choice((-100, 0, 0, 100)))); s = g.random() < .5; tr.append((t, y if s else y + 100 * g.randint(1, 6), s, 1.0))
        yes = g.random() < .5; tr = [x for x in tr if x[0] <= 900]; got = market(tr, yes)
        for q in ("first", "last"):
            mins = [[0, 0] for _ in range(14)]; slot = [[0, 0] for _ in range(3)]; z3 = [[0, 0], [0, 0]]; cool = {}; nxt, k, s0 = 60, 0, None
            for (t, p, s, _) in tr:
                if not 60 <= t <= 840: continue
                old = [x for x in tr if x[0] <= t - D]; b = next((x for x in reversed(old) if x[2]), None); a = next((x for x in reversed(old) if not x[2]), None)
                if not a or not b or t - D - a[0] > 5 or t - D - b[0] > 5 or not 0 < a[1] - b[1] <= 500: continue
                bid, pr = (b[1], p) if s else (10000 - a[1], 10000 - p)
                if not 6000 <= bid <= 9500 or not (pr < bid or pr == bid and q == "first"): continue
                w = (10000 if yes == s else 0) - bid
                if t - cool.get(s, -9e9) >= 1: cool[s] = t; m = min(13, int(t // 60)); mins[m][0] += 1; mins[m][1] += w; n += 1
                if k < 3 and t >= nxt:
                    slot[k][0] += 1; slot[k][1] += w
                    if k == 0: s0 = s
                    else: h = z3[0 if s == s0 else 1]; h[0] += 1; h[1] += w
                    k += 1; nxt = t + 180
            assert got[q] == [mins, slot, z3], (trial, q)
    print("slow version agrees on", n, "fills")

if __name__ == "__main__": {"shard": lambda: shard(int(sys.argv[2]), int(sys.argv[3])), "combine": combine, "check": check}[sys.argv[1]]()
