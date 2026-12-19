"""Prospect theory value of the recent return distribution at an extreme.

Source: Barberis, Mukherjee and Wang, "Prospect Theory and Stock Returns: An Empirical Test", Review of Financial
Studies 29(11), 2016, pages 3068-3107 (working-paper copy of November 2014 read on 2026-12-19 at runi.ac.il;
Sections 1 and 2 word for word, the results only as a summary). The paper takes a stock's last 60 monthly returns
as a lottery with 60 equally likely outcomes and scores it the way Tversky and Kahneman (1992) say people score a
gamble: gains and losses are valued with v(x) = x^0.88 for a gain and -2.25 (-x)^0.88 for a loss, and the
probabilities are bent so that the most extreme gain and the most extreme loss count for more than 1/60
(w(P) = P^g / (P^g + (1-P)^g)^(1/g), g = 0.61 for gains and 0.69 for losses, applied to cumulative probabilities
counted in from each tail). The sum is the stock's "TK" value. The paper's finding: stocks with a high TK earn
lower returns in the next month, stocks with a low TK higher ones.
Kept: the TK formula with the paper's four numbers, and 60 returns.
Changed: the paper sorts thousands of stocks against each other each month, on monthly returns in excess of the
market (it says raw returns give similar results). Here it is one market, raw hourly close-to-close returns, and
the event fires when TK first moves above the 95% quantile (+1) or below the 5% quantile (-1) of its own previous
500 bars. Those two numbers are the lab's, the same as in `realized_skew` and `signed_jump`. The second variant
(120 returns, five trading days of 24 hours) is the lab's as well. The paper's direction is the fade side.
Not the same as `realized_skew` (third moment only) or `zmove` (one move against volatility): TK mixes the average
return, the loss-heavy weighting and both tails. The paper itself says the last month's return takes a large part
of the effect, and that it is strongest in small, hard-to-trade stocks, which the lab's markets are not. Nothing
special is expected.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="prospect_tk",
    source='Barberis, Mukherjee and Wang, "Prospect Theory and Stock Returns: An Empirical Test", Review of Financial Studies 29(11), 2016 (formula from Tversky and Kahneman 1992)',
    summary="+1 when the prospect theory value of the last n hourly returns is unusually high against its own past; -1 when unusually low.",
    variants=[{"n": 60}, {"n": 120}],
    timed=False,
)

ALPHA, LAM, GAMMA, DELTA = 0.88, 2.25, 0.61, 0.69


def _w(P, g):
    return P ** g / (P ** g + (1.0 - P) ** g) ** (1.0 / g)


def event(df, p):
    n = int(p["n"])
    c = df["close"].to_numpy(dtype=float)
    m = len(c)
    r = np.full(m, np.nan)
    r[1:] = c[1:] / c[:-1] - 1.0
    k = np.arange(n + 1) / n
    # weight of the i-th most extreme loss / gain (i = 0 is the most extreme)
    wl = np.diff(_w(k, DELTA))
    wg = np.diff(_w(k, GAMMA))
    tk = np.full(m, np.nan)
    if m > n:
        win = np.lib.stride_tricks.sliding_window_view(r[1:], n)     # row j covers returns j+1 .. j+n
        s = np.sort(win, axis=1)                                     # ascending: most negative first
        ok = ~np.isnan(s).any(axis=1)
        neg = s < 0
        pos = s > 0
        v = np.where(pos, np.abs(s) ** ALPHA, np.where(neg, -LAM * np.abs(s) ** ALPHA, 0.0))
        # ascending position a = 0..n-1: a loss at position a is the (a+1)-th most extreme loss;
        # a gain at position a is the (n-a)-th most extreme gain. Zero returns carry no value.
        wmat = np.where(neg, wl[None, :], np.where(pos, wg[::-1][None, :], 0.0))
        val = (v * wmat).sum(axis=1)
        val[~ok] = np.nan
        tk[n:] = val
    x = pd.Series(tk, index=df.index)
    prev = x.shift(1)
    hi = prev.rolling(500).quantile(0.95)
    lo = prev.rolling(500).quantile(0.05)
    above = (x > hi)
    below = (x < lo)
    first_up = above & ~(above.shift(1, fill_value=False))
    first_dn = below & ~(below.shift(1, fill_value=False))
    return np.where(first_up, 1, np.where(first_dn, -1, 0))
