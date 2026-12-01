"""Second format probe (log only, commits nothing, prints no prices or outcomes).

For Kalshi's hourly BTC/ETH price events: how long each hour's event is open, how far back
the 5 p.m. ET events go, and whether the event-level candlestick endpoint answers (structure only).
"""
from __future__ import annotations

import datetime as dt
import json
import time

import requests

KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
S = requests.Session()
S.headers["User-Agent"] = "strategy-lab-probe (github.com/jfrenk25/strategy-lab)"
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def get(path, params=None):
    for i in range(5):
        try:
            r = S.get(KALSHI + path, params=params, timeout=60)
        except requests.RequestException:
            time.sleep(2 * (i + 1))
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(2 * (i + 1))
            continue
        time.sleep(0.2)
        return r
    return None


def ev_ticker(series, d: dt.date, hour: int):
    return f"{series}-{d:%y}{MON[d.month - 1]}{d:%d}{hour:02d}"


def event_markets(e):
    for path in ("/markets", "/historical/markets"):
        r = get(path, {"event_ticker": e, "limit": 1000})
        if r is not None and r.status_code == 200 and (r.json().get("markets") or []):
            return path, r.json()["markets"]
    return None, []


def main():
    for series in ("KXBTCD", "KXETHD", "KXBTC", "KXETH"):
        print(f"\n== {series}: open window by hour, Nov 29, 2026")
        for h in range(24):
            e = ev_ticker(series, dt.date(2026, 11, 29), h)
            path, ms = event_markets(e)
            if ms:
                print(f"  {e}: {len(ms)} markets via {path}; open {ms[0].get('open_time')} close {ms[0].get('close_time')}")
            else:
                print(f"  {e}: not found")
        print(f"== {series}: 5 p.m. ET events back in time")
        for d in (dt.date(2024, 1, 3), dt.date(2024, 7, 2), dt.date(2024, 11, 5), dt.date(2025, 1, 2), dt.date(2025, 3, 4),
                  dt.date(2025, 6, 3), dt.date(2025, 9, 2), dt.date(2026, 1, 6), dt.date(2026, 6, 2), dt.date(2026, 9, 29)):
            e = ev_ticker(series, d, 17)
            path, ms = event_markets(e)
            if ms:
                opens = sorted(m.get("open_time") for m in ms)
                print(f"  {e}: {len(ms)} markets via {path}; open {opens[0]} .. {opens[-1]}; close {ms[0].get('close_time')}")
            else:
                print(f"  {e}: not found")

    print("\n== event candlesticks endpoint (structure only)")
    for series, e, base in (("KXBTCD", "KXBTCD-26NOV2917", ""), ("KXBTCD", "KXBTCD-26SEP2917", ""),
                            ("KXBTCD", "KXBTCD-26SEP2917", "/historical")):
        path, ms = event_markets(e)
        if not ms:
            print("  no markets for", e)
            continue
        close = int(dt.datetime.fromisoformat(ms[0]["close_time"].replace("Z", "+00:00")).timestamp())
        url = f"{base}/series/{series}/events/{e}/candlesticks"
        r = get(url, {"start_ts": close - 6 * 3600, "end_ts": close, "period_interval": 60})
        if r is None:
            print("  ", url, "no answer")
            continue
        print("  ", url, "status", r.status_code)
        if r.status_code == 200:
            j = r.json()
            print("     keys", list(j.keys()))
            for k, v in j.items():
                if isinstance(v, list):
                    print(f"     {k}: list of {len(v)}", "; first item type", type(v[0]).__name__ if v else None,
                          "; inner lengths", [len(x) if isinstance(x, list) else None for x in v[:3]])
                    if v and isinstance(v[0], list) and v[0] and isinstance(v[0][0], dict):
                        print("     candle keys", list(v[0][0].keys()))
                    if v and isinstance(v[0], str):
                        print("     first items", v[:2])
        else:
            print("    ", r.text[:200])
    # single-market candles for one far-from-close hour, structure only
    r = get("/series/KXBTCD/markets/KXBTCD-26NOV2917-T90899.99/candlesticks",
            {"start_ts": int(dt.datetime(2026, 11, 29, 12, tzinfo=dt.timezone.utc).timestamp()),
             "end_ts": int(dt.datetime(2026, 11, 29, 22, tzinfo=dt.timezone.utc).timestamp()), "period_interval": 60})
    print("\n== single market candles (structure only):", None if r is None else r.status_code,
          None if r is None or r.status_code != 200 else (len(r.json().get("candlesticks") or []), list((r.json().get("candlesticks") or [{}])[0].keys())))


if __name__ == "__main__":
    main()
