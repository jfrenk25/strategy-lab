"""Shared loaders for Study 19 (quantleak.zip list). Read-only use of the lab's price files."""
import os
import numpy as np
import pandas as pd

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NY = "America/New_York"
FIFTEEN = ["BTCUSD", "ETHUSD", "XAUUSD", "USOIL", "GBPJPY", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD",
           "EURJPY", "USA30", "DEU30", "NAS100", "SPX500"]


def h1(m, start="2021-04-21"):
    """The lab's 1-hour CFD bars from April 21, 2021 (rules version 4)."""
    p = os.path.join(LAB, "data_new", f"{m}_1h.csv.gz")
    if not os.path.exists(p):
        p = os.path.join(LAB, "data", f"{m}_1h.csv.gz")
    df = pd.read_csv(p, parse_dates=["time"]).set_index("time")
    return df[df.index >= pd.Timestamp(start, tz="UTC")]


def fut(m, adj=True):
    """CME futures, 1-hour bars, June 2010 to April 2021 (`_adj`: ratio-adjusted at rolls)."""
    p = os.path.join(LAB, "data_fut", f"{m}_fut_1h_long{'_adj' if adj else ''}.csv.gz")
    return pd.read_csv(p, parse_dates=["time"]).set_index("time")


def close_at_16(df):
    """Daily close: the close of the 1-hour bar that starts at 15:00 New York time. Index: New York date."""
    t = df.index.tz_convert(NY)
    sel = df[t.hour == 15]
    s = sel["close"].copy()
    s.index = pd.DatetimeIndex(sel.index.tz_convert(NY).date)
    return s[~s.index.duplicated(keep="last")]


def sessions(df):
    """Daily OHLCV bars for the trading day 18:00 to 17:00 New York, built from 1-hour bars."""
    t = df.index.tz_convert(NY) + pd.Timedelta(hours=6)
    key = pd.DatetimeIndex(t.date)
    g = df.groupby(key)
    out = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                        "close": g["close"].last(), "volume": g["volume"].sum(), "bars": g["close"].size()})
    return out[out["bars"] >= 6].drop(columns="bars")


def wilder_atr(h, l, c, n=14):
    h, l, c = np.asarray(h, float), np.asarray(l, float), np.asarray(c, float)
    tr = np.r_[np.nan, np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))]
    atr = np.full(len(c), np.nan)
    if len(c) > n:
        atr[n] = np.mean(tr[1:n + 1])
        for i in range(n + 1, len(c)):
            atr[i] = (atr[i - 1] * (n - 1) + tr[i]) / n
    return tr, atr
