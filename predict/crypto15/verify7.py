"""Independent rebuild of Study 7 from the rules text. Shares no code with study7.py and uses no pandas."""
import csv, gzip, json, math, os
from collections import defaultdict
from decimal import Decimal as Dm
H = os.path.dirname(os.path.abspath(__file__))
def rows(*p):
    p = os.path.join(H, *p)
    with (gzip.open if p.endswith("gz") else open)(p, "rt") as f: yield from csv.DictReader(f)
got = {r["ticker"] for r in rows("data", "counts.csv.gz")}
mk = {r["ticker"]: r for r in rows("data", "markets.csv") if r["ticker"] in got}
quote, through = {}, {}
for r in rows("data", "candles.csv.gz"):
    if r["bid"] != "" and r["ask"] != "": quote[r["ticker"], int(r["off"])] = (Dm(r["bid"]) / 10000, Dm(r["ask"]) / 10000)
for r in rows("data", "lows.csv.gz"): through[r["ticker"], int(r["k"]) * 60, r["side"]] = Dm(r["low"]) / 10000
fills = {}
for t in mk:
    for sec in range(60, 781, 60):
        if (t, sec) not in quote: continue
        yb, ya = quote[t, sec]
        if yb <= 0 or ya >= 1 or ya <= yb or ya - yb > Dm("0.05"): continue
        pick = [(s, p) for s, p in (("yes", yb), ("no", 1 - ya)) if Dm("0.60") <= p <= Dm("0.95")]
        assert len(pick) < 2
        if pick and through.get((t, sec, pick[0][0]), Dm(9)) < pick[0][1]:
            fills[t] = (sec // 60, *pick[0]); break
saved = {r["ticker"]: (int(r["k"]), r["side"], round(float(r["price"]), 4)) for r in rows("out", "study7b_fills.csv.gz")}
same = saved == {t: (k, s, round(float(p), 4)) for t, (k, s, p) in fills.items()}
day = defaultdict(list)
for t, (k, s, p) in fills.items(): day[mk[t]["date"]].append((1 if mk[t]["result"] == s else 0) - float(p))
grp = defaultdict(lambda: [0., 0.])
for r in rows("data", "cells.csv.gz"):
    if int(r["band"]) * 5 >= 60 and r["ticker"] in mk:
        x = grp[mk[r["ticker"]]["date"]]; q = float(r["contracts"]); x[1] += q
        x[0] += (q if mk[r["ticker"]]["result"] == r["side"] else 0) - float(r["cost"])
def tstat(v):
    a = sum(v) / len(v); return 100 * a, a / math.sqrt(sum((i - a) ** 2 for i in v) / (len(v) - 1) / len(v))
A = tstat([x[0] / x[1] for x in grp.values()]); B = tstat([sum(v) / len(v) for v in day.values()])
res = json.load(open(os.path.join(H, "out", "study7_result.json")))
close = lambda x, r: abs(x[0] - r["avg_daily_cents"]) < 1e-6 and abs(x[1] - r["t"]) < 1e-6
print("7b fills", len(fills), "same fills:", same, "| 7b", B, close(B, res["7b"]), "| 7a", A, close(A, res["7a"]))
print("MATCH" if same and close(A, res["7a"]) and close(B, res["7b"]) else "MISMATCH")
