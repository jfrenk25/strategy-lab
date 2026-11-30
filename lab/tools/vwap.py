"""VWAP from futures bars with real volume. Data comes from tools/fetch_futures_volume.py (run on Jeff's PC).

    from tools import vwap
    m1 = vwap.load("NAS100")                       # 1-minute futures bars, UTC, with a `contract` column
    m1["vwap"] = vwap.anchored(m1, "session")      # restarts at 18:00 New York time, when the CME day begins
    m1["vwap_rth"] = vwap.anchored(m1, "rth")      # restarts at 09:30 New York time; empty before 09:30

Check the files after a download:  python lab/tools/vwap.py check
Self-test on made-up bars (no data needed):  python lab/tools/vwap.py selftest

Rules this tool keeps
- A bar's VWAP uses that bar and earlier bars of the same session only. Nothing looks ahead.
- The VWAP restarts when the anchor time passes AND when the front contract changes, because prices are not adjusted
  at a roll and two contracts' prices must not be averaged together.
- Typical price (high + low + close) / 3 stands for each minute's trades: the usual chart approximation.
- Compare a future's price with the future's VWAP. The lab's other bars are a CFD's and sit a little away from the
  future (the basis), so a CFD price against a futures VWAP is wrong by that gap.
- USDJPY and USDCAD: the futures are quoted the other way round. `load(..., lab_quote=True)` flips prices to the lab's
  direction (1 / price, high and low swapped). Volume is in contracts either way.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data_fut")
INVERTED = ("USDJPY", "USDCAD")
NY = "America/New_York"


def path(market, bar="1m"):
    return os.path.join(DATA, f"{market}_fut_{bar}.csv.gz")


def have(market, bar="1m"):
    return os.path.exists(path(market, bar))


def load(market, bar="1m", lab_quote=True):
    """Futures bars for a lab market. Raises FileNotFoundError with a plain message when the file is not there."""
    p = path(market, bar)
    if not os.path.exists(p):
        raise FileNotFoundError(f"No futures bars for {market}: run lab/tools/fetch_futures_volume.py on the PC and commit {os.path.basename(p)}")
    df = pd.read_csv(p, index_col="time", parse_dates=True)
    df.index = pd.to_datetime(df.index, utc=True)
    if lab_quote and market in INVERTED:
        o, h, l, c = 1 / df["open"], 1 / df["low"], 1 / df["high"], 1 / df["close"]
        df = df.assign(open=o, high=h, low=l, close=c)
        if "vwap" in df.columns:
            df["vwap"] = np.nan          # an average of prices does not flip to the average of flipped prices: rebuild it from 1-minute bars
    return df


def _daynum(days):
    """Whole days since 1970 for an index of midnights, whatever unit the index stores its times in."""
    return np.asarray((days.tz_localize(None) - pd.Timestamp("1970-01-01")) // pd.Timedelta(days=1))


def session_id(index, anchor="session"):
    """A number that changes each time the anchor passes. anchor: "session" (18:00 New York), "rth" (09:30 New York,
    and NaN outside 09:30 to 16:00), "utc_day", or "week" (the 18:00 New York session start on Sunday)."""
    ny = index.tz_convert(NY)
    if anchor == "session":
        day = (ny + pd.Timedelta(hours=6)).normalize()                # 18:00 becomes midnight of the trading day
        return pd.Series(_daynum(day), index=index, dtype="float64")
    if anchor == "rth":
        mins = ny.hour * 60 + ny.minute
        inside = (mins >= 570) & (mins < 960)
        return pd.Series(np.where(inside, _daynum(ny.normalize()).astype("float64"), np.nan), index=index)
    if anchor == "utc_day":
        return pd.Series(_daynum(index.normalize()), index=index, dtype="float64")
    if anchor == "week":
        day = (ny + pd.Timedelta(hours=6)).normalize()
        monday = day - pd.to_timedelta(day.dayofweek, unit="D")
        return pd.Series(_daynum(monday), index=index, dtype="float64")
    raise ValueError(f"unknown anchor {anchor!r}")


def _groups(df, anchor):
    """Group keys: the session, and the contract when the file has one, so a roll inside a session starts a new group.
    Bars outside the anchor's hours have a NaN key and get a NaN VWAP."""
    sid = session_id(df.index, anchor)
    return [sid, df["contract"]] if "contract" in df.columns else [sid]


def anchored(df, anchor="session"):
    """Running VWAP that restarts at each anchor and at each change of contract. Same index as df."""
    key = _groups(df, anchor)
    tp = (df["high"] + df["low"] + df["close"]) / 3
    vol = df["volume"].astype(float)
    cum_pv = (tp * vol).groupby(key).cumsum()
    cum_v = vol.groupby(key).cumsum()
    return (cum_pv / cum_v).where(cum_v > 0)


def bands(df, anchor="session", k=1.0):
    """VWAP and bands k volume-weighted standard deviations either side, restarted like the VWAP."""
    key = _groups(df, anchor)
    tp = (df["high"] + df["low"] + df["close"]) / 3
    vol = df["volume"].astype(float)
    cv = vol.groupby(key).cumsum()
    m1 = (tp * vol).groupby(key).cumsum() / cv
    m2 = (tp * tp * vol).groupby(key).cumsum() / cv
    sd = np.sqrt((m2 - m1 * m1).clip(lower=0))
    return m1, m1 - k * sd, m1 + k * sd


def check():
    """After a download: what is on disk, how the volume is spread over the day, and how far the future sits from the lab's CFD bars."""
    import lab
    found = False
    for m in ("NAS100", "SPX500", "USA30", "XAUUSD", "USOIL", "EURUSD", "GBPUSD", "AUDUSD", "USDJPY", "USDCAD"):
        if not have(m, "1h"):
            print(f"{m:7s} no futures file")
            continue
        found = True
        f = load(m, "1h")
        hours = f.index.tz_convert(NY).hour
        share = f["volume"].groupby(hours).mean()
        peak, lunch = share.get(10, np.nan), share.get(12, np.nan)
        line = f"{m:7s} {len(f):6d} hourly bars {f.index[0].date()} to {f.index[-1].date()}, {f['contract'].nunique()} contracts, 10:00/12:00 New York volume {peak / lunch:.2f}x"
        try:
            cfd = lab.load_market(m)[0]["close"]
            j = pd.concat([f["close"], cfd], axis=1, keys=["fut", "cfd"]).dropna()
            gap = (j["fut"] / j["cfd"] - 1) * 100
            r = np.corrcoef(j["fut"].pct_change().dropna(), j["cfd"].pct_change().dropna())[0, 1]
            line += f"; against the CFD: {len(j)} shared hours, median gap {gap.median():+.3f}%, hourly-return correlation {r:.3f}"
        except Exception as e:                                       # the check is a report, not a gate
            line += f"; CFD comparison skipped ({type(e).__name__})"
        print(line)
    if not found:
        print("No futures files yet. Run lab/tools/fetch_futures_volume.py on the PC, commit lab/data_fut, and run this again.")


def selftest():
    """Made-up bars: the running VWAP must match a slow bar-by-bar sum, restart at the anchor and at a roll, and not look ahead."""
    rng = np.random.default_rng(7)
    idx = pd.date_range("2026-03-05 00:00", periods=6000, freq="1min", tz="UTC")          # spans the March clock change
    idx = idx[rng.random(len(idx)) > 0.1]                                                 # some minutes have no trade
    c = 20000 + np.cumsum(rng.normal(0, 3, len(idx)))
    df = pd.DataFrame(dict(open=c, high=c + rng.random(len(idx)) * 4, low=c - rng.random(len(idx)) * 4, close=c,
                           volume=rng.integers(1, 500, len(idx)).astype(float),
                           contract=np.where(np.arange(len(idx)) < len(idx) * 0.55, 111, 222)), index=idx)
    for anchor in ("session", "rth", "utc_day", "week"):
        fast = anchored(df, anchor)
        sid = session_id(df.index, anchor)
        slow, pv, v, last = [], 0.0, 0.0, None
        for i in range(len(df)):
            k = (sid.iloc[i], df["contract"].iloc[i])
            if np.isnan(k[0]):
                slow.append(np.nan); last = None
                continue
            if k != last:
                pv = v = 0.0; last = k
            tp = (df["high"].iloc[i] + df["low"].iloc[i] + df["close"].iloc[i]) / 3
            pv += tp * df["volume"].iloc[i]; v += df["volume"].iloc[i]
            slow.append(pv / v)
        slow = np.array(slow)
        assert np.allclose(fast.to_numpy(), slow, equal_nan=True, rtol=1e-12, atol=1e-8), anchor
        cut = len(df) * 2 // 3                                       # cutting the future off must not change the past
        assert np.allclose(anchored(df.iloc[:cut], anchor).to_numpy(), fast.to_numpy()[:cut], equal_nan=True), anchor
        mid, lo, hi = bands(df, anchor, 2.0)
        assert np.allclose(mid.to_numpy(), fast.to_numpy(), equal_nan=True, rtol=1e-9, atol=1e-6), anchor
        ok = mid.notna()
        assert ((lo[ok] <= mid[ok] + 1e-9) & (hi[ok] >= mid[ok] - 1e-9)).all(), anchor
    ny = df.index.tz_convert(NY)
    first = anchored(df, "session")[(ny.hour == 18) & (ny.minute == 0)]
    tp = ((df["high"] + df["low"] + df["close"]) / 3).loc[first.index]
    assert len(first) >= 3 and np.allclose(first, tp), "VWAP must restart at 18:00 New York time on both sides of the clock change"
    print("OK: VWAP matches the slow sum for every anchor, restarts at the anchor and at a roll, and does not look ahead")


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(HERE, ".."))
    (selftest if sys.argv[1:] == ["selftest"] else check)()
