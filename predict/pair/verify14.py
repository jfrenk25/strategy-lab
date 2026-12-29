"""Second program for Study 14, written from the rules text and sharing no code with pair14.py. python verify14.py"""
import gzip, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
def F(p): return 0.07 * p * (10000 - p) / 10000
def rebuild(r):
    K = r["K"]; pairs = []
    for H, h in r["h"]:
        up = H >= K                                                      # up: 15-minute YES + hourly NO
        side = lambda tr, yes: [[t, p if yes else 10000 - p, n] for t, p, took_yes, n in tr if bool(took_yes) is yes]
        pairs.append(dict(up=up, h=h, A=side(r["t"], up), B=side(h["t"], not up), winA=bool(r["yes"]) is up, winB=bool(h["yes"]) is (not up)))
    gap = []
    for m in range(1, 15):
        c = []
        for p in pairs:
            q, z = (x["q"].get(str(m)) for x in (r, p["h"]))
            if not q or not z: continue
            yes, no = (q[1], z[0]) if p["up"] else (z[1], q[0])         # the YES we buy costs its ask, the NO costs 1 - bid
            if yes is None or no is None or not 0 < yes < 10000 or not 0 < no < 10000: continue
            c.append(no - yes - F(yes) - F(10000 - no))
        gap.append(round(max(c), 2) if c else None)
    orders = []
    see = []
    for k, p in enumerate(pairs):
        ev = sorted([(x[0], 0, i) for i, x in enumerate(p["A"])] + [(x[0], 1, i) for i, x in enumerate(p["B"])]); last = [None, None]
        for n, (t, w, i) in enumerate(ev):
            last[w] = (p["A"], p["B"])[w][i]
            if n + 1 < len(ev) and ev[n + 1][0] == t: continue
            if 10 <= t <= 885 and all(last) and all(t - q[0] <= 1.0 for q in last):
                left = 10000 - sum(q[1] + F(q[1]) for q in last)
                if left >= 100 - 1e-9: see.append((t, k, last[0][1], last[1][1], left))
    see.sort()
    for d in (0.25, 1.0):
        L = []; prev = None
        for t, k, a, b, left in see:
            if prev is not None and t < prev + 10: continue
            prev = t; got = []
            for tr, lim, win in ((pairs[k]["A"], a, pairs[k]["winA"]), (pairs[k]["B"], b, pairs[k]["winB"])):
                x = next((q for q in tr if q[0] >= t + d), None); got.append((x, win) if x and x[0] <= t + d + 3 and x[1] <= lim else None)
            pr = sum(10000 * g[1] - g[0][1] - F(g[0][1]) for g in got if g)
            L.append([round(t, 3), k, got[0] and got[0][0][1], got[1] and got[1][0][1], min(got[0][0][2], got[1][0][2]) if all(got) else 0, round(pr, 2), round(left, 2)])
        orders.append(L)
    return dict(gap=gap, orders=orders)
def near(a, b): return a == b or (isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) < .02) or (isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and all(map(near, a, b)))
if __name__ == "__main__":
    raw = json.load(gzip.open(os.path.join(HERE, "data", "raw24.json.gz"), "rt")); H = {}
    for l in gzip.open(os.path.join(HERE, "data", "hours.jsonl.gz"), "rt"): r = json.loads(l); H[r["hour"]] = r
    same = []
    for h, x in raw.items(): z = rebuild(x); same.append(near(z["gap"], H[h]["gap"]) and near(z["orders"], H[h]["orders"]))
    print("hours", len(same), "matching", sum(same), "orders", sum(len(H[h]["orders"][0]) for h in raw), "minutes", sum(g is not None for h in raw for g in H[h]["gap"]))
