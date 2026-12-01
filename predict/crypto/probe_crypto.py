"""Format probe for a crypto study (prints to the job log only; commits nothing).

Shows what exists before any rules are written, without showing a price or an outcome:
  - Kalshi's crypto series, and for the BTC/ETH ones how their markets are built
    (strike types, close times, how many markets per event, date range).
  - Deribit's volatility index (DVOL) and Coinbase candles, for June 1, 2023 only,
    a day no study uses, to check that they answer from GitHub's servers and in what format.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import time

import requests

KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
S = requests.Session()
S.headers["User-Agent"] = "strategy-lab-probe (github.com/jfrenk25/strategy-lab)"
KEEP = ("ticker", "event_ticker", "market_type", "strike_type", "floor_strike", "cap_strike",
        "open_time", "close_time", "expiration_time", "rules_primary")


def get(url, params=None):
    for i in range(5):
        try:
            r = S.get(url, params=params, timeout=60)
        except requests.RequestException as e:
            print("  network error", e)
            time.sleep(3 * (i + 1))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(3 * (i + 1))
            continue
        return r
    return None


def pages(path, params, cap):
    out, cursor = [], None
    for _ in range(cap):
        p = dict(params, limit=1000)
        if cursor:
            p["cursor"] = cursor
        r = get(KALSHI + path, p)
        if r is None or r.status_code != 200:
            print("  ", path, "status", None if r is None else r.status_code, (r.text[:200] if r is not None else ""))
            break
        j = r.json()
        out += j.get("markets") or []
        cursor = j.get("cursor")
        time.sleep(0.25)
        if not cursor:
            break
    return out, bool(cursor)


def describe(series):
    for label, path, params in (("live settled", "/markets", {"series_ticker": series, "status": "settled"}),
                                ("historical", "/historical/markets", {"series_ticker": series})):
        ms, more = pages(path, params, cap=4)
        if not ms:
            print(f"  {label}: none")
            continue
        closes = sorted(m.get("close_time") or "" for m in ms)
        ev = collections.Counter(m.get("event_ticker") for m in ms)
        hours = collections.Counter((m.get("close_time") or "")[11:16] for m in ms)
        print(f"  {label}: {len(ms)}{'+' if more else ''} markets, {len(ev)} events, close {closes[0][:10]} .. {closes[-1][:10]}")
        print(f"    strike types {dict(collections.Counter(m.get('strike_type') for m in ms))}")
        print(f"    markets per event (median) {sorted(ev.values())[len(ev) // 2]}; close times UTC {dict(hours.most_common(6))}")
        ex = {k: ms[-1].get(k) for k in KEEP}
        ex["rules_primary"] = (ex.get("rules_primary") or "")[:400]
        print("    example:", json.dumps(ex))


def main():
    r = get(KALSHI + "/series", {"category": "Crypto"})
    series = (r.json().get("series") or []) if r is not None and r.status_code == 200 else []
    print(f"crypto series: {len(series)}")
    for s in series:
        print(" ", s.get("ticker"), "|", s.get("title"), "|", s.get("frequency"), "|",
              [x.get("url") for x in (s.get("settlement_sources") or [])][:2])
    wanted = [s["ticker"] for s in series if any(k in s.get("ticker", "") for k in ("BTC", "ETH"))]
    for t in wanted:
        print(f"\n== {t}")
        describe(t)

    print("\n== Deribit DVOL (BTC), June 1, 2023 only")
    t0 = int(dt.datetime(2023, 6, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    r = get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
            {"currency": "BTC", "start_timestamp": t0, "end_timestamp": t0 + 6 * 3600 * 1000, "resolution": "3600"})
    print("  status", None if r is None else r.status_code, (r.text[:400] if r is not None else ""))

    print("\n== Coinbase BTC-USD hourly candles, June 1, 2023 only")
    r = get("https://api.exchange.coinbase.com/products/BTC-USD/candles",
            {"granularity": 3600, "start": "2023-06-01T00:00:00Z", "end": "2023-06-01T05:00:00Z"})
    print("  status", None if r is None else r.status_code, (r.text[:300] if r is not None else ""))


if __name__ == "__main__":
    main()
