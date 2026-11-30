"""Download 1-minute futures bars with real exchange volume from Databento, for VWAP.

RUN THIS ON JEFF'S PC, not in the cloud lab: the lab's workspace cannot reach data vendors and never handles API keys.

Why: the lab's price bars come from a CFD feed. Its volume column is quote activity, nearly flat through the day, so a
VWAP built from it is close to a plain average of price. CME futures trade on one exchange with real volume.

What it does
1. Without --download it only ASKS THE PRICE: Databento's own cost quote for each market, and the total. Nothing is bought.
2. With --download it fetches the bars year by year and writes
     lab/data_fut/<LAB_MARKET>_fut_1m.csv.gz   time (UTC), open, high, low, close, volume, contract
     lab/data_fut/<LAB_MARKET>_fut_1h.csv.gz   hourly bars with real volume and the hour's own VWAP
   It stops before downloading if the quoted total is above --max-usd (default 25).
   A year already on disk is skipped, so a run that breaks off can be started again.

Setup (once)
    pip install databento pandas
    Create an account at databento.com and copy the API key from its portal.
    Windows:  setx DATABENTO_API_KEY "db-..."      (then open a new terminal)
    Mac/Linux: export DATABENTO_API_KEY="db-..."
  The key stays in that environment variable on the PC. Do not paste it into a chat, a file in the repo or a commit.

Use (from the repo root)
    python lab/tools/fetch_futures_volume.py                      # price quote for every market below
    python lab/tools/fetch_futures_volume.py --markets NAS100     # price quote for one
    python lab/tools/fetch_futures_volume.py --download           # fetch all, if the total is under 25 USD
    python lab/tools/fetch_futures_volume.py --download --markets NAS100 SPX500 --start 2021-04-21

Markets (lab name -> CME future, front contract chosen by volume, Databento symbol ROOT.v.0)
    NAS100 NQ, SPX500 ES, USA30 YM, XAUUSD GC, USOIL CL, EURUSD 6E, GBPUSD 6B, AUDUSD 6A,
    USDJPY 6J and USDCAD 6C (these two futures are quoted the other way round: yen and Canadian dollars in US dollars;
    the files keep the future's own prices and the lab's VWAP tool flips them).
  Not covered, and why: DEU30 (the DAX future trades on Eurex, a different dataset), GBPJPY and EURJPY (their CME futures
  barely trade), BTCUSD and ETHUSD (the lab's own bars are already an exchange's, with real volume).

Things to know about the data
- Prices are the futures' own, not adjusted at contract rolls. The `contract` column changes when the front contract
  does; a VWAP must not be carried across that change, and the lab's tool restarts it there.
- A future trades a little above or below the CFD the lab's other bars come from (the basis). VWAP rules should compare
  the future's price with the future's VWAP, never a CFD price with a futures VWAP.
- A minute with no trade has no row.
- The hour's VWAP is built from 1-minute bars as sum(typical price x volume) / sum(volume), typical price being
  (high + low + close) / 3. That is the usual chart approximation, not the trade-by-trade figure.

API facts used here were read from Databento's documentation and checked against the installed client (version 0.91)
on 2026-11-29: Historical(key), metadata.get_cost(...), timeseries.get_range(...), DBNStore.to_df(), dataset
"GLBX.MDP3", schema "ohlcv-1m", stype_in "continuous".
"""
import argparse
import datetime as dt
import os
import sys

import pandas as pd

DATASET = "GLBX.MDP3"
SCHEMA = "ohlcv-1m"
ROOTS = {
    "NAS100": "NQ", "SPX500": "ES", "USA30": "YM", "XAUUSD": "GC", "USOIL": "CL",
    "EURUSD": "6E", "GBPUSD": "6B", "AUDUSD": "6A", "USDJPY": "6J", "USDCAD": "6C",
}
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data_fut")


def year_chunks(start, end):
    """[start, end) cut at each 1 January, as (chunk_start, chunk_end) dates."""
    out, a = [], start
    while a < end:
        b = min(dt.date(a.year + 1, 1, 1), end)
        out.append((a, b))
        a = b
    return out


def tidy(df):
    """Databento's ohlcv-1m frame -> the lab's columns. Index is the bar's opening time in UTC."""
    if len(df) == 0:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume", "contract"])
    df = df.copy()
    if "ts_event" in df.columns:                      # older or newer clients may or may not use it as the index
        df = df.set_index("ts_event")
    df.index = pd.to_datetime(df.index, utc=True)
    df.index.name = "time"
    out = df[["open", "high", "low", "close", "volume"]].astype(float)
    out["contract"] = df["instrument_id"].astype("int64")     # changes when the front contract rolls
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out


def hourly(m1):
    """Hourly bars with real volume and each hour's own VWAP, from the 1-minute bars."""
    if len(m1) == 0:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume", "vwap", "contract"])
    tp = (m1["high"] + m1["low"] + m1["close"]) / 3
    g = m1.assign(pv=tp * m1["volume"]).groupby(pd.Grouper(freq="1h"))
    h = g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"),
              volume=("volume", "sum"), pv=("pv", "sum"), contract=("contract", "last"))
    h = h[h["volume"] > 0]
    h["vwap"] = h["pv"] / h["volume"]
    h["contract"] = h["contract"].astype("int64")
    return h[["open", "high", "low", "close", "volume", "vwap", "contract"]]


def main():
    ap = argparse.ArgumentParser(description="Futures 1-minute bars with real volume, from Databento.")
    ap.add_argument("--markets", nargs="*", default=list(ROOTS), help="lab market names (default: all ten)")
    ap.add_argument("--start", default="2021-04-21", help="first day, UTC (default: the lab's data start)")
    ap.add_argument("--end", default=None, help="day to stop before, UTC (default: yesterday)")
    ap.add_argument("--download", action="store_true", help="fetch the data; without it only the price is asked")
    ap.add_argument("--max-usd", type=float, default=25.0, help="refuse to download above this quoted total")
    a = ap.parse_args()

    bad = [m for m in a.markets if m not in ROOTS]
    if bad:
        sys.exit(f"Not covered: {', '.join(bad)}. Covered: {', '.join(ROOTS)}.")
    key = os.environ.get("DATABENTO_API_KEY")
    if not key:
        sys.exit("Set the DATABENTO_API_KEY environment variable first (see the top of this file).")
    try:
        import databento as db
    except ImportError:
        sys.exit("Run:  pip install databento pandas")

    start = dt.date.fromisoformat(a.start)
    end = dt.date.fromisoformat(a.end) if a.end else dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=1)
    if end <= start:
        sys.exit("--end must be after --start")
    client = db.Historical(key)

    # 1. the price, as Databento quotes it
    total, quotes = 0.0, {}
    for m in a.markets:
        sym = f"{ROOTS[m]}.v.0"
        cost = float(client.metadata.get_cost(dataset=DATASET, symbols=[sym], schema=SCHEMA, stype_in="continuous",
                                              start=start.isoformat(), end=end.isoformat()))
        quotes[m] = cost
        total += cost
        print(f"{m:8s} {sym:8s} {start} to {end}: quoted {cost:8.2f} USD")
    print(f"Total quoted: {total:.2f} USD. Free credit, if the account has any, is taken off by Databento, not here.")
    if not a.download:
        print("Nothing downloaded. Add --download to fetch.")
        return
    if total > a.max_usd:
        sys.exit(f"Stopped: the quote is above --max-usd {a.max_usd:.2f}. Raise it on purpose, or ask for fewer markets.")

    # 2. the data, year by year, so a broken run can be started again
    os.makedirs(OUT, exist_ok=True)
    parts_dir = os.path.join(OUT, "_parts")
    os.makedirs(parts_dir, exist_ok=True)
    for m in a.markets:
        sym = f"{ROOTS[m]}.v.0"
        parts = []
        for c0, c1 in year_chunks(start, end):
            part = os.path.join(parts_dir, f"{m}_{c0}_{c1}.csv.gz")
            if os.path.exists(part):
                print(f"{m}: {c0} to {c1} already on disk")
            else:
                print(f"{m}: fetching {c0} to {c1} ...")
                store = client.timeseries.get_range(dataset=DATASET, symbols=[sym], schema=SCHEMA,
                                                    stype_in="continuous", start=c0.isoformat(), end=c1.isoformat())
                tidy(store.to_df()).to_csv(part)
            parts.append(pd.read_csv(part, index_col="time", parse_dates=True))
        m1 = pd.concat([p for p in parts if len(p)]) if any(len(p) for p in parts) else tidy(pd.DataFrame())
        m1 = m1[~m1.index.duplicated(keep="last")].sort_index()
        m1.to_csv(os.path.join(OUT, f"{m}_fut_1m.csv.gz"))
        hourly(m1).to_csv(os.path.join(OUT, f"{m}_fut_1h.csv.gz"))
        if len(m1):
            print(f"{m}: {len(m1):,} minute bars, {m1.index[0]} to {m1.index[-1]}, "
                  f"{m1['contract'].nunique()} contracts, volume {m1['volume'].sum():,.0f}")
        else:
            print(f"{m}: no bars came back")
    print(f"Done. Files are in {os.path.normpath(OUT)}. The _parts folder can be deleted.")
    print("Commit the *_fut_1h.csv.gz files, and the *_fut_1m.csv.gz files for the markets you want VWAP studies on.")


if __name__ == "__main__":
    main()
