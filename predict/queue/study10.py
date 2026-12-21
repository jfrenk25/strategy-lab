"""Measurement 10's one reading. Rules: predict/RULES.md. Written before any counted recording.
python study10.py part DIR OUT.json   -> scores every whole market found under DIR
python study10.py final OUT_DIR       -> joins the parts and reads the result
When one side of the book is empty, the last known mid price is used."""
import bisect, datetime as dt, glob, json, os, random, sys, time, urllib.request
from multiprocessing import Pool
from zoneinfo import ZoneInfo
import sim10 as s
A, Z = (int(dt.datetime(2026, 12, d, tzinfo=dt.timezone.utc).timestamp()) for d in (18, 21)); LAST, SPAN = -0.30, 1.61

def open_s(t): return int(dt.datetime.strptime(t.split("-")[1].title(), "%y%b%d%H%M").replace(tzinfo=ZoneInfo("America/New_York")).timestamp()) - 900

def result(t):
    for k in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request("https://external-api.kalshi.com/trade-api/v2/markets/" + t, headers={"User-Agent": "strategy-lab"}), timeout=30))["market"]["result"]
        except Exception: time.sleep(2 * (k + 1))
    return ""

def score(ev, o, res):
    """rows: name -> [fills, sum of 10-second moves, sum of settlement profit, orders placed, contracts ahead on arrival (sum)] in cents."""
    T, M = [], []; last = None
    for t, m in zip(*s.mids(ev)[:2]):
        last = m if m is not None else last; T.append(t); M.append(last)
    for i in range(1, len(T)): T[i] = max(T[i], T[i - 1])
    def mark(F):
        a = b = 0.0; n = 0
        for x in F:
            j = bisect.bisect_right(T, x[0] + 10000) - 1
            if j < 0 or M[j] is None: continue
            n += 1; y = x[1] == "y"; a += ((M[j] if y else 10000 - M[j]) - x[2]) / 100; b += ((10000 if (res == "yes") == y else 0) - x[2]) / 100 if res in ("yes", "no") else 0.0
        return [n, a, b]
    can = s.cancels(ev); out = {}
    for d in s.DELAYS:
        for v in s.VERSIONS: f, arr = s.run(ev, can, o * 1000, d, v); out[f"{v}|{d}"] = mark(f) + [len(arr), sum(arr)]
        for q in ("first", "last"): out[f"{q}|{d}"] = mark(s.study8(ev, o * 1000, d, q == "last")) + [0, 0]
    return out

def one(path):
    t = os.path.basename(path)[:-3]; o = open_s(t)
    if not A <= o < Z: return t, "outside the week", None
    try: ev, whole = s.read(path)
    except Exception as e: return t, "broken file " + type(e).__name__, None
    if not whole: return t, "missed message", None
    if not ev or ev[0][0] != "S" or max(e[1] for e in ev) < (o + 880) * 1000: return t, "incomplete", None
    r = result(t)
    return (t, "ok", dict(open=o, result=r, rows=score(ev, o, r))) if r in ("yes", "no") else (t, "no result", None)

def part(d, out):
    with Pool() as p: R = p.map(one, sorted(glob.glob(os.path.join(d, "**", "*.gz"), recursive=True)), chunksize=1)
    json.dump(R, open(out, "w")); print(len(R), "files,", sum(r[1] == "ok" for r in R), "whole markets in the week")

def add(ms, k): return [sum(m["rows"][k][i] for m in ms) for i in range(5)]

def place(ms, v, d):
    f, l, x = (add(ms, f"{q}|{d}") for q in ("first", "last", v))
    if min(f[0], l[0], x[0]) == 0: return None
    f, l, x = (a[1] / a[0] for a in (f, l, x)); return (x - l) / (f - l) if f != l else None

def final(d):
    G, why = {}, {}
    for f in sorted(glob.glob(os.path.join(d, "**", "part*.json"), recursive=True)):
        for t, w, m in json.load(open(f)):
            if m: G[t] = m
            else: why[t] = w
    ms = list(G.values()); days = {}; res = dict(markets=len(ms), of=(Z - A) // 900, left_out={w: sum(1 for t, x in why.items() if x == w and t not in G) for w in set(why.values())}, rows={})
    for m in ms: days.setdefault(m["open"] // 86400, []).append(m)
    g = random.Random(10); K = sorted(days)
    for dl in s.DELAYS:
        for q in ("first", "last"):
            n, a, b, _, _ = add(ms, f"{q}|{dl}"); res["rows"][f"{q}|{dl}"] = dict(fills=n, move10=round(a / max(n, 1), 3), settle=round(b / max(n, 1), 3))
        for v in s.VERSIONS:
            n, a, b, k, h = add(ms, f"{v}|{dl}"); p = place(ms, v, dl); B = sorted(x for x in (place([m for _ in K for m in days[g.choice(K)]], v, dl) for _ in range(2000)) if x is not None)
            res["rows"][f"{v}|{dl}"] = dict(fills=n, per_market=round(n / max(len(ms), 1), 2), orders=k, filled_share=round(n / max(k, 1), 4), ahead=round(h / max(k, 1), 1), move10=round(a / max(n, 1), 3), settle=round(b / max(n, 1), 3),
                place=None if p is None else round(p, 4), edge=None if p is None else round(LAST + SPAN * p, 4), place_range=[round(B[int(len(B) * z)], 3) for z in (.05, .95)] if B else None)
    def gap(ms):
        f, l = add(ms, "first|0.25"), add(ms, "last|0.25"); return f[1] / f[0] - l[1] / l[0] if f[0] and l[0] else 0.0
    B = sorted(gap([m for _ in K for m in days[g.choice(K)]]) for _ in range(2000)); res["first_minus_last"] = [round(gap(ms), 3), round(B[100], 3), round(B[1900], 3)]
    w, b = res["rows"]["worst|0.25"], res["rows"]["best|0.25"]; ruler = B[100] > 0 and w["place"] is not None and w["place"] <= 1; res["ruler_works"] = ruler
    res["reading"] = "UNCLEAR" if not ruler else "GO" if w["fills"] >= 300 and w["edge"] >= .30 else "STOP" if b["edge"] is not None and b["edge"] <= 0 else "UNCLEAR"
    json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "result10.json"), "w"), indent=1); print(json.dumps(res, indent=1))

if __name__ == "__main__": part(*sys.argv[2:4]) if sys.argv[1] == "part" else final(sys.argv[2])
