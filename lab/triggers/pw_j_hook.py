"""J-hook: a strong run, a shallow pause above the 20-bar average, then a close beyond the previous bar (PatternsWizard's rule).

Source: PatternsWizard, "J hook pattern explained: tested on 6 markets", https://patternswizard.com/j-hook-pattern/
(read on 2026-12-31 through the page-reading helper; the detection rule was read word for word).
The page says the textbook gives no numbers and that this is its own written version. Bullish, at bar t: the highest
high of the last 9 bars was made 4 to 9 bars ago, so 3 to 8 bars of decline follow it; the advance into that high,
measured from the lowest low of the 10 bars ending at the high, is at least 4 ATR(14) and lasts at least 3 bars; the
decline gives back less than half of the advance and never closes below the 20-bar average; the signal is a close above
the previous bar's high. Bearish is the mirror image.
Kept: every number above (9, 4 to 9, 10, 4 ATR, 3 bars, one half, 20 bars), both sides, entry after the signal bar.
Changed: daily bars became 1-hour bars; the page's stop at the low of the decline and its 2:1 target are not used,
because the screen applies its own exits. "The last 9 bars" is read as the 9 bars before the signal bar, which is the
reading that gives the page's "3 to 8 bars of decline". ATR is a plain 14-bar average of the true range.
What the source reports (daily bars, six asset classes, 1970 to 2026, before costs): bullish 62,017 cases, target hit
37.3% against 37.4% on random dates; bearish 48,436 cases, 16.6% against 16.3%. Its verdict: no clear edge.
Nothing here is expected to be special.
Not `flag_break` (a break of the whole pause after a 5 ATR move within 10 bars), not the built-in breakout (the close
here only has to clear the previous bar, not the run's high).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="pw_j_hook",
    source='PatternsWizard, "J hook pattern explained: tested on 6 markets", https://patternswizard.com/j-hook-pattern/',
    summary="+1 when a rise of `adv` ATR or more peaked 4 to 9 bars ago, the pause since gave back less than half of it and never closed under the 20-bar average, and this bar closes above the previous bar's high; -1 for the mirror image.",
    variants=[{"adv": 4.0}],
    timed=False,
)


def _side(h, l, c, atr, ma_ok, adv):
    """Bullish side. Pass negated lows and highs (and the mirrored average test) for the bearish side."""
    top9 = h.rolling(9).max().shift(1)                  # highest high of the 9 bars before this one
    low10 = l.rolling(10).min()                         # lowest low of the 10 bars ending at each bar
    low3 = l.rolling(3).min()                           # lowest low of the last 3 of those bars
    out = pd.Series(False, index=h.index)
    done = pd.Series(False, index=h.index)
    for k in range(4, 10):                              # the high was made k bars ago
        peak = h.shift(k)
        is_top = (peak == top9) & ~done
        done = done | (peak == top9)
        base = low10.shift(k)
        rise = peak - base
        long_enough = base < low3.shift(k)              # the low sits 3 or more bars before the high
        dip = l.rolling(k - 1).min().shift(1)           # lowest low of the k-1 bars of decline
        held = ma_ok.rolling(k - 1).min().shift(1) == 1
        out = out | (is_top & (rise >= adv * atr) & long_enough & (peak - dip < 0.5 * rise) & held)
    return out & (c > h.shift(1))


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    ma = c.rolling(20).mean()
    adv = float(p["adv"])
    up = _side(h, l, c, atr, (c >= ma).astype(float), adv)
    dn = _side(-l, -h, -c, atr, (c <= ma).astype(float), adv)
    return np.where(up & ~dn, 1, np.where(dn & ~up, -1, 0))
