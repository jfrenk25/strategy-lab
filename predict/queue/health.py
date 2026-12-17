"""Recording health only: no fills and no scores. Compares the recorded trades with Kalshi's own trade list and checks that the rebuilt book is sane."""
import glob, json, os, time, urllib.parse, urllib.request
import sim10 as s
HERE = os.path.dirname(os.path.abspath(__file__)); BASE = "https://external-api.kalshi.com/trade-api/v2/markets/trades?"

def official(t):
    out, cur = {}, ""
    while True:
        u = BASE + urllib.parse.urlencode({"ticker": t, "limit": 1000, **({"cursor": cur} if cur else {})})
        for k in range(5):
            try: r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "strategy-lab"}), timeout=30)); break
            except Exception:
                if k == 4: raise
                time.sleep(2 * (k + 1))
        for x in r["trades"]: out[x["trade_id"]] = float(x["count_fp"])
        cur = r.get("cursor") or ""
        if not cur or not r["trades"]: return out
        time.sleep(.1)

tot = [0, 0]
for f in sorted(glob.glob(os.path.join(HERE, "raw", "*.gz"))):
    t = os.path.basename(f)[:-3]
    try:
        ev, whole = s.read(f); T = {e[5]: e[3] for e in ev if e[0] == "T"}; O = official(t); _, M, bk = s.mids(ev); ok = [m for m in M if m is not None]
        b = s.Book(); crossed = n = 0
        for e in ev:
            if e[0] == "S": b.snap(e[2], e[3])
            elif e[0] == "B": b.add(*e[2:]); n += 1; crossed += bool(b.b["y"] and b.b["n"] and b.b["y"] + b.b["n"] >= 10000)
        dec = sum(-e[4] for e in ev if e[0] == "B" and e[4] < 0); can = sum(s.cancels(ev).values()); tr = sum(T.values()); back = sum(1 for a, c in zip(ev, ev[1:]) if c[1] < a[1] - 50)
        tot[0] += 1; tot[1] += whole and not set(O) - set(T)
        print(f"{t} whole={whole} changes={n} trades={len(T)} kalshi_list={len(O)} missing={len(set(O) - set(T))} extra={len(set(T) - set(O))} size_under_zero={bk.neg} crossed={crossed / max(n, 1):.2%} "
              f"time_backwards={back} traded={tr:.0f} removed_by_trades={dec - can:.0f} explained={(dec - can) / max(tr, 1):.1%} kb={os.path.getsize(f) // 1024}", flush=True)
    except Exception as e: print(t, "FAILED", type(e).__name__, str(e)[:100], flush=True)
print("markets", tot[0], "whole with every trade", tot[1])
