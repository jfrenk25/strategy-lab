"""Study 14: Kalshi's 15-minute bitcoin market against the hourly strikes that close at the same second. Rules: predict/RULES.md (Study 14).
  python pair14.py check | trial | shard I N | combine
Prices are hundredths of a cent (10000 = $1). Times are seconds after the 15-minute market opened."""
import csv, datetime as dt, gzip, hashlib, json, os, random, sys, time
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, "raw"); OUT = os.path.join(HERE, "out")
sys.path[:0] = [os.path.join(HERE, "..", "speed"), os.path.join(HERE, "..", "weather")]
UTC, NY = dt.timezone.utc, ZoneInfo("America/New_York")
FIRST, LAST, SKIP = dt.date(2026, 1, 1), dt.date(2026, 12, 27), {"2026-03-01", "2026-10-01"}
SPEEDS = (0.25, 1.0); AGE, WAIT, GAP, MIN = 1.0, 3.0, 10.0, 100


def ts(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
def p4(v): return int(round(float(v) * 10000))
def fee(p): return 700.0 * (p / 1e4) * (1 - p / 1e4)
def sides(K, H): return (1, 0) if H >= K else (0, 1)          # which side of the 15-minute and of the hourly market to buy; 1 = YES


def pick(K, strikes):
    """Three strikes nearest at or above K and three nearest below, nearest to K first."""
    up = sorted(h for h in strikes if h >= K)[:3]; dn = sorted((h for h in strikes if h < K), reverse=True)[:3]
    return sorted(up + dn, key=lambda h: (abs(h - K), h))


# ------------------------------------------------------------------ Part A
def cost(side, q):
    """What a side costs at a quote (YES bid, YES ask), or None."""
    if q is None: return None
    v = q[1] if side else (None if q[0] is None else 10000 - q[0])
    return v if v is not None and 0 < v < 10000 else None


def minutes(K, q15, hourly):
    """Best gap after fees at the end of minutes 1 to 14; None where no pair has both quotes."""
    out = []
    for m in range(1, 15):
        best = None
        for H, h in hourly:
            a, b = sides(K, H); x, y = cost(a, q15.get(m)), cost(b, h["q"].get(m))
            if x is None or y is None: continue
            g = 10000 - x - y - fee(x) - fee(y)
            if best is None or g > best: best = g
        out.append(None if best is None else round(best, 2))
    return out


# ------------------------------------------------------------------ Part B
def buys(tr, side):
    """Trades in which a taker bought this side: times, prices, sizes. tr rows: time, YES price, taker bought YES, contracts."""
    L = [(t, y if side else 10000 - y, n) for t, y, yes, n in tr if yes == bool(side)]
    return [x[0] for x in L], [x[1] for x in L], [x[2] for x in L]


def triggers(a, b):
    """Every moment both last-bought prices are at most AGE old and leave MIN or more after fees."""
    (ta, pa, _), (tb, pb, _) = a, b; i = j = 0; out = []
    while i < len(ta) or j < len(tb):
        x = min(ta[i] if i < len(ta) else 1e9, tb[j] if j < len(tb) else 1e9)
        while i < len(ta) and ta[i] == x: i += 1
        while j < len(tb) and tb[j] == x: j += 1
        if x > 885: break
        if x < 10 or not i or not j or x - ta[i - 1] > AGE or x - tb[j - 1] > AGE: continue
        u, v = pa[i - 1], pb[j - 1]
        if 10000 - u - v - fee(u) - fee(v) >= MIN - 1e-9: out.append((x, u, v))
    return out


def fill(leg, arrive, limit):
    i = bisect_left(leg[0], arrive)
    return (leg[1][i], leg[2][i]) if i < len(leg[0]) and leg[0][i] <= arrive + WAIT and leg[1][i] <= limit else None


def orders(K, t15, y15, hourly, d):
    """Rows: time, pair rank, prices paid (None if not filled), smaller size, profit, gap seen."""
    legs = []; cand = []
    for r, (H, h) in enumerate(hourly):
        sa, sb = sides(K, H); a, b = buys(t15, sa), buys(h["t"], sb); legs.append((a, b, y15 == sa, h["yes"] == sb))
        cand += [(x, r, u, v) for x, u, v in triggers(a, b)]
    out = []; nxt = -1.0
    for x, r, u, v in sorted(cand):
        if x < nxt: continue
        nxt = x + GAP; a, b, wa, wb = legs[r]; f, g = fill(a, x + d, u), fill(b, x + d, v); pr = 0.0
        for z, w in ((f, wa), (g, wb)):
            if z: pr += (10000 if w else 0) - z[0] - fee(z[0])
        out.append([round(x, 3), r, f and f[0], g and g[0], min(f[1], g[1]) if f and g else 0, round(pr, 2), round(10000 - u - v - fee(u) - fee(v), 2)])
    return out


def hour(rec):
    """rec: K, yes, t, q for the 15-minute market; h = list of [strike, {yes, t, q}]."""
    ok = all((rec["yes"] == sides(rec["K"], H)[0]) or (h["yes"] == sides(rec["K"], H)[1]) for H, h in rec["h"])
    return dict(ok=ok, n15=len(rec["t"]), nh=[len(h["t"]) for _, h in rec["h"]], gap=minutes(rec["K"], rec["q"], rec["h"]), orders=[orders(rec["K"], rec["t"], rec["yes"], rec["h"], d) for d in SPEEDS])


# ------------------------------------------------------------------ download
def fetch(close):
    import fetch_weather as fw
    c = int(close.timestamp()); o = c - 900; e = close.astimezone(NY); base = f"{e:%y%b%d%H}".upper()
    def event(et):
        for p in ("/historical/markets", "/markets"):
            L = [m for m in fw.paged(p, {"event_ticker": et, "limit": 1000}, "markets") if ts(m["close_time"]) == c]
            if L: return L, p.startswith("/hist")
        return [], False
    A, ha = event("KXBTC15M-" + base + "00"); B, hb = event("KXBTCD-" + base)
    A = [m for m in A if ts(m["open_time"]) == o and m.get("floor_strike") is not None]
    B = {float(m["floor_strike"]): m for m in B if m.get("strike_type") == "greater" and m.get("floor_strike") is not None}
    if len(A) != 1 or not B: return {"skip": "one of the markets is missing"}
    a = A[0]; K = round(float(a["floor_strike"]), 2); hs = pick(K, B)
    if a.get("result") not in ("yes", "no") or any(B[h].get("result") not in ("yes", "no") for h in hs): return {"skip": "no result"}
    def data(m, hist, series):
        t = m["ticker"]; tr = []; ids = set()
        for x in fw.paged("/historical/trades" if hist else "/markets/trades", {"ticker": t, "limit": 1000, "min_ts": o, "max_ts": c + 1}, "trades"):
            if x["trade_id"] in ids or x.get("is_block_trade"): continue
            ids.add(x["trade_id"]); z = ts(x["created_time"]) - o
            if 0 <= z <= 900: tr.append((round(z, 6), p4(fw.dollars(x, "yes_price")), (x.get("taker_outcome_side") or x.get("taker_side")) == "yes", fw.fp(x, "count")))
        tr = tr[::-1]; tr.sort(key=lambda r: r[0])
        cp = f"/historical/markets/{t}/candlesticks" if hist else f"/series/{series}/markets/{t}/candlesticks"
        q = {}
        for x in (fw.get(fw.KALSHI + cp, {"start_ts": o, "end_ts": c, "period_interval": 1}) or {}).get("candlesticks") or []:
            k = (x["end_period_ts"] - o) / 60; u, v = fw.dollars(x.get("yes_bid") or {}, "close"), fw.dollars(x.get("yes_ask") or {}, "close")
            if 1 <= k <= 14 and k == int(k): q[int(k)] = [None if u is None else p4(u), None if v is None else p4(v)]
        return {"yes": int(m["result"] == "yes"), "t": tr, "q": q}
    r = data(a, ha, "KXBTC15M")
    return dict(K=K, **r, h=[[h, data(B[h], hb, "KXBTCD")] for h in hs])


def closes():
    d = dt.datetime.combine(FIRST, dt.time(), UTC) + dt.timedelta(hours=1); end = dt.datetime.combine(LAST, dt.time(), UTC) + dt.timedelta(days=1)
    out = []
    while d <= end:
        o = d - dt.timedelta(minutes=15)
        if o.date().isoformat() not in SKIP: out.append(d)
        d += dt.timedelta(hours=1)
    return out
def key(c): return c.strftime("%Y-%m-%dT%H")
def sample(cs): return {key(c) for c in sorted(cs, key=lambda c: hashlib.sha256(("raw14" + key(c)).encode()).hexdigest())[:24]}


def safe(c):
    for k in range(4):
        try: return fetch(c)
        except Exception as e:
            if k == 3: return {"error": repr(e)[:200]}
            time.sleep(5 * (k + 1))


def shard(i, n):
    cs = closes(); keep = sample(cs); mine = cs[i::n]; os.makedirs(RAW, exist_ok=True); t0 = time.time()
    def one(c):
        r = safe(c); base = {"hour": key(c), "date": (c - dt.timedelta(minutes=15)).date().isoformat()}
        if "K" not in r: return dict(base, **r)
        x = dict(base, **hour(r))
        if key(c) in keep: x["raw"] = r
        return x
    with gzip.open(os.path.join(RAW, f"s_{i:02d}.jsonl.gz"), "wt") as f, ThreadPoolExecutor(5) as ex:
        for j, r in enumerate(ex.map(one, mine), 1):
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
            if j % 25 == 0: print(f"{j}/{len(mine)} {time.time() - t0:.0f}s", flush=True)


def trial():
    """Two excluded days: counts only. No gap, order or profit is shown."""
    tot = dict(hours=0, bad_pair=0, trades=0, minutes_with_quotes=0, skipped=0, errors=0); t0 = time.time()
    for day in sorted(SKIP):
        for h in (1, 5, 11, 16, 20, 23):
            c = dt.datetime.fromisoformat(day + "T00:00:00+00:00") + dt.timedelta(hours=h); r = safe(c)
            if "K" not in r: tot["errors" if "error" in r else "skipped"] += 1; print(key(c), r); continue
            x = hour(r); tot["hours"] += 1; tot["bad_pair"] += not x["ok"]; tot["trades"] += x["n15"] + sum(x["nh"]); q = sum(g is not None for g in x["gap"]); tot["minutes_with_quotes"] += q
            print(key(c), "pairs", len(r["h"]), "trades", x["n15"], x["nh"], "minutes with quotes", q, "candles", len(r["q"]), [len(h["q"]) for _, h in r["h"]], f"{time.time() - t0:.0f}s")
    print(json.dumps(tot))


# ------------------------------------------------------------------ results
def summary(R, bar):
    import pandas as pd, study8
    study8.BAR = bar; rows = [(r["date"], m + 1, g) for r in R for m, g in enumerate(r["gap"]) if g is not None]
    g = pd.DataFrame(rows, columns=["date", "minute", "gap"]); share = lambda x: dict(minutes=len(x), above_0=round(100 * float((x > 0).mean()), 3), cent_or_more=round(100 * float((x >= 100).mean()), 3))
    A = share(g.gap); A["quantiles_cents"] = {q: round(float(g.gap.quantile(q)) / 100, 2) for q in (.01, .5, .9, .99, .999)}; pos = g.gap[g.gap > 0]
    A["average_when_above_0_cents"] = round(float(pos.mean()) / 100, 2) if len(pos) else None; A["largest_cents"] = round(float(g.gap.max()) / 100, 2)
    hrs = [[x for x in r["gap"] if x is not None] for r in R]; A["hours_with_above_0"] = round(100 * sum(any(x > 0 for x in h) for h in hrs) / len(R), 2); A["hours_with_cent_or_more"] = round(100 * sum(any(x >= 100 for x in h) for h in hrs) / len(R), 2)
    nx = [r["gap"][m + 1] for r in R for m in range(13) if r["gap"][m] is not None and r["gap"][m] >= 100 and r["gap"][m + 1] is not None]; A["cent_or_more_still_there_next_minute"] = dict(cases=len(nx), share=round(100 * sum(x >= 100 for x in nx) / len(nx), 1) if nx else None)
    A["by_month"] = {k: share(x.gap) for k, x in g.groupby(g.date.str[:7])}; A["by_minute"] = {int(k): share(x.gap) for k, x in g.groupby("minute")}
    B = {}
    for s, d in enumerate(SPEEDS):
        O = [(r["date"], o) for r in R for o in r["orders"][s]]
        x = pd.DataFrame([dict(date=a, orders=1, fills=int(o[2] is not None or o[3] is not None), contracts=(o[2] is not None) + (o[3] is not None), profit=o[5]) for a, o in O], columns=["date", "orders", "fills", "contracts", "profit"])
        v, _ = study8.verdict(x); v = v or dict(verdict="FAIL", reason="almost no orders", orders=len(O))
        full = [o for _, o in O if o[2] is not None and o[3] is not None]; one = [o for _, o in O if (o[2] is None) != (o[3] is None)]
        v.update(both=len(full), one=len(one), neither=len(O) - len(full) - len(one), dollars_total=round(sum(o[5] for _, o in O) / 1e4, 2), dollars_full_pairs=round(sum(o[5] for o in full) / 1e4, 2), dollars_single_sides=round(sum(o[5] for o in one) / 1e4, 2), average_gap_seen_cents=round(sum(o[6] for _, o in O) / len(O) / 100, 2) if O else None,
                 median_smaller_size=float(pd.Series([o[4] for o in full]).median()) if full else None, by_month={k: round(float(z.profit.sum()) / 1e4, 2) for k, z in x.groupby(x.date.str[:7])})
        B[str(d)] = v
    return dict(bar=round(bar, 3), hours=len(R), A=A, B=B)


def combine():
    from statistics import NormalDist
    o = os.path.join(OUT, "study14_result.json")
    if os.path.exists(o): sys.exit("Study 14 has already run. One run only.")
    R = [json.loads(l) for n in sorted(os.listdir(RAW)) for l in gzip.open(os.path.join(RAW, n), "rt")]; R.sort(key=lambda r: r["hour"])
    err = [r for r in R if "error" in r]; sk = [r for r in R if "skip" in r]; G = [r for r in R if "gap" in r]; bad = [r["hour"] for r in G if not r["ok"]]
    print("hours", len(R), "used", len(G), "skipped", len(sk), "errors", len(err), "pairs where nobody won", bad[:10])
    os.makedirs(OUT, exist_ok=True); os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    with gzip.open(os.path.join(HERE, "data", "raw24.json.gz"), "wt") as f: json.dump({r["hour"]: r["raw"] for r in G if "raw" in r}, f, separators=(",", ":"))
    with gzip.open(os.path.join(HERE, "data", "hours.jsonl.gz"), "wt") as f:
        for r in R: r.pop("raw", None); f.write(json.dumps(r, separators=(",", ":")) + "\n")
    if bad or len(err) > 0.02 * len(R): sys.exit("Stopped: a pairing mistake or too many download errors. No result was computed.")
    res = summary(G, NormalDist().inv_cdf(1 - 0.01 / 100)); res.update(skipped=len(sk), errors=len(err)); json.dump(res, open(o, "w"), indent=1, default=float); print(json.dumps(res, indent=1, default=float))


# ------------------------------------------------------------------ checks on made-up data
def made_up(g, bias, days=70, spread=100):
    """Two markets on one random walk, priced from the true chance. The hourly market can be wrong by `bias` in the direction that opens a gap."""
    import math
    N = lambda z: .5 * math.erfc(-z / 2 ** .5); R = []
    for n in range(days * 6):
        sg = 2.0; w = [0.0]
        for _ in range(900): w.append(w[-1] + g.gauss(0, sg))
        avg = sum(w[841:901]) / 60; K = round(g.uniform(-50, 50), 2); strikes = [100 * i - .01 for i in range(-5, 6)]; hs = pick(K, strikes)
        def mkt(H, off, rate):
            tr = []; q = {}; t = 0.0
            def ch(s):
                s = int(s); left = 900 - s
                if left > 60: return N((w[s] - H) / (sg * math.sqrt(left - 40)))
                return N((sum(w[841:s + 1]) + w[s] * left - 60 * H) / (sg * math.sqrt(max(left, 1) ** 3 / 3)))
            def quote(s): m = 1e4 * (ch(s) + off); b = int((m - spread / 2) // 100 * 100); return min(9800, max(100, b)), min(9900, max(200, b + spread))
            while True:
                t += g.expovariate(rate)
                if t > 899: break
                b, a = quote(t); y = g.random() < .5; tr.append((round(t, 6), a if y else b, y, 5.0))
            for m in range(1, 15): q[m] = list(quote(60 * m))
            return {"yes": int(avg >= H if H == K else avg > H), "t": tr, "q": q}
        r = dict(K=K, **mkt(K, 0, 6.0), h=[[h, mkt(h, bias if h >= K else -bias, 3.0)] for h in hs]); x = hour(r); assert x["ok"]
        R.append(dict(hour=f"{n}", date=(dt.date(2026, 1, 1) + dt.timedelta(days=n // 6)).isoformat(), **x, raw=r))
    return R


def check():
    assert sides(100, 100) == (1, 0) and sides(100, 99.99) == (0, 1)
    assert sorted(pick(100.5, [100, 200, 300, 400, 0, -100, -200])) == [-100, 0, 100, 200, 300, 400]
    # H above K: buy 15-minute YES at 40c and hourly NO at 100 - 55 = 45c. Fees 1.68 + 1.7325. Gap 15 - 3.4125 = 11.5875 cents.
    h = [[200.0, {"yes": 0, "q": {1: [5500, 5600]}, "t": [(20.0, 5500, False, 7), (20.5, 5500, False, 3), (21.0, 5500, False, 2)]}]]
    r = dict(K=100.0, yes=1, q={1: [3900, 4000]}, t=[(20.2, 4000, True, 9), (20.6, 4000, True, 4), (21.5, 4100, True, 1)], h=h); x = hour(r)
    assert abs(x["gap"][0] - 1158.75) < .02 and x["gap"][1:] == [None] * 13, x["gap"]
    a, b = x["orders"]                                          # trigger at 20.2; at 0.25 s both sides fill; at 1 s the YES side has moved to 41c
    assert a == [[20.2, 0, 4000, 4500, 3, round(20000 - 8500 - fee(4000) - fee(4500), 2), 1158.75]], a
    assert b[0][2] is None and b[0][3] is None, b
    r["h"][0][1]["t"] = [(20.0, 5500, False, 7), (22.0, 5500, False, 2)]; b = hour(r)["orders"][1]; assert b[0][2] is None and b[0][3] == 4500 and abs(b[0][5] - (5500 - fee(4500))) < .02, b
    r["h"][0][1]["t"] = [(18.0, 5500, False, 7)]; assert hour(r)["orders"] == [[], []]                                 # a price older than 1 second is not used
    r["h"] = [[50.0, {"yes": 1, "q": {1: [5500, 5600]}, "t": []}]]; assert abs(hour(r)["gap"][0] - (10000 - 6100 - 5600 - fee(6100) - fee(5600))) < .02      # H below K: NO at 61c and YES at 56c
    import verify14; tot = 0
    fair, gappy = made_up(random.Random(1), 0), made_up(random.Random(2), .1)
    for R in (fair, gappy):
        for r in R[::4]:
            v = verify14.rebuild(json.loads(json.dumps(r["raw"]))); assert v["gap"] == r["gap"] and v["orders"] == r["orders"], (v, {k: r[k] for k in ("gap", "orders")}); tot += len(r["orders"][0])
    f, l = summary(fair, 3.719), summary(gappy, 3.719)
    for n, s in (("fair", f), ("planted gap", l)): print(n, "above 0:", s["A"]["above_0"], "%", {k: {z: v.get(z) for z in ("orders", "both", "one", "avg", "t", "verdict")} for k, v in s["B"].items()})
    assert f["A"]["cent_or_more"] == 0 and all(v["verdict"] == "FAIL" for v in f["B"].values()) and l["A"]["above_0"] > 1 and l["B"]["0.25"]["verdict"] == "PASS"
    print("second program agrees on", tot, "orders; hand-built cases pass; the fair market fails and the planted gap is found")


if __name__ == "__main__": {"check": check, "trial": trial, "shard": lambda: shard(int(sys.argv[2]), int(sys.argv[3])), "combine": combine}[sys.argv[1]]()
