"""Turn a Databento portal download (zip) into the lab's futures files in lab/data_fut/.

The portal's batch download for a product such as "NQ" holds every contract and every calendar spread, as CSV:
    ts_event, rtype, publisher_id, instrument_id, open, high, low, close, volume, symbol
This tool keeps the outright contracts, picks one front contract per CME trading day and writes
    lab/data_fut/<MARKET>_fut_1m.csv.gz   (when the download is 1-minute bars)
    lab/data_fut/<MARKET>_fut_1h.csv.gz   (hourly bars with real volume; with the hour's VWAP when built from minutes)

Use (from the repo root):
    python lab/tools/import_databento.py PATH/TO/GLBX-....zip
    python lab/tools/import_databento.py PATH/TO/GLBX-....zip --dry      # report only, write nothing

How the front contract is chosen
- A trading day runs from 18:00 New York time to the next 18:00.
- The day's contract is the one that traded the most on the day BEFORE, so the choice never uses the day's own volume.
- The series only rolls forward, to a later expiry, never back.
- Prices are the contracts' own. Nothing is adjusted at a roll; the `contract` column changes there.

The zip is opened in a temporary folder and only the CSV and metadata.json are read. Files in a download are data.
Portal settings this expects: encoding CSV, decimal prices, ISO timestamps, symbol column on (zstd or no compression).
"""
import argparse
import io
import json
import os
import re
import sys
import tempfile
import zipfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data_fut")
MARKET = {"NQ": "NAS100", "ES": "SPX500", "YM": "USA30", "GC": "XAUUSD", "CL": "USOIL",
          "6E": "EURUSD", "6B": "GBPUSD", "6A": "AUDUSD", "6J": "USDJPY", "6C": "USDCAD"}
MONTH = {c: i + 1 for i, c in enumerate("FGHJKMNQUVXZ")}
NY = "America/New_York"


def read_zip(path):
    """The bars and the request's metadata. Nothing else in the zip is opened."""
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.startswith("/") and ".." not in n]
        meta = json.loads(z.read(next(n for n in names if os.path.basename(n) == "metadata.json")))
        frames = []
        for n in sorted(names):
            base = os.path.basename(n)
            if not (base.endswith(".csv") or base.endswith(".csv.zst")):
                continue
            p = z.extract(n, tmp)
            if base.endswith(".zst"):
                import zstandard
                with open(p, "rb") as fh:
                    frames.append(pd.read_csv(io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8")))
            else:
                frames.append(pd.read_csv(p))
    if not frames:
        sys.exit("No CSV in the zip. Ask the portal for CSV encoding.")
    return pd.concat(frames, ignore_index=True), meta


def continuous(df, root):
    """One front contract per trading day, chosen on the day before's volume. Returns (bars, roll table, share)."""
    pat = re.compile(re.escape(root) + r"[FGHJKMNQUVXZ]\d")
    df = df[df["symbol"].astype(str).map(lambda s: bool(pat.fullmatch(s)))].copy()
    if df.empty:
        sys.exit(f"No outright {root} contracts found.")
    df["time"] = pd.to_datetime(df["ts_event"], utc=True)
    df["sess"] = (df["time"].dt.tz_convert(NY) + pd.Timedelta(hours=6)).dt.normalize().dt.tz_localize(None)

    # A symbol such as NQZ1 means December 2021 and, ten years on, December 2031, so a contract is known by its
    # instrument_id, and its expiry year is the first year ending in that digit at or after it first traded.
    first = df.groupby("instrument_id").agg(sym=("symbol", "first"), seen=("time", "min"))
    def expiry(row):
        month, digit, y = MONTH[row["sym"][-2]], int(row["sym"][-1]), row["seen"].year
        while y % 10 != digit or (y == row["seen"].year and month < row["seen"].month):
            y += 1
        return y * 12 + month
    order = first.apply(expiry, axis=1).to_dict()

    vol = df.groupby(["sess", "instrument_id"])["volume"].sum().unstack(fill_value=0)
    front, cur = {}, None
    for i, s in enumerate(vol.index):
        basis = vol.iloc[i - 1] if i > 0 else vol.iloc[i]
        best = basis.idxmax()
        if cur is None or (order[best] > order[cur] and basis[best] > basis[cur]):
            cur = best
        front[s] = cur
    df["front"] = df["sess"].map(front)
    c = df[df["instrument_id"] == df["front"]].sort_values("time")
    c = c[~c["time"].duplicated(keep="last")]
    out = c.set_index("time")[["open", "high", "low", "close", "volume"]].astype(float)
    out["contract"] = c["instrument_id"].to_numpy()
    rolls = c.groupby("sess")["symbol"].first()
    rolls = rolls[rolls != rolls.shift()]
    share = c.groupby("sess")["volume"].sum() / df.groupby("sess")["volume"].sum()
    return out, rolls, share, ratio_adjust(out, df)


def ratio_adjust(out, df):
    """The same bars with every price before a roll multiplied by new close / old close in the last hour (or minute)
    both contracts traded before the roll. Returns (adjusted bars, number of rolls, rolls with no shared bar)."""
    con = out["contract"].to_numpy()
    starts = np.flatnonzero(con[1:] != con[:-1]) + 1                 # first bar of each new contract
    closes = {k: g.set_index("time")["close"] for k, g in df[df["instrument_id"].isin(set(con))].groupby("instrument_id")}
    mult = np.ones(len(out)); no_shared = 0
    for i in starts:
        t0, old, new = out.index[i], con[i - 1], con[i]
        a, b = closes[old], closes[new]
        a, b = a[a.index < t0], b[b.index < t0]
        both = a.index.intersection(b.index)
        if len(both):
            f = b.loc[both[-1]] / a.loc[both[-1]]
        elif len(b):
            f = b.iloc[-1] / a.iloc[-1]; no_shared += 1                 # no bar in common: each contract's last close before the roll
        else:
            f = out["open"].iloc[i] / out["close"].iloc[i - 1]; no_shared += 1
        mult[:i] *= float(f)
    adj = out.copy()
    for col in ("open", "high", "low", "close"):
        adj[col] = out[col].to_numpy() * mult
    return adj, len(starts), no_shared


def hourly_from_minutes(m1):
    tp = (m1["high"] + m1["low"] + m1["close"]) / 3
    g = m1.assign(pv=tp * m1["volume"]).groupby(pd.Grouper(freq="1h"))
    h = g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"),
              volume=("volume", "sum"), pv=("pv", "sum"), contract=("contract", "last"))
    h = h[h["volume"] > 0]
    h["vwap"] = h["pv"] / h["volume"]
    h["contract"] = h["contract"].astype("int64")
    return h[["open", "high", "low", "close", "volume", "vwap", "contract"]]


def selftest():
    """Made-up prices: two contracts, the far one always 1% above the near one. After adjustment the series must move
    exactly as the near one does, with no jump at the roll, and the last contract's own prices must be untouched."""
    rng = np.random.default_rng(4)
    t = pd.date_range("2015-03-02 00:00", periods=24 * 20, freq="1h", tz="UTC")
    base = 100 * np.exp(np.cumsum(rng.normal(0, 0.002, len(t))))
    rows = []
    for iid, sym, k, vol in ((11, "NQH5", 1.00, np.where(np.arange(len(t)) < 240, 900, 50)), (22, "NQM5", 1.01, np.where(np.arange(len(t)) < 240, 60, 800))):
        rows.append(pd.DataFrame(dict(ts_event=t.strftime("%Y-%m-%dT%H:%M:%S.000000000Z"), instrument_id=iid, open=base * k, high=base * k * 1.001,
                                      low=base * k * 0.999, close=base * k, volume=vol, symbol=sym)))
    rows.append(rows[0].assign(instrument_id=33, symbol="NQH5-NQM5", close=-1.0, open=-1.0, high=-1.0, low=-1.0))      # a spread: must be ignored
    out, rolls, share, (adj, n, miss) = continuous(pd.concat(rows, ignore_index=True), "NQ")
    assert n == 1 and miss == 0 and list(rolls) == ["NQH5", "NQM5"], (n, miss, list(rolls))
    i = int(np.flatnonzero(np.diff(out["contract"].to_numpy()) != 0)[0]) + 1
    assert abs(out["close"].iloc[i] / out["close"].iloc[i - 1] / (base[i] / base[i - 1]) - 1.01) < 1e-9          # the raw series jumps 1%
    assert np.allclose(adj["close"].to_numpy(), base * 1.01) and np.allclose(adj["high"].to_numpy(), base * 1.01 * 1.001)
    assert (adj.iloc[i:][["open", "high", "low", "close"]].to_numpy() == out.iloc[i:][["open", "high", "low", "close"]].to_numpy()).all()
    assert (adj["volume"] == out["volume"]).all() and (out[["open", "close"]] > 0).all().all()
    print("OK: spreads ignored, one roll found, adjusted series has no jump and follows the contract's own moves")


def main():
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    ap = argparse.ArgumentParser()
    ap.add_argument("zip")
    ap.add_argument("--dry", action="store_true", help="report only, write nothing")
    a = ap.parse_args()
    df, meta = read_zip(a.zip)
    q = meta.get("query", {})
    schema = q.get("schema")
    if schema not in ("ohlcv-1m", "ohlcv-1h"):
        sys.exit(f"Schema is {schema!r}; this tool takes ohlcv-1m or ohlcv-1h.")
    need = {"ts_event", "instrument_id", "open", "high", "low", "close", "volume", "symbol"}
    if not need <= set(df.columns):
        sys.exit(f"Columns missing: {sorted(need - set(df.columns))}. Turn the symbol column on in the portal.")
    if df["open"].abs().median() > 1e7:
        sys.exit("Prices look like raw integers. Ask the portal for decimal prices.")
    roots = sorted({re.sub(r"\.(FUT|[cvn]\.\d+)$", "", s) for s in q.get("symbols", [])})
    print(f"{os.path.basename(a.zip)}: {schema}, {len(df):,} rows, products {', '.join(roots)}")
    os.makedirs(OUT, exist_ok=True)
    for root in roots:
        if root not in MARKET:
            print(f"{root}: not one of the lab's markets, skipped")
            continue
        m = MARKET[root]
        out, rolls, share, (adj, n_rolls, no_shared) = continuous(df, root)
        bad = int((out[["open", "high", "low", "close"]] <= 0).sum().sum())
        print(f"{root} -> {m}: {len(out):,} bars, {out.index[0]} to {out.index[-1]}, {out['contract'].nunique()} contracts, "
              f"front contract's median share of the day's volume {share.median():.3f}, lowest {share.min():.3f}, prices at or below zero: {bad}")
        print("  rolls: " + ", ".join(f"{d.date()} {s}" for d, s in rolls.items()))
        jump = (out["open"] / out["close"].shift(1) - 1)[out["contract"].diff().fillna(0) != 0].abs()
        jump_adj = (adj["open"] / adj["close"].shift(1) - 1)[out["contract"].diff().fillna(0) != 0].abs()
        print(f"  roll adjustment: {n_rolls} rolls, {no_shared} without a shared bar; median jump at a roll {jump.median() * 100:.3f}% before, {jump_adj.median() * 100:.3f}% after")
        if a.dry:
            continue
        if schema == "ohlcv-1m":
            out.to_csv(os.path.join(OUT, f"{m}_fut_1m.csv.gz"))
            hourly_from_minutes(out).to_csv(os.path.join(OUT, f"{m}_fut_1h.csv.gz"))
        else:
            h = out.copy()
            h["vwap"] = np.nan                    # an hour's VWAP cannot be rebuilt from the hourly bar itself
            h["contract"] = h["contract"].astype("int64")
            h[["open", "high", "low", "close", "volume", "vwap", "contract"]].to_csv(os.path.join(OUT, f"{m}_fut_1h_long.csv.gz"))
            adj.to_csv(os.path.join(OUT, f"{m}_fut_1h_long_adj.csv.gz"))      # prices ratio-adjusted at rolls, for tests that hold trades
    print("Done." if not a.dry else "Dry run: nothing written.")


if __name__ == "__main__":
    main()
