"""Format probe for Study 7 (resting orders on Kalshi's 15-minute bitcoin markets).

Prints to the job log only and commits nothing. Shows the series' fee fields, how far back it goes,
how many markets a month, how the fields look and how many trades a market has.
Prices and results are masked. Trades and quotes are read only for markets closing on
October 1, 2026 and March 1, 2026 (UTC), two days the study leaves out.
"""
import collections, json, time
import requests

K = "https://api.elections.kalshi.com/trade-api/v2"
S = requests.Session()
S.headers["User-Agent"] = "strategy-lab-probe (github.com/jfrenk25/strategy-lab)"
SERIES = "KXBTC15M"


def get(path, params=None):
    for i in range(6):
        r = S.get(K + path, params=params, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(3 * (i + 1)); continue
        time.sleep(0.15)
        return r
    return r


def mask(o):
    out = {}
    for k, v in o.items():
        hide = any(w in k for w in ("price", "bid", "ask", "result", "value", "strike")) and k != "strike_type"
        if isinstance(v, dict):
            out[k] = mask(v)
        else:
            out[k] = f"<{type(v).__name__}:{len(str(v))}>" if hide else (v if len(str(v)) < 300 else str(v)[:300])
    return out


def allm(path, extra):
    cur, rows = None, []
    while True:
        p = dict(extra, series_ticker=SERIES, limit=1000)
        if cur: p["cursor"] = cur
        r = get(path, p)
        if r.status_code != 200:
            print(path, r.status_code, r.text[:200]); break
        j = r.json(); rows += j.get("markets") or []; cur = j.get("cursor")
        if not cur: break
    return rows


r = get("/series/" + SERIES); print("SERIES", r.status_code, json.dumps(r.json())[:1800])
for p in ("/series/fee_changes",):
    r = get(p, {"series_ticker": SERIES, "show_historical": "true"}); print("FEE CHANGES", r.status_code, r.text[:1500])
r = get("/historical/cutoff"); print("CUTOFF", r.status_code, r.text[:300])
live = allm("/markets", {"status": "settled"}); hist = allm("/historical/markets", {})
src = {}
for m in hist: src[m["ticker"]] = ("historical", m)
for m in live: src[m["ticker"]] = ("live", m)
print("markets live", len(live), "historical", len(hist), "distinct", len(src))
mon = collections.Counter(); vol = collections.defaultdict(float); res = collections.Counter()
for s, m in src.values():
    k = (m.get("close_time") or "")[:7]; mon[k] += 1
    vol[k] += float(m.get("volume_fp") or m.get("volume") or 0)
    res["has result" if m.get("result") in ("yes", "no") else "no result"] += 1
for k in sorted(mon): print("  ", k, mon[k], "markets, avg contracts", round(vol[k] / mon[k]))
print(res)
if src: print("MARKET", json.dumps(mask(next(iter(src.values()))[1])))
for day in ("2026-03-01", "2026-10-01"):
    ms = sorted((m["close_time"], s, m) for s, m in src.values() if (m.get("close_time") or "").startswith(day)) if src else []
    print("DAY", day, len(ms))
    for ct, s, m in ms[10:90:20]:
        t = m["ticker"]; n = pg = 0; cur = None; t0 = time.time(); ex = None
        while True:
            p = {"ticker": t, "limit": 1000}
            if cur: p["cursor"] = cur
            r = get("/historical/trades" if s == "historical" else "/markets/trades", p)
            if r.status_code != 200: print("trades", r.status_code, r.text[:200]); break
            j = r.json(); tr = j.get("trades") or []; n += len(tr); pg += 1; ex = ex or (tr[0] if tr else None); cur = j.get("cursor")
            if not cur or not tr: break
        import datetime as dt
        o = int(dt.datetime.fromisoformat(m["open_time"].replace("Z", "+00:00")).timestamp())
        c = int(dt.datetime.fromisoformat(ct.replace("Z", "+00:00")).timestamp())
        cp = f"/historical/markets/{t}/candlesticks" if s == "historical" else f"/series/{SERIES}/markets/{t}/candlesticks"
        r = get(cp, {"start_ts": o, "end_ts": c, "period_interval": 1})
        cs = r.json().get("candlesticks") or [] if r.status_code == 200 else []
        print("  ", t, s, "open", m["open_time"], "close", ct, "trades", n, "pages", pg, f"{time.time()-t0:.1f}s", "1-min candles", r.status_code, len(cs))
    if ex: print("TRADE", json.dumps(mask(ex)))
    if cs: print("CANDLE", json.dumps(mask(cs[len(cs)//2])), "offsets from open", [(x["end_period_ts"] - o) for x in cs])
