"""Format probe for the same-close study (KXBTC15M against the hourly KXBTCD). Prints to the job log, commits nothing.
Results and prices are hidden. Trades are counted, not shown, and only for October 1 and March 1, 2026 (UTC), two days the studies leave out."""
import collections, datetime as dt, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "weather"))
import fetch_weather as fw
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
ts = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
HIDE = ("price", "bid", "ask", "result", "expiration_value", "settlement_value")
def mask(o): return {k: ("<hidden>" if any(h in k for h in HIDE) else v) for k, v in o.items()}
for s in ("KXBTC15M", "KXBTCD"):
    j = (fw.get(fw.KALSHI + "/series/" + s) or {}).get("series", {})
    print("SERIES", s, json.dumps({k: j.get(k) for k in ("title", "frequency", "fee_type", "fee_multiplier", "settlement_sources", "contract_terms_url")}))
    print("FEE CHANGES", json.dumps(fw.get(fw.KALSHI + "/series/fee_changes", {"series_ticker": s, "show_historical": "true"}))[:600])
print("CUTOFF", fw.get(fw.KALSHI + "/historical/cutoff"))
def event(series, et, src):
    p = "/historical/markets" if src == "historical" else "/markets"
    return list(fw.paged(p, {"event_ticker": et, "limit": 1000}, "markets"))
def name(series, c):
    e = c.astimezone(NY); b = f"{series}-{e:%y}{e:%b}".upper() + f"{e:%d}{e:%H}"
    return b + (f"{e:%M}" if series == "KXBTC15M" else "")
shown = set()
for day, src in ((dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc), "historical"), (dt.datetime(2026, 10, 1, tzinfo=dt.timezone.utc), "historical"), (dt.datetime(2026, 12, 14, tzinfo=dt.timezone.utc), "live")):
    for h in (3, 9, 14, 19, 21):
        c = day + dt.timedelta(hours=h)
        A, B = event("KXBTC15M", name("KXBTC15M", c), src), event("KXBTCD", name("KXBTCD", c), src)
        print("\nCLOSE", c.isoformat(), src, "| 15m", name("KXBTC15M", c), len(A), "| hourly", name("KXBTCD", c), len(B))
        for lab, L in (("15m", A), ("hourly", B)):
            if L and (lab, src) not in shown: shown.add((lab, src)); print("  FIELDS", lab, json.dumps(mask(L[len(L) // 2])))
        if not A or not B: continue
        a = A[0]; K = a.get("floor_strike"); print("  15m strike", K, "type", a.get("strike_type"), "open", a["open_time"], "close", a["close_time"])
        f = sorted((m for m in B if m.get("floor_strike") is not None), key=lambda m: m["floor_strike"])
        print("  hourly opens", collections.Counter(m["open_time"] for m in B).most_common(2), "close", {m["close_time"] for m in B}, "types", collections.Counter(m.get("strike_type") for m in B), "gaps", collections.Counter(round(y["floor_strike"] - x["floor_strike"], 2) for x, y in zip(f, f[1:])).most_common(3))
        if K is None: continue
        near = sorted(f, key=lambda m: abs(m["floor_strike"] - K))[:6]
        if day.month == 12: continue
        lo = ts(a["open_time"]); hi = ts(a["close_time"]); pth = "/historical/trades" if src == "historical" else "/markets/trades"
        for m in [a] + near:
            t0 = time.time(); q = {"ticker": m["ticker"], "limit": 1000}
            if m is not a: q.update(min_ts=int(lo), max_ts=int(hi))
            tr = list(fw.paged(pth, q, "trades")); n = [x for x in tr if lo <= ts(x["created_time"]) <= hi]
            print("   ", m["ticker"], "strike", m.get("floor_strike"), "trades", len(tr), "in window", len(n), "contracts", round(sum(fw.fp(x, "count") for x in n)), "minutes with trades", len({int((ts(x["created_time"]) - lo) // 60) for x in n}), f"{time.time() - t0:.1f}s")
