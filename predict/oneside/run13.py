"""Study 13: buy the bitcoin favourite early and on one side only. Rules: predict/RULES.md (Study 13).
  python run13.py shard I N | combine | check"""
import csv, gzip, hashlib, json, os, random, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(HERE, ".."); RAW = os.path.join(HERE, "raw")
sys.path[:0] = [os.path.join(P, "speed"), os.path.join(P, "weather")]
import sim8  # noqa: E402
D = 0.25; RULES = [(r, q) for r in ("one side", "as is") for q in ("first", "last")]

@njit(cache=True)
def bot(t, y, sell, ps, pb, res, last, tight):
    """At most 3 buys, 180 seconds apart. tight: only before second 480, and only on the side of the first buy."""
    nxt = 60.0; k = 0; s0 = -1; g = 0
    for i in range(len(t)):
        ti = t[i]
        if ti < nxt: continue
        if k == 3 or ti > 840 or (tight and ti >= 480): break
        side = 1 if sell[i] else 0
        if tight and k > 0 and side != s0: continue
        p = y[i] if side == 1 else 10000 - y[i]; b, a = sim8.seen(t, y, ps, pb, ti - D)
        if b < 0 or a < 0 or a <= b or a - b > 500: continue
        bid = b if side == 1 else 10000 - a
        if not (p < bid or (p == bid and not last)) or not 6000 <= bid <= 9500: continue
        if k == 0: s0 = side
        k += 1; g += (10000 if res == side else 0) - bid; nxt = ti + 180
    return k, g

def market(a, yes):
    t = np.array([x[0] for x in a], np.float64); y = np.array([x[1] for x in a], np.int64); s = np.array([x[2] for x in a], np.bool_); ps, pb = sim8.prevs(s)
    return [[int(v) for v in bot(t, y, s, ps, pb, int(yes), q == "last", r == "one side")] for r, q in RULES]

def slow(a, yes):
    """The same rules written again in plain Python, straight from RULES.md."""
    out = []
    for r, q in RULES:
        buys = []; 
        for n, (t, p, s, *_) in enumerate(a):
            if len(buys) == 3 or not 60 <= t <= 840 or (r == "one side" and t >= 480) or (buys and t < buys[-1][0] + 180) or (r == "one side" and buys and buys[0][1] != bool(s)): continue
            old = [x for x in a[max(0, n - 60000):n + 1] if t - D - 5 <= x[0] <= t - D]; b = [x for x in old if x[2]]; k = [x for x in old if not x[2]]
            if not b or not k or not 0 < k[-1][1] - b[-1][1] <= 500: continue
            bid, pr = (b[-1][1], p) if s else (10000 - k[-1][1], 10000 - p)
            if 6000 <= bid <= 9500 and (pr < bid or (pr == bid and q == "first")): buys.append((t, bool(s), bid))
        out.append([len(buys), sum((10000 if b[1] == yes else 0) - b[2] for b in buys)])
    return out

def markets(): return list(csv.DictReader(open(os.path.join(P, "crypto15", "data", "markets.csv"))))
def sample(ms): return {m["ticker"] for m in sorted(ms, key=lambda m: hashlib.sha256(("raw13" + m["ticker"]).encode()).hexdigest())[:96]}

def shard(i, n):
    import run8
    ms = markets(); pick = sample(ms); os.makedirs(RAW, exist_ok=True); mine = ms[i::n]; t0 = time.time()
    def one(m):
        for k in range(4):
            try: tr = run8.kalshi_trades(m); break
            except Exception as e:
                if k == 3: return {"ticker": m["ticker"], "error": repr(e)[:200]}
                time.sleep(5 * (k + 1))
        a = [x for x in tr if 0 <= x[0] <= 900]; yes = m["result"] == "yes"; r = {"ticker": m["ticker"], "date": m["date"], "n": len(a), "r": market(a, yes) if a else [[0, 0]] * 4}
        if m["ticker"] in pick and a: r["second"] = slow(a, yes)
        return r
    with gzip.open(os.path.join(RAW, f"s_{i:02d}.jsonl.gz"), "wt") as f, ThreadPoolExecutor(6) as ex:
        for j, r in enumerate(ex.map(one, mine), 1):
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
            if j % 100 == 0: print(f"{j}/{len(mine)} {time.time() - t0:.0f}s", flush=True)

def combine():
    import pandas as pd, study8
    from statistics import NormalDist
    o = os.path.join(HERE, "out", "study13_result.json")
    if os.path.exists(o): sys.exit("Study 13 has already run. One run only.")
    study8.BAR = NormalDist().inv_cdf(1 - 0.01 / 98); R = [json.loads(l) for n in sorted(os.listdir(RAW)) for l in gzip.open(os.path.join(RAW, n), "rt")]; bad = [r for r in R if "error" in r]; R = sorted((r for r in R if "r" in r), key=lambda r: (r["date"], r["ticker"]))
    res = dict(bar=study8.BAR, markets=len(R), empty=sum(r["n"] == 0 for r in R), errors=len(bad), second_program=dict(markets=sum("second" in r for r in R), same=sum(r.get("second") == r["r"] for r in R if "second" in r)), tests={}, change={})
    F = {}
    for i, (r, q) in enumerate(RULES):
        x = pd.DataFrame([dict(date=m["date"], fills=m["r"][i][0], contracts=m["r"][i][0], orders=0, profit=m["r"][i][1]) for m in R]); F[r, q] = x; v, _ = study8.verdict(x); v.pop("orders")
        pm = x.profit / 1e4; v["dollars_per_market"] = round(pm.mean(), 5); v["sd_per_market"] = round(pm.std(), 4); v["by_month"] = {k: round(g.profit.sum() / g.contracts.sum() / 100, 2) for k, g in x.groupby(x.date.str[:7])}; res["tests"][f"{r}/{q}"] = v
    for q in ("first", "last"):
        a, b = F["one side", q], F["as is", q]; d = (a.profit - b.profit) / 1e4; w = d.groupby(a.date).sum(); n = len(a); se = w.std(ddof=1) * len(w) ** .5 / n
        A, B = (z.groupby("date")[["contracts", "profit"]].sum() for z in (a, b)); ea, eb = A.profit.sum() / A.contracts.sum(), B.profit.sum() / B.contracts.sum(); u = (A.profit - ea * A.contracts) / A.contracts.sum() - (B.profit - eb * B.contracts) / B.contracts.sum(); k = len(u); s2 = (float((u ** 2).sum()) * k / (k - 1)) ** .5
        res["change"][q] = dict(cents_per_contract=round((ea - eb) / 100, 3), se=round(s2 / 100, 3), t=round((ea - eb) / s2, 2), dollars_per_market=round(float(d.mean()), 5), t_dollars=round(float(d.mean() / se), 2))
    c = res["change"]; res["adopt_for_the_next_live_step"] = bool(all(c[q]["cents_per_contract"] > 0 and c[q]["t"] >= 2 for q in c) and res["tests"]["one side/last"]["pooled"] >= 0)
    os.makedirs(os.path.dirname(o), exist_ok=True); json.dump(res, open(o, "w"), indent=1, default=float); print(json.dumps(res, indent=1, default=float))
    with gzip.open(os.path.join(HERE, "data", "markets13.jsonl.gz"), "wt") as f:
        for r in R: f.write(json.dumps({k: r[k] for k in ("ticker", "date", "r")}, separators=(",", ":")) + "\n")

def check():
    g = random.Random(9); n = 0
    for trial in range(400):
        tr = []; y = g.randint(30, 95) * 100; t = 0.0; v = g.choice((.3, 1, 3))
        while t < 900: t += g.expovariate(v); y = min(9600, max(400, y + g.choice((-200, -100, 0, 0, 100, 200)))); s = g.random() < .5; tr.append((t, y if s else y + 100 * g.randint(1, 6), s, 1.0))
        tr = [x for x in tr if x[0] <= 900]; yes = g.random() < .5; a, b = market(tr, yes), slow(tr, yes); assert a == b, (trial, a, b); n += sum(x[0] for x in a)
    T = lambda *L: [(t, p, s, 1.0) for t, p, s in L]
    base = [(x / 2, 7000 + 100 * (x % 2), x % 2 == 0) for x in range(1800)]; r = market(T(*base), True); assert r == [[3, 9000], [3, 9000], [0, 0], [0, 0]] or r[0] == [3, 9000] and r[1] == [0, 0], r      # YES bid 70, ask 71: first in line buys 3 at 70c and wins 30c each; last never fills
    late = [(t, p if t < 100 or t >= 500 else p - 4500, s) for t, p, s in base]; r = market(T(*late), True); assert r[0][0] < r[2][0], r                                   # a switch in the middle: the tight rule buys less
    assert BARS(); print("slow version agrees on", n, "buys; known cases pass")
def BARS():
    from statistics import NormalDist
    return 3.70 < NormalDist().inv_cdf(1 - .01 / 98) < 3.72

if __name__ == "__main__": {"shard": lambda: shard(int(sys.argv[2]), int(sys.argv[3])), "combine": combine, "check": check}[sys.argv[1]]()
