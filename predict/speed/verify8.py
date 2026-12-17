"""Independent rebuild of Study 8, written from the rules text. Plain Python, shares no logic with sim8.py.
  python verify8.py     rebuilds every fill on the 24 raw markets, and every t-stat from the per-market totals"""
import bisect, csv, gzip, json, math, os
from collections import defaultdict
H = os.path.dirname(os.path.abspath(__file__))
SPEEDS = (0.05, 0.25, 1.0, 5.0)
fee = lambda p: .07 * p * (100 - p) / 100          # p and the fee in cents

def replay(trades, won_yes, btc=None):
    """trades: (seconds, YES price in cents, taker sold YES?).  Returns {(idea, speed, how): [orders, fills, contracts, profit in cents]}"""
    T = [x[0] for x in trades]
    buys = {"yes": [(t, p) for t, p, s in trades if not s], "no": [(t, 100 - p) for t, p, s in trades if s]}     # a taker buys this side
    sells = {"yes": [(t, p) for t, p, s in trades if s], "no": [(t, 100 - p) for t, p, s in trades if not s]}    # a taker sells this side
    bt = {k: [x[0] for x in v] for k, v in buys.items()}; st = {k: [x[0] for x in v] for k, v in sells.items()}
    won = {"yes": won_yes, "no": not won_yes}
    def last(lst, tm, x):
        j = bisect.bisect_right(tm, x) - 1
        return lst[j][1] if j >= 0 and x - lst[j][0] <= 5 else None
    ask = lambda side, x: last(buys[side], bt[side], x)
    bid = lambda side, x: last(sells[side], st[side], x)
    R = defaultdict(lambda: [0, 0, 0, 0.0])
    def add(key, n, pnl): r = R[key]; r[1] += 1; r[2] += n; r[3] += pnl
    for d in SPEEDS:
        for how in ("first", "last"):
            ok = (lambda p, q: p <= q + 1e-9) if how == "first" else (lambda p, q: p < q - 1e-9)
            for side, other in (("yes", "no"), ("no", "yes")):
                t1 = t3 = -1e9; lev = {}
                for t, p in sells[side]:
                    if not 60 <= t <= 840: continue
                    b, o = bid(side, t - d), bid(other, t - d)
                    if b is None or o is None: continue
                    spread = 100 - o - b
                    if spread <= 1e-9 or spread > 5 + 1e-9: continue
                    pay = 100 if won[side] else 0
                    if ok(p, b):
                        if 10 - 1e-9 <= b <= 90 + 1e-9 and 10 - 1e-9 <= o <= 90 + 1e-9 and t - t1 >= 1: t1 = t; add(("M1", d, how), 1, pay - b)
                        if 60 - 1e-9 <= b <= 95 + 1e-9 and t - t3 >= 1: t3 = t; add(("M3", d, how), 1, pay - b)
                    g = [c for c in range(1, 100) if c <= b + 1e-9 and ok(p, c) and t - lev.get(c, -1e9) >= 5]
                    for c in g: lev[c] = t
                    if g: add(("M2", d, how), len(g), sum(pay - c for c in g))
            hits = sorted([(t, s) for s in buys for t, p in buys[s] if 840 <= t <= 900 and p >= 99 - 1e-9], key=lambda z: z[0])
            if hits:
                t0, side = hits[0]
                for t, p in sells[side]:
                    if t0 + d <= t <= 900 and ok(p, 99): add(("M4", d, how), 1, (100 if won[side] else 0) - 99); break
        if btc is None: continue
        px, bv, sv = btc; Z = 37000; P = lambda s: px[Z + int(round(s * 10)) - 1]
        K = sum(px[Z - 600:Z]) / 600
        def go(idea, side, s, limit, up=None, down=None):
            key = (idea, d, "take"); R[key][0] += 1
            j = bisect.bisect_left(bt[side], s + d)
            if j == len(buys[side]) or buys[side][j][0] > s + d + 3 or buys[side][j][1] > limit + 1e-9: return False
            t0, e = buys[side][j]; money = -e - fee(e); trig = None
            # trades after the fill where a taker sells this side (same-instant trades count only if they come later in the tape)
            pos = [i for i, (t, p, s_) in enumerate(trades) if t == t0 and s_ == (side == "no") and abs((100 - p if side == "no" else p) - e) < 1e-9][0]
            for t, p, s_ in trades[pos + 1:]:
                if t > 900: break
                if s_ != (side == "yes"): continue
                v = p if side == "yes" else 100 - p
                if trig is not None and t >= trig + d: add(key, 1, money + v - fee(v)); return True
                if trig is None and ((up is not None and v >= e + up - 1e-9) or (down is not None and v <= down * e + 1e-9)): trig = t
            add(key, 1, money + (100 if won[side] else 0)); return True
        lead = lambda s: "yes" if P(s) > K else ("no" if P(s) < K else None)
        s = 60.0
        while s <= 885 + 1e-9:                                                  # T1
            s = round(s, 1); r = P(s) / P(s - 1) - 1; side = "yes" if r > 0 else "no"; a = ask(side, s) if abs(r) >= .0005 else None
            if a is not None and 5 - 1e-9 <= a <= 95 + 1e-9: go("T1", side, s, a + 1); s += 60
            else: s += .1
        s = 60
        while s <= 885:                                                         # T2
            rets = [math.log(P(s - 5 * k) / P(s - 5 * k - 5)) for k in range(180)]; var1 = sum(r * r for r in rets) / 180 / 5; step = 1
            if var1 > 0 and (ask("yes", s) is not None or ask("no", s) is not None):
                left = 900 - s
                if s <= 840: mid, var = math.log(P(s) / K), var1 * (left - 40)
                else: mid, var = math.log((sum(px[Z + 8400:Z + s * 10]) / 10 + P(s) * left) / 60 / K), var1 * left ** 3 / 10800
                c = 50 * math.erfc(-mid / math.sqrt(2 * var))
                for side, ch in (("yes", c), ("no", 100 - c)):
                    a = ask(side, s)
                    if a is not None and 0 < a < 100 and ch - a - fee(a) >= 3: go("T2", side, s, a + 1); step = 60; break
            s += step
        for side in ("yes", "no"):                                              # T3
            a = ask(side, 884)
            if a is not None and 95 - 1e-9 <= a <= 99 + 1e-9: go("T3", side, 884, 99); break
        for s in (720, 780, 840):                                               # T4
            side = lead(s); a = side and ask(side, s)
            if a is None or not 70 - 1e-9 <= a <= 92 + 1e-9: continue
            tr = []
            for k in range(14):
                bar = px[Z + s * 10 - 600 * (k + 1):Z + s * 10 - 600 * k]; pc = px[Z + s * 10 - 600 * (k + 1) - 1]
                tr.append(max(max(bar), pc) - min(min(bar), pc))
            atr = sum(tr) / 14
            if 20 <= atr <= 60 and abs(P(s) - K) >= atr / 2 and go("T4", side, s, 92, down=.6): break
        for s in range(660, 781, 10):                                           # T5
            side = lead(s); sg = 1 if side == "yes" else -1
            if side is None or (P(s) - P(s - 900)) * sg <= 0 or (P(s) - P(s - 3600)) * sg <= 0: continue
            a = ask(side, s)
            if a is not None and 50 - 1e-9 <= a <= 89 + 1e-9 and go("T5", side, s, 89, up=20): break
        x = {lead(60 * k) for k in range(1, 13)}                                # T6
        if len(x) == 1 and None not in x: go("T6", x.pop(), 720, 95)
        for idea, n in (("T7", 10), ("T8", 60)):
            B, S = sum(bv[Z:Z + n * 10]), sum(sv[Z:Z + n * 10])
            if B + S > 0 and abs(B - S) >= (B + S) / 2: go(idea, "yes" if B > S else "no", n, 95)
        if abs(P(60) - K) >= 50: go("T9", lead(60), 60, 75)
        s = side = None                                                         # T10
        for z in ("yes", "no"):
            a = ask(z, 870)
            if side is None and a is not None and 0 < a <= 1 + 1e-9: s, side = 870, z
        if side is None:
            c = sorted([(t, z) for z in buys for t, p in buys[z] if 870 < t <= 900 and 0 < p <= 1 + 1e-9], key=lambda q: q[0])
            if c: s, side = c[0]
        if side: go("T10", side, s, 1)
    return {k: v for k, v in R.items() if v[0] or v[1]}

def main():
    rd = lambda n: csv.DictReader((gzip.open if n.endswith("gz") else open)(os.path.join(H, "data", n), "rt"))
    mk = {r["ticker"]: r for r in rd("markets.csv")}
    names = [(m, d, q) for m in ("M1", "M2", "M3", "M4") for d in SPEEDS for q in ("first", "last")] + [(f"T{i}", d, "take") for i in range(1, 11) for d in SPEEDS]
    tot = defaultdict(dict); day = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0])); nf = defaultdict(int)
    for r in rd("totals.csv.gz"):
        k = names[int(r["test"])]; v = [int(r["orders"]), int(r["fills"]), int(r["contracts"]), float(r["profit"]) / 100]; tot[r["ticker"]][k] = v
        z = day[k][mk[r["ticker"]]["date"]]; z[0] += v[3]; z[1] += v[2]; nf[k] += v[1]
    bad = fills = 0; D = os.path.join(H, "data", "raw24"); files = sorted(os.listdir(D))
    for f in files:
        tk = f.split(".json")[0]; j = json.load(gzip.open(os.path.join(D, f), "rt"))
        mine = replay([(t, p / 100, bool(s)) for t, p, s in j["trades"]], mk[tk]["result"] == "yes", j["btc"]); want = tot[tk]
        for k in set(mine) | set(want):
            a, b = mine.get(k, [0] * 4), want.get(k, [0] * 4); fills += b[1]
            if a[:3] != b[:3] or abs(a[3] - b[3]) > .01: bad += 1; print("DIFF", tk, k, a, b)
    print(f"raw markets {len(files)}, fills checked {fills}, differences {bad}")
    res = json.load(open(os.path.join(H, "out", "study8_result.json")))["tests"]; off = 0
    for k in names:
        v = [p / n for p, n in day[k].values() if n]; r = res["/".join(map(str, k))]
        if len(v) < 3: continue
        a = math.fsum(v) / len(v); t = a / math.sqrt(math.fsum((x - a) ** 2 for x in v) / (len(v) - 1) / len(v))
        if abs(a - r["avg"]) > 2e-4 or abs(t - r["t"]) > 2e-3 or nf[k] != r["fills"]: off += 1; print("OFF", k, a, t, nf[k], r)
    print("t-stats that differ:", off); print("MATCH" if not bad and not off else "MISMATCH")
if __name__ == "__main__": main()
