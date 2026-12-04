"""The last weekday before a US market holiday.

Source: Robert A. Ariel, "High Stock Returns before Holidays: Existence and Evidence on Possible Causes", Journal of
Finance 45(5), 1990, pages 1611 to 1626. Only the abstract was read (ideas.repec.org, 2026-12-04, through the
page-reading helper). Paper file: `jf_45_5_ariel_pre_holiday`.
The abstract's finding: on the trading day before a holiday market closing, US stocks returned on average 9 to 14
times as much as on other days; over 1963 to 1982 more than a third of the market's total return came on the eight
pre-holiday trading days of each year; the high returns were spread through the day's hours.
Evidence after the sample, seen only as an abstract (Ko and Yang, Critical Finance Review 13, 2024): extended to
1983 to 2019 the effect lives on only in small firms and is no longer significant for large firms, especially after
1990. So the source's own follow-up says not to expect it in an index.
Kept: the day (the last weekday before the holiday) and the direction (up).
Changed and assumed: the abstract does not list the holidays. The eight used here are the eight regular New York
Stock Exchange holidays of 1963 to 1982, from recall and not checked against the paper: New Year's Day, Washington's
Birthday (third Monday of February), Good Friday, Memorial Day (last Monday of May), Independence Day, Labor Day,
Thanksgiving and Christmas. A holiday on a Saturday is taken as kept on the Friday, one on a Sunday on the Monday.
The event fires once, on the first bar at or after `hour` UTC of the pre-holiday day, and the lab's exits replace a
hold to that day's close. It is applied to all fifteen markets, although the source is about US stocks.
Not `turn_of_month`, `opex_week`, `wti_expiry` or `month_end_reversal`: none of those days is tied to a holiday.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="pre_holiday",
    source='Ariel, "High Stock Returns before Holidays: Existence and Evidence on Possible Causes", Journal of Finance 45(5), 1990, https://ideas.repec.org/a/bla/jfinan/v45y1990i5p1611-26.html',
    summary="+1 on the first bar at or after `hour` UTC of the last weekday before each of eight US market holidays.",
    variants=[{"hour": 0}, {"hour": 13}],
    timed=True,
)


def _easter(year):
    """Easter Sunday in the Gregorian calendar (the anonymous Gregorian algorithm)."""
    a = year % 19; b, c = divmod(year, 100); d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 19 * m) // 433
    month = (h + m - 7 * n + 90) // 25
    day = (h + m - 7 * n + 33 * month + 19) % 32
    return pd.Timestamp(year=year, month=month, day=day)


def _nth_weekday(year, month, weekday, n):
    d = pd.Timestamp(year=year, month=month, day=1)
    d += pd.Timedelta(days=(weekday - d.dayofweek) % 7)
    return d + pd.Timedelta(days=7 * (n - 1))


def _observed(d):
    if d.dayofweek == 5: return d - pd.Timedelta(days=1)
    if d.dayofweek == 6: return d + pd.Timedelta(days=1)
    return d


def _holidays(year):
    last_mon_may = pd.Timestamp(year=year, month=5, day=31)
    last_mon_may -= pd.Timedelta(days=last_mon_may.dayofweek)
    return [
        _observed(pd.Timestamp(year=year, month=1, day=1)),
        _nth_weekday(year, 2, 0, 3),
        _easter(year) - pd.Timedelta(days=2),
        last_mon_may,
        _observed(pd.Timestamp(year=year, month=7, day=4)),
        _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 11, 3, 4),
        _observed(pd.Timestamp(year=year, month=12, day=25)),
    ]


def _pre_days(years):
    days = set()
    for y in years:
        hol = set(_holidays(y))
        for d in hol:
            e = d - pd.Timedelta(days=1)
            while e.dayofweek >= 5 or e in hol:
                e -= pd.Timedelta(days=1)
            days.add(e.to_datetime64())
    return days


def event(df, p):
    idx = df.index
    hour = int(p["hour"])
    naive = idx.tz_localize(None) if idx.tz is not None else idx
    years = range(int(naive.year.min()), int(naive.year.max()) + 2)   # next year's New Year can be observed in this one
    pre = np.array(sorted(_pre_days(years)), dtype="datetime64[ns]")
    date = np.asarray(naive.normalize(), dtype="datetime64[ns]")
    ok = np.isin(date, pre) & (np.asarray(naive.hour) >= hour)
    prev_ok = np.r_[False, ok[:-1]] & np.r_[False, date[1:] == date[:-1]]
    return np.where(ok & ~prev_ok, 1, 0)
