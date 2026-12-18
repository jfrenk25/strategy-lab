"""Change of character: in a run of lower highs and lower lows, the first close above the last lower high (and the mirror).

Sources. The idea came from the paper track: Mahadzva, "Smart Money or Costly Folklore? A Systematic Evaluation of
ICT/Smart-Money-Concepts Trading Rules in G10 FX", SSRN 7430998 (posted September 2026), read as an abstract only on
2026-12-18. Its headline rule is a "change of character" together with a "fair value gap" on 1-hour EURUSD and AUDUSD;
the author finds the pattern does not work as taught, that fading it did better, and that even the fade fails a
correction for the number of tries. The abstract gives no numbers for the pattern, so the definition comes from a
second page read the same day through the page-reading helper: Tradeify, "Change of Character (CHoCH)"
(tradeify.co/education/change-of-character-choch, updated 16 November 2026; a prop firm's page).
The rule as that page gives it: a swing high is a bar whose high is above the highs of the three bars before it and
the three bars after it (a swing low is the mirror), usable once the three later bars have closed. An uptrend is at
least two higher highs and two higher lows; a downtrend at least two lower highs and two lower lows. A bearish
change of character is the first bar that CLOSES below the most recent higher low of an uptrend; a bullish one is
the first close above the most recent lower high of a downtrend. A wick through the level does not count. Some
teachers call the event a "market structure shift" when the break comes with a fast move that leaves a fair value
gap; the page treats that as an optional filter.
The page's own count (S&P and Nasdaq futures, 5-minute bars, ten weeks of 2026, 79 events, no costs): price closed
back through the level within 24 bars in 77% of scored cases. So neither source claims the event works as a
reversal signal; the screen tries both following and fading it.
Kept: the three-bar swing rule, the trend count, the break by a close of the latest swing only, one event per swing.
Changed or added by the lab:
- 1-hour bars and fifteen markets (the page counts 5-minute index futures; the paper uses four currency pairs).
- "Two higher highs and two higher lows" is read as: the last three confirmed swing highs rise and the last three
  confirmed swing lows rise (two rises each). The mirror for a downtrend.
- Setting `fvg` = 1 keeps only breaks that come with a three-bar gap in the break's direction, completed on the
  breaking bar or the bar before it and at least 0.25 times the average range of the 24 bars before (the size
  floor is the lab's, the same as the smaller setting of the registered `fair_value_gap`). `fvg` = 0 is the plain event.
  The gap version is in the code but NOT among the settings screened: counted before any result, on fifteen markets
  in the screen years, it fired 350 times (12 to 37 a market), far too few to screen. The plain event fired about
  1,700 times with three-bar swings. The second setting screened is the page's own two-bar swing, which it reports
  as giving about half as many events again.
- The "reclaim" (a close back through the level) is not coded: the lab's standard exits handle what comes after.
Not `dow_swing` (a break of the last swing high AFTER a higher low, from a zigzag: here the break comes while the
swings are still falling, with no higher low asked for), not the built-in breakout or sweep (fixed look-back, no
trend count), not `fair_value_gap` (the gap alone) and not `order_block_retest` (a return to a zone after the break).
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="choch_break",
    source='Mahadzva, "Smart Money or Costly Folklore? A Systematic Evaluation of ICT/Smart-Money-Concepts Trading Rules in G10 FX", SSRN 7430998 (2026, abstract only); Tradeify, "Change of Character (CHoCH)", https://tradeify.co/education/change-of-character-choch (2026)',
    summary="+1 at the first close above the latest swing high while the last three swing highs and swing lows were each lower than the one before; -1 for the mirror image. Swings have `pivot` bars on each side.",
    variants=[{"pivot": 3, "fvg": 0}, {"pivot": 2, "fvg": 0}],
    timed=False,
)


def event(df, p):
    w = int(p["pivot"]); need_gap = int(p["fvg"]) == 1
    h = df["high"].to_numpy(float); l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    n = len(df); out = np.zeros(n, dtype=np.int64)
    avg = (df["high"] - df["low"]).rolling(24).mean().shift(3).to_numpy(float)     # the 24 bars before a three-bar pattern
    highs = []; lows = []                 # confirmed swing values, oldest first (the last three are enough)
    high_live = False; low_live = False   # the latest swing on each side has not been closed through yet
    for i in range(2 * w, n):
        j = i - w                         # bar j now has w closed bars on each side
        if h[j] > h[j - w:j].max() and h[j] > h[j + 1:i + 1].max():
            highs.append(h[j]); highs = highs[-3:]; high_live = True
        if l[j] < l[j - w:j].min() and l[j] < l[j + 1:i + 1].min():
            lows.append(l[j]); lows = lows[-3:]; low_live = True
        if len(highs) < 3 or len(lows) < 3:
            continue
        down = highs[0] > highs[1] > highs[2] and lows[0] > lows[1] > lows[2]
        up = highs[0] < highs[1] < highs[2] and lows[0] < lows[1] < lows[2]
        if high_live and c[i] > highs[2]:
            high_live = False
            if down:
                gap = False
                if need_gap:
                    for m in (i - 1, i):
                        if avg[m] > 0 and l[m] - h[m - 2] >= 0.25 * avg[m]:
                            gap = True
                if gap or not need_gap:
                    out[i] = 1
        if low_live and c[i] < lows[2]:
            low_live = False
            if up:
                gap = False
                if need_gap:
                    for m in (i - 1, i):
                        if avg[m] > 0 and l[m - 2] - h[m] >= 0.25 * avg[m]:
                            gap = True
                if gap or not need_gap:
                    out[i] = -1
    return out
