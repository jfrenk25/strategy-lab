"""Which month of the quarter to own (Quantpedia, "Earnings-Calendar Seasonality in SPY", 4 December 2026).

The post's four composite rules, long the S&P 500 or flat, one calendar month at a time.
Months of a quarter: M1 = Jan, Apr, Jul, Oct; M2 = Feb, May, Aug, Nov; M3 = Mar, Jun, Sep, Dec.
R(month) = last close of the month / last close of the month before - 1.
    composite 1: hold M1 if the M1 of the quarter before rose (R > 0); hold M2 if this quarter's M1 rose; never hold M3.
    composite 2: always hold M1; hold M2 if this quarter's M1 rose; never hold M3.
    composite 3: composite 1, plus hold December if November rose.
    composite 4: composite 2, plus hold December if November rose.
A return of zero or a missing month gives no position. Trades are at month-end closes.

Lab choices where the post is silent or the data differs:
- The post uses SPY total returns; the lab's S&P 500 bars carry no dividends, so the signs come from price returns.
- Cash earns nothing here (the post's "0% cash" version).
- "Month end" is decided from the calendar alone: a day is the last of its month when the next weekday falls in
  another month. If that last weekday is a market holiday the switch happens one trading day late.
- The lab's day rolls at 22:00 UTC, not at the New York close.
"""
import numpy as np
import pandas as pd

IDEA = dict(
    name="spy_earnings_month",
    mode="position",
    paper="quantpedia_spy_earnings_month",
    source='C. Dujava, "Earnings-Calendar Seasonality in SPY: Which Month of the Quarter to Own", Quantpedia, 4 December 2026, quantpedia.com/earnings-calendar-seasonality-in-spy-which-month-of-the-quarter-to-own/ (composites 1 to 4)',
    reason="The post's explanation: most earnings news arrives in the first two months of a quarter, good news tends to come early, and investors over-read second-month reports that repeat the same quarter (it cites Guo and Wachter on correlation neglect).",
    loser="The post names nobody on the other side. Implied: investors who hold through the third month and who buy the second month after a weak first one. It does not show that they lose.",
    grid=[{"composite": 1}, {"composite": 2}, {"composite": 3}, {"composite": 4}],
    markets=["SPX500"],
)


def _target_month(index):
    """For each day: (year, month) of the next weekday after it, which is the month the weight will earn in."""
    nxt = index + pd.Timedelta(days=1)
    nxt = nxt + pd.to_timedelta(np.where(nxt.dayofweek == 5, 2, np.where(nxt.dayofweek == 6, 1, 0)), unit="D")
    return nxt.year * 12 + (nxt.month - 1)


def _one_market(close, comp):
    c = close.dropna()
    if len(c) == 0:
        return pd.Series(dtype=float)
    cur = pd.Series(c.index.year * 12 + (c.index.month - 1), index=c.index)        # month number of each day
    last = c.groupby(cur.to_numpy()).last()                                          # last close of each month in the data
    ret = last / last.shift(1) - 1.0
    ret = ret[last.index.to_series().diff() == 1]                                    # only when the month before is in the data too
    prev_last = cur.map(last.shift(1).where(last.index.to_series().diff() == 1))    # last close of the month before, if present
    to_date = c / prev_last - 1.0                                                    # this month's return so far
    tgt = pd.Series(_target_month(c.index), index=c.index)
    boundary = tgt != cur
    lag1 = pd.Series(np.where(boundary, to_date, (tgt - 1).map(ret)), index=c.index)      # the month before the target month
    lag3 = (tgt - 3).map(ret)                                                        # three months before the target month
    lag3 = lag3.where((tgt - 3) < cur, np.nan)
    moy = tgt % 12                                                                   # 0 = January
    slot = moy % 3                                                                   # 0 = M1, 1 = M2, 2 = M3
    hold_m1 = (slot == 0) & ((lag3 > 0) if comp in (1, 3) else True)
    hold_m2 = (slot == 1) & (lag1 > 0)
    hold_dec = (moy == 11) & (lag1 > 0) if comp in (3, 4) else False
    return (hold_m1 | hold_m2 | hold_dec).astype(float)


def positions(data, p):
    close = data["close"]
    out = {m: _one_market(close[m], p["composite"]) for m in close.columns}
    w = pd.DataFrame(out).reindex(close.index).fillna(0.0)
    n = max(len(close.columns), 1)
    return w / n


def reference(data, p):
    close = data["close"]; comp = p["composite"]
    out = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    n = max(len(close.columns), 1)
    for m in close.columns:
        month_close = {}                       # (year, month) -> last close seen so far in that month
        for d in close.index:
            px = close.at[d, m]
            if px != px:
                continue
            month_close[(d.year, d.month)] = px

            def ret(y, mo):
                while mo < 1:
                    y -= 1; mo += 12
                py, pm = (y, mo - 1) if mo > 1 else (y - 1, 12)
                if (y, mo) in month_close and (py, pm) in month_close:
                    return month_close[(y, mo)] / month_close[(py, pm)] - 1.0
                return float("nan")

            nxt = d + pd.Timedelta(days=1)
            while nxt.dayofweek >= 5:
                nxt += pd.Timedelta(days=1)
            ty, tm = nxt.year, nxt.month
            r1 = ret(ty, tm - 1)               # the month before the target month (may be the month d is in, up to d)
            r3 = ret(ty, tm - 3)
            hold = False
            if tm in (1, 4, 7, 10):
                hold = True if comp in (2, 4) else (r3 > 0)
            elif tm in (2, 5, 8, 11):
                hold = r1 > 0
            elif tm == 12 and comp in (3, 4):
                hold = r1 > 0
            out.at[d, m] = (1.0 if hold else 0.0) / n
    return out
