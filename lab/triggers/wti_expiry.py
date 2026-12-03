"""The day the front WTI crude oil future stops trading, once a month.

Source: Quantpedia, "Crude Oil Futures Expiration" (the blog post's title on its list page; the search result calls it
"WTI Futures Expiration Effects on ETF Returns"), 2 December 2026, quantpedia.com/crude-oil-futures-expiration/, read
in full on 2026-12-03 through the page-reading helper. Paper file: `quantpedia_crude_oil_expiration`.
The post's finding: being short the oil fund USO (and, more weakly, SPY) from the close before the expiration day D to
the close of D + 1 made money over 136 expirations, 2015 to 2026, with most of it in the earlier years and no costs
counted. Its calendar rule: trading ends three business days before the 25th calendar day of the month before
delivery, or before the business day preceding the 25th when the 25th is not a business day.
Kept: the calendar rule and the direction (down).
Changed: the event fires once, on the first bar of day D (UTC date), instead of holding a short to the close of
D + 1. Business days are taken as weekdays; exchange holidays are not known here, so around a holiday the day can be
off by one. It is applied to every market, although the source is about an oil fund and a stock fund.
Not `turn_of_month` (the month's edges), not `opex_week` (the Monday of the third Friday's week), not
`month_end_reversal` (days counted from the month's last weekday).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="wti_expiry",
    source='Quantpedia, "Crude Oil Futures Expiration", 2 December 2026, https://quantpedia.com/crude-oil-futures-expiration/',
    summary="-1 on the first bar of the day the front WTI future expires: three weekdays before the 25th (or before the weekday preceding it).",
    variants=[{"back": 3}],
    timed=True,
)


def _expiry_day(year, month, back):
    d = pd.Timestamp(year=year, month=month, day=25)
    while d.dayofweek >= 5:                 # the 25th on a weekend: step back to the weekday before it
        d -= pd.Timedelta(days=1)
    n = 0
    while n < back:
        d -= pd.Timedelta(days=1)
        if d.dayofweek < 5:
            n += 1
    return d.day


def event(df, p):
    idx = df.index
    back = int(p["back"])
    ym = idx.year * 100 + idx.month
    days = {k: _expiry_day(k // 100, k % 100, back) for k in np.unique(ym)}
    exp_day = np.array([days[k] for k in ym])
    on_day = np.asarray(idx.day) == exp_day
    date = np.asarray(idx.normalize())
    first_bar = np.r_[True, date[1:] != date[:-1]]
    return np.where(on_day & first_bar, -1, 0)
