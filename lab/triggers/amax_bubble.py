"""AMAX(k): a rolling bubble-detection statistic reaching a new record.

Source: Whitehouse, Harvey and Leybourne, "Real-Time Monitoring of Bubbles and Crashes", Oxford Bulletin of Economics
and Statistics 85(3), 2023, and the same authors' "Real-time monitoring procedures for early detection of bubbles",
International Journal of Forecasting 41(3), 2025 (both read on 2026-12-29 through the page reader from the White Rose
repository, eprints.whiterose.ac.uk; the first 40% and 60% word for word, the applications only as a summary). The
statistic is credited there to Astill, Harvey, Leybourne, Sollis and Taylor (2018), which was not opened.
Kept: the statistic. Over the last k bars, A = sum(j * dy_j) / sqrt(sum((j * dy_j)^2)), where dy_j is the j-th
change in the series inside the window (j = 1 is the oldest, j = k the newest). A bubble is signalled when A exceeds
the largest value it took over a training stretch. k = 10 is the papers' setting in their applications; 5 and 15 are
the other two window lengths in their simulations; the training stretch of 200 observations is the simulations' too.
Changed: the papers fix one training stretch, then monitor until the first signal, on quarterly house-price ratios and
daily log bitcoin prices. Here y is the log of the hourly close, the training stretch rolls (the 200 bars before the
current one), and every new record of A is an event. The downward mirror (-1 when A falls below its lowest value of
the previous 200 bars) is the lab's: the papers look for upward bubbles only, and use a different statistic (SMIN)
for the crash after one, which is not written here because its formula was not seen whole.
The papers test no trading rule and report no returns. A weighted k-bar move against its own size is a cousin of
the built-in zmove; the linear weights and the record-of-its-own-past threshold are what differ. Nothing special is
expected.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="amax_bubble",
    source='Whitehouse, Harvey and Leybourne, "Real-Time Monitoring of Bubbles and Crashes", Oxford Bulletin of Economics and Statistics 85(3), 2023; and "Real-time monitoring procedures for early detection of bubbles", International Journal of Forecasting 41(3), 2025',
    summary="+1 when the linearly weighted sum of the last k log changes, divided by its own size, sets a 200-bar high; -1 when it sets a 200-bar low.",
    variants=[{"k": 10, "train": 200}, {"k": 5, "train": 200}, {"k": 15, "train": 200}],
    timed=False,
)


def event(df, p):
    k, train = int(p["k"]), int(p["train"])
    dy = np.log(df["close"]).diff()
    num = pd.Series(0.0, index=df.index)
    den = pd.Series(0.0, index=df.index)
    for j in range(1, k + 1):                     # j = k is the current bar's change, j = 1 the oldest in the window
        term = j * dy.shift(k - j)
        num = num + term
        den = den + term ** 2
    a = num / np.sqrt(den.where(den > 0))
    prev = a.shift(1)
    hi = prev.rolling(train).max()
    lo = prev.rolling(train).min()
    full = prev.rolling(train).count() == train
    return np.where(full & (a > hi), 1, np.where(full & (a < lo), -1, 0))
