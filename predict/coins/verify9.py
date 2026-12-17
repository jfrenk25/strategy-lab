"""Separate rebuild for Study 9: every M3 fill on the raw markets with verify8's plain-Python replay, and the t-stats from the totals."""
import csv, gzip, json, math, os, sys
from collections import defaultdict
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "speed")); import verify8
rd = lambda n: csv.DictReader((gzip.open if n.endswith("gz") else open)(os.path.join(H, "data", n), "rt"))
mk = {r["ticker"]: r for r in rd("markets.csv")}; order = [(m, d, q) for m in ("M1", "M2", "M3", "M4") for d in verify8.SPEEDS for q in ("first", "last")]
tot = defaultdict(dict); day = defaultdict(lambda: defaultdict(lambda: [0., 0.]))
for r in rd("totals.csv.gz"):
    k = order[int(r["test"])]; tot[r["ticker"]][k] = (int(r["fills"]), float(r["profit"]) / 100); x = day[mk[r["ticker"]]["coin"], k][mk[r["ticker"]]["date"]]; x[0] += float(r["profit"]) / 100; x[1] += int(r["contracts"])
raw = json.load(gzip.open(os.path.join(H, "data", "raw24.json.gz"), "rt")); bad = n = 0
for t, tr in raw.items():
    mine = {k: v for k, v in verify8.replay([(a, p / 100, bool(s)) for a, p, s in tr], mk[t]["result"] == "yes").items() if k[0] == "M3"}
    for k in set(mine) | set(tot[t]):
        a = mine.get(k, [0, 0, 0, 0.]); b = tot[t].get(k, (0, 0.)); n += b[0]
        if a[1] != b[0] or abs(a[3] - b[1]) > .01: bad += 1; print("DIFF", t, k, a, b)
res = json.load(open(os.path.join(H, "out", "study9_result.json")))["tests"]; off = 0
for (c, k), dd in day.items():
    v = [p / q for p, q in dd.values()]; a = math.fsum(v) / len(v); s = a / math.sqrt(math.fsum((x - a) ** 2 for x in v) / (len(v) - 1) / len(v)); r = res[f"{c}/{k[2]}/{k[1]}"]
    if abs(a - r["avg"]) > 2e-4 or abs(s - r["t"]) > 2e-3: off += 1; print("OFF", c, k, a, s, r["avg"], r["t"])
print(f"raw markets {len(raw)}, fills checked {n}, differences {bad}; t-stats that differ {off}"); print("MATCH" if not bad and not off else "MISMATCH")
