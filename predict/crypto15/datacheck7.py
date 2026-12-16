"""Study 7 checks on the real data. Never joins a price to an outcome."""
import csv, gzip, hashlib, json, os
from collections import Counter, defaultdict
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
def rows(n):
    with (gzip.open if n.endswith("gz") else open)(os.path.join(D, n), "rt") as f: yield from csv.DictReader(f)
m = {r["ticker"]: r for r in rows("markets.csv")}; c = {r["ticker"]: r for r in rows("counts.csv.gz")}
out = {"markets": len(m), "with_data": len(c), "errors": len(json.load(open(os.path.join(D, "fetch_errors.json")))),
       "days": len({r["date"] for r in m.values()}), "first": min(r["date"] for r in m.values()), "last": max(r["date"] for r in m.values())}
out["wrong_length"] = sum(int(r["close_ts"]) - int(r["open_ts"]) != 900 for r in m.values())
out["wrong_half"] = sum(hashlib.sha256(t.encode()).digest()[0] % 2 for t in m)
out["trades"] = sum(int(r["n"]) for r in c.values())
for k in ("outside", "blocks", "bad"): out[k] = sum(int(r[k]) for r in c.values())
out["markets_no_trades"] = sum(int(r["n"]) == 0 for r in c.values())
a = sum(float(r["contracts"]) for r in c.values()); v = sum(float(m[t]["volume"]) for t in c)
out["contracts"], out["kalshi_volume"] = round(a), round(v)
out["markets_volume_off_1pct"] = sum(abs(float(r["contracts"]) - float(m[t]["volume"])) > .01 * max(1, float(m[t]["volume"])) for t, r in c.items())
cs = defaultdict(float); ks = defaultdict(int)
for r in rows("cells.csv.gz"): cs[r["ticker"]] += float(r["contracts"]); ks[r["ticker"]] += int(r["trades"])
out["cells_disagree_with_counts"] = sum(abs(cs[t] - float(r["contracts"])) > .5 or ks[t] != int(r["n"]) for t, r in c.items())
off = Counter(); per = Counter(); usable = 0
for r in rows("candles.csv.gz"):
    off[int(r["off"])] += 1; per[r["ticker"]] += 1
out["candle_offsets"] = dict(sorted(off.items())); out["candles_per_market"] = dict(Counter(per.values()).most_common(4))
out["markets_by_month"] = dict(sorted(Counter(r["date"][:7] for r in m.values()).items()))
# raw trades of 30 markets against the reduced data, with separately written code
raw = defaultdict(list)
for r in rows("raw30.csv.gz"): raw[r["ticker"]].append(r)
low = {(r["ticker"], int(r["k"]), r["side"]): int(r["low"]) for r in rows("lows.csv.gz") if r["ticker"] in raw}
cell = {(r["ticker"], int(r["block"]), r["side"], int(r["band"])): (int(r["trades"]), float(r["contracts"]), float(r["cost"])) for r in rows("cells.csv.gz") if r["ticker"] in raw}
l2, c2 = {}, defaultdict(lambda: [0, 0., 0.])
for t, tr in raw.items():
    o = int(m[t]["open_ts"])
    for r in tr:
        s = float(r["t"]) - o
        if r["block_trade"] == "True" or s < 0 or s > 900: continue
        side = {"yes": "no", "no": "yes"}[r["taker"]]; p = int(r[side]); q = float(r["contracts"])
        x = c2[(t, 0 if s < 300 else 1 if s < 600 else 2, side, p // 500)]; x[0] += 1; x[1] += q; x[2] += q * p / 1e4
        for k in range(1, 14):
            if 60 * k + 1 <= s < 60 * k + 60: l2[(t, k, side)] = min(p, l2.get((t, k, side), 99999))
out["raw_markets"] = len(raw); out["raw_trades"] = sum(map(len, raw.values()))
out["raw_lows_match"] = low == l2
out["raw_cells_match"] = set(cell) == set(c2) and all(cell[k][0] == c2[k][0] and abs(cell[k][1] - c2[k][1]) < .02 and abs(cell[k][2] - c2[k][2]) < .02 for k in c2)
os.makedirs(os.path.join(D, "..", "out"), exist_ok=True)
json.dump(out, open(os.path.join(D, "..", "out", "study7_datacheck.json"), "w"), indent=1); print(json.dumps(out, indent=1))
