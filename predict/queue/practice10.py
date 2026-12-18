"""A look at the PRACTICE markets only: those that opened before the counted week (December 18, 2026 00:00 UTC). Refuses any counted market."""
import glob, json, os, sys
from multiprocessing import Pool
import sim10 as s, study10 as z

def one(p):
    t = os.path.basename(p)[:-3]; o = z.open_s(t)
    if o >= z.A: return None
    ev, whole = s.read(p)
    if not whole: return None
    r = z.result(t); can = s.cancels(ev); w = {}
    for v in s.VERSIONS:
        f, _ = s.run(ev, can, o * 1000, .25, v); w[v] = [len(f), sum((r == "yes") == (x[1] == "y") for x in f), sum(x[2] for x in f) / 100, sum(x[3] for x in f), sorted(x[3] for x in f)]
    return dict(t=t, open=o, result=r, rows=z.score(ev, o, r), w=w)

if __name__ == "__main__":
    with Pool() as p: ms = [m for m in p.map(one, sorted(glob.glob(os.path.join(sys.argv[1], "**", "*.gz"), recursive=True)), chunksize=1) if m]
    print("practice markets", len(ms)); assert all(m["open"] < z.A for m in ms)
    for d in s.DELAYS:
        for v in ("first", "last") + s.VERSIONS:
            n, a, b, k, h = z.add(ms, f"{v}|{d}"); pl = z.place(ms, v, d)
            print(f"d={d} {v:5} fills={n} orders={k} filled={n / k if k else 0:.2%} ahead_on_arrival={h / k if k else 0:.0f} move10={a / max(n, 1):+.2f}c settle={b / max(n, 1):+.2f}c total={b / 100:+.2f}$ place={pl if pl is None else round(pl, 2)}")
    for v in s.VERSIONS:
        n, w, c = (sum(m["w"][v][i] for m in ms) for i in range(3)); q = sorted(x for m in ms for x in m["w"][v][4]); print(v, "fills", n, "won", w, f"{w / max(n, 1):.1%}", "average price", round(c / max(n, 1), 1), "ahead when placed, filled orders: median", q[len(q) // 2] if q else None)
    for m in ms: print(m["t"], m["result"], {v: (m["rows"][v + "|0.25"][0], round(m["rows"][v + "|0.25"][2] / 100, 2)) for v in ("first", "last") + s.VERSIONS})
