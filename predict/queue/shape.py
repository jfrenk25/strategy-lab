"""How Kalshi's feed pairs a trade with the book change it causes. Counts only: no fills, no scores."""
import glob, os, sys
from collections import Counter, defaultdict
import sim10 as s
for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw", "*.gz"))):
    ev, _ = s.read(f); D, TR = defaultdict(list), defaultdict(list)
    for i, e in enumerate(ev):
        if e[0] == "B" and e[4] < 0: D[e[2], e[3]].append((e[1], -e[4], i))
        elif e[0] == "T": TR[s.resting(e) + (e[1],)].append((e[3], i))
    c = Counter(); lag = Counter(); order = Counter(); ex = []
    for (k, p, ms), L in TR.items():
        v = sum(x[0] for x in L); c["groups"] += 1; same = [x for x in D[k, p] if x[0] == ms]
        if same:
            w = sum(x[1] for x in same); c["same ms, same size" if abs(w - v) < .01 else "same ms, bigger change" if w > v else "same ms, smaller change"] += 1; c["pieces equal"] += len(same) == len(L)
            order["book first" if min(x[2] for x in same) < min(x[1] for x in L) else "trade first"] += 1; lag[min(20, max(abs(x[2] - y[1]) for x in same for y in L))] += 1
        else:
            n = [x[0] - ms for x in D[k, p] if abs(x[0] - ms) <= 100]; c["other ms" if n else "no change within 100 ms"] += 1
            if n: ex.append(min(n, key=abs))
            elif len(ex) < 3: pass
    print(os.path.basename(f), dict(c), "| order", dict(order), "| messages apart", dict(sorted(lag.items())), "| other-ms gaps", sorted(ex)[:5], sorted(ex)[-5:])
    j = [i for i, e in enumerate(ev) if e[0] == "T"][200:203]
    for i in j:
        for e in ev[i - 3:i + 4]: print("   ", [x for x in e[:5]])
        print()
