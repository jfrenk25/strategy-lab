"""Download the range markets for prediction-lab Study 5a: every market of the daily 5 p.m. ET
KXBTC and KXETH events, January 1, 2025 to November 30, 2026, and each market's hourly candle
ending 12:00 ET. DVOL and Coinbase prices are reused from predict/crypto/data/ (Study 4).

Uses the Study 4 downloader's functions unchanged, pointed at other series and another folder.
  python predict/crypto/fetch_crypto5.py markets
  python predict/crypto/fetch_crypto5.py candles --shard I --nshards N --workers W
  python predict/crypto/fetch_crypto5.py combine
Writes to predict/crypto/data5/. It does not compare any price with any outcome.
"""
from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fetch_crypto as fc  # noqa: E402

fc.SERIES = {"KXBTC": "BTC", "KXETH": "ETH"}
fc.DATA = os.path.join(HERE, "data5")
fc.RAW = os.path.join(fc.DATA, "raw")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["markets", "candles", "combine"])
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    if a.stage == "markets":
        fc.stage_markets()
    elif a.stage == "candles":
        fc.stage_candles(a.shard, a.nshards, a.workers)
    else:
        fc.stage_combine()


if __name__ == "__main__":
    sys.exit(main())
