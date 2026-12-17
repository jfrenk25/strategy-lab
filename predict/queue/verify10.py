"""A second program for Measurement 10, written a different way: it steps through time one order at a time and shares no code with sim10.py.
python verify10.py DIR N  -> compares fills with sim10 on N markets (0.25 s, all three versions). Prints agreement only, no scores."""
import glob, gzip, json, os, random, sys
from decimal import Decimal as X

def load(path):
    E = []
    with gzip.open(path, "rt") as f:
        for l in f:
            if l[0] == "S": _, r, js = l.split(" ", 2); E.append((int(r), "S", json.loads(js)))
            elif l[0] == "B": _, ms, _, k, p, c = l.split(); E.append((int(ms), "B", k, X(p), X(c)))
            elif l[0] == "T": _, ms, _, p, c, tk, _ = l.split(); E.append((int(ms), "T", "n" if tk == "y" else "y", 1 - X(p) if tk == "y" else X(p), X(c)))
    return E

def verify(E, start, delay, how):
    # 1. which decreases are cancellations
    groups = {}
    for i, e in enumerate(E):
        if e[1] == "T" or (e[1] == "B" and e[4] < 0): groups.setdefault((e[0], e[2], e[3]), ([], []))[e[1] == "T"].append((i, abs(e[4])))
    cancel = {}
    for decs, trs in groups.values():
        trs = [q for _, q in trs]; open_ = []
        for i, q in decs:
            if q in trs: trs.remove(q); cancel[i] = X(0)
            else: open_.append((i, q))
        need = sum(trs)
        for i, q in open_: u = min(q, need); need -= u; cancel[i] = q - u
    real = {}                                        # contracts truly waiting before each decrease: the trade message may come after its book change
    for (ms, k, p), (decs, trs) in groups.items():
        both = sorted([(i, "T", q) for i, q in trs] + [(i, "B", q) for i, q in decs]); gap = X(0)
        for i, w, q in both:
            if w == "T": gap -= q
            else: real[i] = gap; gap += q - cancel[i]
    # 2. the wanted price after every event, then a schedule of price changes, then the orders
    book = {"y": {}, "n": {}}; want = {"y": [], "n": []}; states = []
    for ix, e in enumerate(E):
        if e[1] == "S": book = {k: {X(p): X(q) for p, q in a if X(q) > 0} for k, a in zip("yn", e[2])}
        elif e[1] == "B":
            q = book[e[2]].get(e[3], X(0)) + e[4]; book[e[2]][e[3]] = q
            if q <= X("0.005"): del book[e[2]][e[3]]
        if e[1] != "T":
            y, n = (max(book[k], default=None) for k in "yn"); good = y is not None and n is not None and 0 < 1 - y - n <= X("0.05")
            for k, b in (("y", y), ("n", n)):
                w = b if good and X("0.60") <= b <= X("0.95") else None
                if not want[k] or want[k][-1][1] != w: want[k].append((e[0], w, ix))
    D = int(delay * 1000); fills = []
    for side in "yn":
        other = "n" if side == "y" else "y"; book = {"y": {}, "n": {}}; early = [w for ms, w, _ in want[side] if ms + D < start + 60000]; plan = [(start + 60000, w) for w in early[-1:]] + [(ms + D, w) for ms, w, _ in want[side] if ms + D >= start + 60000]; j = 0; seen = None; price = ahead = None; blocked = 0; wake = None; hist = want[side]; h = 0; cur = None
        for i, e in enumerate(E):
            due = []
            if wake is not None and wake[0] <= e[0] - 1: due.append(wake); wake = None
            while j < len(plan) and plan[j][0] <= e[0] - 1: due.append(plan[j]); j += 1
            for ms, w in sorted(due, key=lambda z: z[0]):
                if ms < blocked: continue
                if ms > start + 840000: w = None
                if price is not None and w == price: continue
                price = None
                if w is None: continue
                o = max(book[other], default=None)
                if o is not None and w >= 1 - o: continue
                price, ahead, came = w, book[side].get(w, X(0)), book[side].get(w, X(0))
            if e[0] > start + 840000: break
            if e[1] == "T":
                if price is not None and e[2] == side and e[3] <= price:
                    if e[3] < price or ahead - e[4] <= -1: fills.append((e[0], side, int(price * 10000))); price = None; blocked = e[0] + D; wake = (e[0] + D, cur)
                    else: ahead -= e[4]
            elif e[1] == "S": book = {k: {X(p): X(q) for p, q in a if X(q) > 0} for k, a in zip("yn", e[2])}
            else:
                was = book[e[2]].get(e[3], X(0)); q = was + e[4]; book[e[2]][e[3]] = q
                if q <= X("0.005"): del book[e[2]][e[3]]; q = X(0)
                c = cancel.get(i, X(0))
                if price is not None and e[2] == side and e[3] == price and c > 0 and ahead > 0:
                    line = was + real[i]; ahead = max(X(0), {"best": ahead - c, "worst": min(ahead, line - c), "even": ahead - c * min(X(1), ahead / line) if line > 0 else X(0)}[how])
            while h < len(hist) and hist[h][2] <= i:
                cur = hist[h][1]; h += 1
    return sorted(fills)

if __name__ == "__main__":
    import sim10 as s, study10
    F = sorted(glob.glob(os.path.join(sys.argv[1], "**", "*.gz"), recursive=True)); F = random.Random(1).sample(F, min(int(sys.argv[2]), len(F))); n = same = 0
    for f in F:
        try: ev, whole = s.read(f)
        except Exception: continue
        if not whole: continue
        o = study10.open_s(os.path.basename(f)[:-3]) * 1000; E = load(f); c = s.cancels(ev)
        for v in s.VERSIONS:
            a = {(x[0], x[1], x[2]) for x in s.run(ev, c, o, .25, v)[0]}; b = set(verify(E, o, .25, v)); n += len(a | b); same += len(a & b)
    print("the two programs agree on", f"{same / max(n, 1):.2%}", "of fills" if n else "(nothing to compare)")
