"""Davey's inside/outside pairs with momentum: an inside bar next to an outside bar, direction from the last close.

Source: K. Davey, "15 BEST Price Action Trading Patterns", kjtradingsystems.com/15-algo-trading-price-patterns.html
(the author's own public page; read on 2026-12-25 through the page-reading helper), patterns 12 "Outside Inside With
Momentum" and 13 "Inside Outside With Momentum".
Pattern 12 as the page's code has it: the previous bar is inside the one before it (lower high, higher low) and the
current bar is outside the previous bar (higher high, lower low); long if the close is above the close BCount bars
ago, short if below. Pattern 13: the previous bar is outside the one before it and the current bar is inside the
previous bar; same momentum test.
Kept: both two-bar shapes and the momentum test. BCount = 1 is the only number the page prints (the code's default).
The author treats it as an input to be searched, so 1 is a placeholder, not a tested setting; no other value is
added here, because any other would be the lab's own.
Changed: the page exits after a set number of bars; the screen applies its own exits. The page names daily bars
(Mexican peso for 12, heating oil for 13); here it runs on 1-hour bars.
What the source reports: results only as pictures of "non optimized" equity curves, no numbers; the author says the
patterns came out of a search across markets and that no pattern works everywhere.
Left out from the same page: 1 and 2 (a bar count with a pullback: `a158_cntd` family, and no usable numbers), 3 and 4
(built-in streak), 5, 6, 9, 10, 11, 15 (candle shapes registered or left out before, and not defined on the page),
7 and 8 (pivot levels, a failed class), 14 (any inside or outside bar: too loose to be an event).
Not `double_inside`, `crabel_idnr`, `strong_bar_inside` or `hikkake`: none of those needs an outside bar.
"""
import numpy as np
import pandas as pd

TRIGGER = dict(
    name="davey_inout_momentum",
    source='K. Davey, "15 BEST Price Action Trading Patterns", patterns 12 and 13, https://kjtradingsystems.com/15-algo-trading-price-patterns.html',
    summary="An inside bar followed by an outside bar (outside_last=1), or an outside bar followed by an inside bar (outside_last=0): +1 if the close is above the close mom bars ago, -1 if below.",
    variants=[{"outside_last": 1, "mom": 1}, {"outside_last": 0, "mom": 1}],
    timed=False,
)


def event(df, p):
    h, l, c = df["high"], df["low"], df["close"]
    inside = (h < h.shift(1)) & (l > l.shift(1))         # this bar within the bar before it
    outside = (h > h.shift(1)) & (l < l.shift(1))        # this bar beyond the bar before it on both sides
    if int(p["outside_last"]) == 1:
        shape = inside.shift(1, fill_value=False) & outside
    else:
        shape = outside.shift(1, fill_value=False) & inside
    m = int(p["mom"])
    up = shape & (c > c.shift(m))
    dn = shape & (c < c.shift(m))
    return np.where(up, 1, np.where(dn, -1, 0))
