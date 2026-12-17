"""Pretend orders against a recorded order book. Rules: predict/RULES.md (Measurement 10). Prices in hundredths of a cent, times in exchange milliseconds."""
import gzip, heapq, json
from collections import defaultdict
DELAYS, VERSIONS = (0.05, 0.25, 1.0), ("worst", "even", "best")

def p4(s): return int(round(float(s) * 10000))

def read(path):
    """Events in the order received: ("S", ms, yes, no) | ("B", ms, side, price, change) | ("T", ms, YES price, contracts, taker side, id)."""
    ev, whole = [], True
    for line in gzip.open(path, "rt"):
        c = line.split()
        if c[0] == "B": ev.append(("B", int(c[1]), c[3], p4(c[4]), float(c[5])))
        elif c[0] == "T": ev.append(("T", int(c[1]), p4(c[3]), float(c[4]), c[5], c[6]))
        elif c[0] == "S": a = json.loads(line[2 + len(c[1]) + 1:]); ev.append(("S", int(c[1]), a[0], a[1]))
        else: whole = False
    return ev, whole

def resting(tr):                      # side and price of the resting order in a trade: a taker on YES hits resting NO
    return ("n", 10000 - tr[2]) if tr[4] == "y" else ("y", tr[2])

def cancels(ev):
    """For each book decrease: how much of it no trade explains. In Kalshi's feed a trade and the decrease it causes carry the same millisecond
    (48,924 of 48,924 trades in the trial recording). Same size is matched first, then whatever is left at that price and millisecond."""
    left = defaultdict(list)
    for i, e in enumerate(ev):
        if e[0] == "B" and e[4] < 0: left[e[2], e[3], e[1]].append([-e[4], i])
    rest = []
    for e in ev:
        if e[0] != "T": continue
        L = left.get(resting(e) + (e[1],), [])
        for x in L:
            if abs(x[0] - e[3]) < 1e-6: x[0] = 0.0; break
        else: rest.append((L, e[3]))
    for L, need in rest:
        for x in L:
            u = min(need, x[0]); x[0] -= u; need -= u
    return {i: max(0.0, amt) for L in left.values() for amt, i in L}

class Book:
    def __init__(s): s.q = {"y": {}, "n": {}}; s.b = {"y": 0, "n": 0}; s.neg = 0
    def snap(s, y, n):
        for k, a in (("y", y), ("n", n)): s.q[k] = {p4(p): float(v) for p, v in a if float(v) > 0}; s.b[k] = max(s.q[k], default=0)
    def add(s, k, p, d):
        v = s.q[k].get(p, 0.0) + d
        if v < -0.005: s.neg += 1
        if v > 0.005: s.q[k][p] = v; s.b[k] = max(s.b[k], p)
        else:
            s.q[k].pop(p, None)
            if p == s.b[k]: s.b[k] = max(s.q[k], default=0)
    def target(s):
        y, n = s.b["y"], s.b["n"]
        if not y or not n: return None, None
        sp = 10000 - n - y; ok = 0 < sp <= 500
        return (y if ok and 6000 <= y <= 9500 else None), (n if ok and 6000 <= n <= 9500 else None)
    def mid(s): return (s.b["y"] + 10000 - s.b["n"]) / 2 if s.b["y"] and s.b["n"] else None

def run(ev, can, open_ms, d, version):
    """Returns fills [ms, side, price, contracts ahead on arrival] and arrivals [contracts ahead]."""
    D = int(round(d * 1000)); t0, t1 = open_ms + 60000, open_ms + 840000; bk = Book(); todo, seq = [], 0
    order = {"y": None, "n": None}; hold = {"y": 0, "n": 0}; now = {"y": None, "n": None}; fills, arr = [], []; lag = {"y": 0.0, "n": 0.0}; cur = -1      # lag: traded contracts already gone from the book whose trade message has not come yet. order = [price, ahead, ahead on arrival]
    def apply(upto):
        while todo and todo[0][0] <= upto:
            ms, _, k, p = heapq.heappop(todo)
            if ms < hold[k]: continue
            if not (t0 <= ms <= t1): p = None
            o = order[k]
            if o and o[0] == p: continue
            order[k] = None
            if p is None: continue
            other = bk.b["n" if k == "y" else "y"]
            if other and p >= 10000 - other: continue                                   # post-only: it would cross
            a = bk.q[k].get(p, 0.0); order[k] = [p, a, a]; arr.append(a)
    for i, e in enumerate(ev):
        ms = e[1]; apply(ms - 1)
        if ms > t1: break
        if ms != cur: cur = ms; lag["y"] = lag["n"] = 0.0
        if e[0] == "T":
            k, p = resting(e); o = order[k]
            if o and p == o[0]: lag[k] -= e[3]
            if o and (p < o[0] or p == o[0]):
                if p < o[0]: o[1] = -1.0
                else: o[1] -= e[3]
                if o[1] <= -1 + 1e-9:
                    fills.append((ms, k, o[0], o[2])); order[k] = None; hold[k] = ms + D; seq += 1; heapq.heappush(todo, (ms + D, seq, k, now[k]))
            continue
        if e[0] == "S": bk.snap(e[2], e[3])
        else:
            _, _, k, p, ch = e; o = order[k]; was = bk.q[k].get(p, 0.0); bk.add(k, p, ch); c = can.get(i, 0.0)
            if o and o[0] == p and ch < 0:
                before = was + lag[k]; lag[k] += -ch - c                                # before: contracts really waiting there before this change
                if c > 0 and o[1] > 0:
                    if version == "best": o[1] = max(0.0, o[1] - c)
                    elif version == "even": o[1] = max(0.0, o[1] - c * min(1.0, o[1] / before)) if before > 0 else 0.0
                    else: o[1] = max(0.0, min(o[1], before - c))
        for k, tg in zip("yn", bk.target()):
            if tg != now[k]: now[k] = tg; seq += 1; heapq.heappush(todo, (max(ms + D, t0), seq, k, tg))
    return fills, arr

def study8(ev, open_ms, d, last):
    """Study 8's M3 fills from the trades alone: [ms, side, price]."""
    tr = [(e[1] - open_ms, e[2], e[4] == "n") for e in ev if e[0] == "T"]; D = d * 1000; out = []; cool = {"y": -10 ** 9, "n": -10 ** 9}; S, B = [], []; import bisect
    for t, y, sell in tr: (S if sell else B).append((t, y))
    st, bt = [x[0] for x in S], [x[0] for x in B]
    def seen(L, T, x):
        j = bisect.bisect_right(T, x) - 1
        return L[j][1] if j >= 0 and x - T[j] <= 5000 else None
    for t, y, sell in tr:
        if not 60000 <= t <= 840000: continue
        b, a = seen(S, st, t - D), seen(B, bt, t - D)
        if b is None or a is None or not 0 < a - b <= 500: continue
        k, bid, p = ("y", b, y) if sell else ("n", 10000 - a, 10000 - y)
        if 6000 <= bid <= 9500 and (p < bid or (p == bid and not last)) and t - cool[k] >= 1000: cool[k] = t; out.append((t + open_ms, k, bid))
    return out

def mids(ev):
    bk = Book(); T, M = [], []
    for e in ev:
        if e[0] == "S": bk.snap(e[2], e[3])
        elif e[0] == "B": bk.add(*e[2:])
        else: continue
        T.append(e[1]); M.append(bk.mid())
    return T, M, bk
