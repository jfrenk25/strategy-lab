"""Counts-only probe for Study 9: which 15-minute coin series exist, what they charge, how many markets and contracts. No prices or results are printed."""
import collections, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "weather"))
import fetch_weather as fw
for s in ("KXBTC15M", "KXETH15M", "KXSOL15M", "KXXRP15M"):
    j = fw.get(fw.KALSHI + "/series/" + s)
    if not j: print(s, "not found"); continue
    x = j["series"]; f = fw.get(fw.KALSHI + "/series/fee_changes", {"series_ticker": s, "show_historical": "true"})
    print(s, "|", x.get("title"), "| fee type", x.get("fee_type"), "x", x.get("fee_multiplier"), "| fee changes", f.get("series_fee_change_arr"))
    seen = {}
    for p, e in (("/historical/markets", {}), ("/markets", {"status": "settled"})):
        for m in fw.paged(p, dict(e, series_ticker=s, limit=1000), "markets"): seen[m["ticker"]] = (m["close_time"][:7], fw.fp(m, "volume") or 0, m.get("result") in ("yes", "no"))
    n, v = collections.Counter(), collections.Counter()
    for a, b, c in seen.values(): n[a] += 1; v[a] += b
    print("  ", len(seen), "markets;", {k: (n[k], round(v[k] / n[k])) for k in sorted(n)}, "(markets, average contracts)")
