"""Wide-ranging bar, then a close beyond the price range around it (Schwager's wide-ranging day system).

Source: J. Schwager and M. Etzkorn, "A Complete Guide to the Futures Market", the wide-ranging day system, as
quoted in the first post of a public forum thread (usethinkscript.com, "Futures strategy: Wide Ranging Days in
ThinkOrSwim", January 2022), read on 2026-12-10 through the page-reading helper, which gave the rules in its own
words. The book itself was not opened (its chapter is behind a paywall).
The rule as the thread quotes it, on daily futures bars: a wide-ranging day is one whose true range is more than k
times the average true range of the past N days (the book's examples: k of 2, N of 10). The price trigger range
(PTR) runs from the lowest true low to the highest true high of the days from N1 before the latest wide-ranging day
to N2 after it; it exists only once those N2 days have passed, and a newer wide-ranging day replaces it. Go long
on a close above the PTR's top and short on a close below its bottom, always in the market (stop and reverse).
Kept: the true-range ratio against the N bars before, the PTR built from true highs and lows, the wait of N2 bars,
and the stop-and-reverse reading: +1 only when the side turns up, -1 only when it turns down, so the same side
never fires twice in a row.
Changed: 1-hour bars instead of days. The system's "always in" holding is not used: the screen applies its own
exits, so only the turn is an event.
Variants: (k 2, N1 2, N2 4) is the book's example ratio with the spans a poster in the thread says the book
suggests (that post was not checked against the book). (k 1.6, N1 1, N2 2) is the default of the thread's script.
N is 10 in both. The script averages the true range Wilder's way; here it is the plain average the quoted text
describes.
Reported results: none in the thread (posters' anecdotes only); the book's own tables were not seen.
Counted on the lab's bars before any result was seen: about 6,700 firings (k of 2) and 9,600 (k of 1.6) on fifteen
markets in the screen years, half up and half down.
Not the built-in big_bar (that fires ON the wide bar, pointing the way it closed; here the wide bar only sets a
range and the event is a later close beyond it, in either direction). Not the built-in breakout (a close beyond a
fixed 24-bar or longer window: here the window is the few bars around the latest wide bar, however old it is).
Not `two_tall` (two tall bars in a row and a close beyond the pair within 5 bars) and not `darvas_box`.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="wrd_range_break",
    source='J. Schwager and M. Etzkorn, "A Complete Guide to the Futures Market" (wide-ranging day system), as quoted at https://usethinkscript.com/threads/futures-strategy-wide-ranging-days-in-thinkorswim.9767/',
    summary="+1 when the close first turns above the range of the bars around the latest wide-ranging bar (true range over k times its 10-bar average), -1 when it first turns below it.",
    variants=[{"k": 2.0, "before": 2, "after": 4}, {"k": 1.6, "before": 1, "after": 2}],
    timed=False,
)

N = 10        # bars before this one that set the average true range


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    pc = c.shift(1)
    th = np.maximum(h, pc.fillna(h))                     # true high and true low
    tl = np.minimum(l, pc.fillna(l))
    tr = th - tl
    atr = tr.rolling(N).mean().shift(1)                  # the N bars before this one
    wide = (tr > p["k"] * atr) & (atr > 0)
    span = p["before"] + p["after"] + 1
    done = wide.shift(p["after"], fill_value=False)      # a wide bar `after` bars ago: its range is now complete
    top = th.rolling(span).max().where(done).ffill().to_numpy()
    bot = tl.rolling(span).min().where(done).ffill().to_numpy()
    cv = c.to_numpy()

    out = np.zeros(len(df), dtype=int)
    side = 0
    for i in range(len(cv)):
        if np.isnan(top[i]) or np.isnan(bot[i]):
            continue
        if cv[i] > top[i] and side != 1:
            side = 1; out[i] = 1
        elif cv[i] < bot[i] and side != -1:
            side = -1; out[i] = -1
    return out
