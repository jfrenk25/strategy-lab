"""Study 8 rules as code. Rules text: predict/RULES.md (Study 8).
One market in, one row per test out. Prices are hundredths of a cent (10000 = $1). Times are seconds after the open."""
from __future__ import annotations
import math
import numpy as np
from numba import njit

DELAYS = (0.05, 0.25, 1.0, 5.0)
MAKERS, TAKERS = ("M1", "M2", "M3", "M4"), tuple(f"T{i}" for i in range(1, 11))
TESTS = [(m, d, q) for m in MAKERS for d in DELAYS for q in ("first", "last")] + [(t, d, "take") for t in TAKERS for d in DELAYS]
PRE = 37000                                # tenths of a second of bitcoin history before the open
AGE, WAIT = 5.0, 3.0


@njit(cache=True)
def before(t, x):                          # trades with time <= x
    return np.searchsorted(t, x, side="right")


@njit(cache=True)
def prevs(sell):                           # index of the latest sell / buy at or before each trade
    n = len(sell); ps = np.full(n, -1, np.int64); pb = np.full(n, -1, np.int64); a = b = -1
    for i in range(n):
        if sell[i]: a = i
        else: b = i
        ps[i] = a; pb[i] = b
    return ps, pb


@njit(cache=True)
def seen(t, y, ps, pb, x):                 # YES bid and YES ask as last seen at time x (-1 if older than 5 seconds)
    j = before(t, x) - 1
    if j < 0: return -1, -1
    b = a = -1
    if ps[j] >= 0 and x - t[ps[j]] <= AGE: b = y[ps[j]]
    if pb[j] >= 0 and x - t[pb[j]] <= AGE: a = y[pb[j]]
    return b, a


@njit(cache=True)
def ask_of(side, b, a):                    # what it costs to take a side: YES at the YES ask, NO at 1 - YES bid
    if side == 1: return a
    return 10000 - b if b >= 0 else -1


@njit(cache=True)
def taker_fee(p):
    x = p / 10000.0
    return 700.0 * x * (1 - x)


@njit(cache=True)
def take(t, y, sell, s, side, limit, d):   # index of the fill, or -1
    i = np.searchsorted(t, s + d, side="left")
    while i < len(t) and t[i] <= s + d + WAIT:
        if sell[i] == (side == 0):
            p = y[i] if side == 1 else 10000 - y[i]
            return i if p <= limit else -1
        i += 1
    return -1


@njit(cache=True)
def makers(t, y, sell, ps, pb, res, d, last, out):   # out[rule] = fills, contracts, profit
    n = len(t)
    c1 = np.full(2, -1e9); c3 = np.full(2, -1e9); lad = np.full((2, 101), -1e9)
    m4 = np.full(2, -1.0); done4 = False
    for i in range(n):
        ti = t[i]
        side = 1 if sell[i] else 0                  # the side a resting bid would be buying
        p = y[i] if side == 1 else 10000 - y[i]     # that side's price in this trade
        if ti >= 840 and ti <= 900 and not done4:
            o = 1 - side; po = 10000 - p            # the taker bought the other side at po
            if po >= 9900 and m4[0] < 0 and m4[1] < 0: m4[o] = ti
            if m4[side] >= 0 and ti >= m4[side] + d and (p < 9900 or (p == 9900 and not last)):
                done4 = True; out[3, 0] += 1; out[3, 1] += 1; out[3, 2] += (10000 if res == side else 0) - 9900
        if ti < 60 or ti > 840: continue
        x = ti - d
        b, a = seen(t, y, ps, pb, x)
        if b < 0 or a < 0 or a <= b or a - b > 500: continue
        bid = b if side == 1 else 10000 - a
        hit = p < bid or (p == bid and not last)
        win = 10000 if res == side else 0
        if hit:
            if 1000 <= b and 10000 - a >= 1000 and b <= 9000 and 10000 - a <= 9000 and ti - c1[side] >= 1:
                c1[side] = ti; out[0, 0] += 1; out[0, 1] += 1; out[0, 2] += win - bid
            if 6000 <= bid <= 9500 and ti - c3[side] >= 1:
                c3[side] = ti; out[2, 0] += 1; out[2, 1] += 1; out[2, 2] += win - bid
        top = min(99, bid // 100); lo = max(1, p // 100)
        got = False
        for L in range(lo, top + 1):
            q = L * 100
            if (p < q or (p == q and not last)) and ti - lad[side, L] >= 5:
                lad[side, L] = ti; got = True; out[1, 1] += 1; out[1, 2] += win - q
        if got: out[1, 0] += 1


@njit(cache=True)
def px_at(px, ds):                         # latest bitcoin price known at ds tenths of a second after the open
    return px[PRE + ds - 1]


@njit(cache=True)
def Phi(z):
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


@njit(cache=True)
def vol(px, ds):                           # per root-second, from the last 180 five-second returns
    v = 0.0
    for k in range(180):
        r = math.log(px_at(px, ds - 50 * k) / px_at(px, ds - 50 * (k + 1)))
        v += r * r
    return math.sqrt(v / 180 / 5)


@njit(cache=True)
def chance_yes(px, ds, K):
    sg = vol(px, ds)
    if sg <= 0: return -1.0
    P = px_at(px, ds); left = 900 - ds / 10
    if ds <= 8400:
        m = math.log(P / K); var = sg * sg * (left - 60 + 20)
    else:
        known = 0.0
        for j in range(8400, ds): known += px[PRE + j] * 0.1
        m = math.log((known + P * left) / 60 / K); var = sg * sg * left ** 3 / 3 / 3600
    return Phi(m / math.sqrt(var))


@njit(cache=True)
def atr14(px, ds):
    tr = 0.0
    for k in range(14):
        e = ds - 600 * k; c = px_at(px, e - 600); h = lo = c
        for j in range(e - 600, e):
            v = px[PRE + j]
            if v > h: h = v
            if v < lo: lo = v
        tr += h - lo
    return tr / 14




@njit(cache=True)
def settle_or_exit(t, y, sell, i, side, d, up, down, res):
    """Profit of a taken contract, with an optional early exit: the side's bid trades at >= up or <= down."""
    e = y[i] if side == 1 else 10000 - y[i]
    pr = -e - taker_fee(e); trig = -1.0
    for j in range(i + 1, len(t)):
        if t[j] > 900: break
        if sell[j] != (side == 1): continue          # only trades where a taker sells this side
        p = y[j] if side == 1 else 10000 - y[j]
        if trig >= 0 and t[j] >= trig + d: return pr + p - taker_fee(p)
        if trig < 0 and (p >= up or p <= down): trig = t[j]
    return pr + (10000 if res == side else 0)


@njit(cache=True)
def takers(t, y, sell, ps, pb, res, px, bv, sv, d, out, orders):
    K = 0.0
    for j in range(PRE - 600, PRE): K += px[j]
    K /= 600
    BIG, NEVER = 10 ** 9, -10 ** 9

    # T1 bitcoin moves first
    ds = 600
    while ds <= 8850:
        r = px_at(px, ds) / px_at(px, ds - 10) - 1
        step = 1
        if abs(r) >= 0.0005:
            side = 1 if r > 0 else 0
            b, a = seen(t, y, ps, pb, ds / 10); q = ask_of(side, b, a)
            if 500 <= q <= 9500:
                orders[0] += 1; step = 600
                i = take(t, y, sell, ds / 10, side, q + 100, d)
                if i >= 0: out[0, 0] += 1; out[0, 1] += 1; out[0, 2] += settle_or_exit(t, y, sell, i, side, d, BIG, NEVER, res)
        ds += step
    # T2 fair value
    ds = 600
    while ds <= 8850:
        step = 10
        b, a = seen(t, y, ps, pb, ds / 10)
        if b >= 0 or a >= 0:
            c = chance_yes(px, ds, K)
            if c >= 0:
                side = -1; q = -1
                if a > 0 and a < 10000 and c * 10000 - a - taker_fee(a) >= 300: side = 1; q = a
                elif b > 0 and b < 10000 and (1 - c) * 10000 - (10000 - b) - taker_fee(10000 - b) >= 300: side = 0; q = 10000 - b
                if side >= 0:
                    orders[1] += 1; step = 600
                    i = take(t, y, sell, ds / 10, side, q + 100, d)
                    if i >= 0: out[1, 0] += 1; out[1, 1] += 1; out[1, 2] += settle_or_exit(t, y, sell, i, side, d, BIG, NEVER, res)
        ds += step
    # T3 near the close
    b, a = seen(t, y, ps, pb, 884.0)
    for side in (1, 0):
        q = ask_of(side, b, a)
        if 9500 <= q <= 9900:
            orders[2] += 1
            i = take(t, y, sell, 884.0, side, 9900, d)
            if i >= 0: out[2, 0] += 1; out[2, 1] += 1; out[2, 2] += settle_or_exit(t, y, sell, i, side, d, BIG, NEVER, res)
            break
    # T4 late favourite with a gap
    for ds in (7200, 7800, 8400):
        g = px_at(px, ds) - K
        if g == 0: continue
        side = 1 if g > 0 else 0
        b, a = seen(t, y, ps, pb, ds / 10); q = ask_of(side, b, a)
        if not (7000 <= q <= 9200): continue
        A = atr14(px, ds)
        if not (20 <= A <= 60 and abs(g) >= 0.5 * A): continue
        orders[3] += 1
        i = take(t, y, sell, ds / 10, side, 9200, d)
        if i >= 0:
            e = y[i] if side == 1 else 10000 - y[i]
            out[3, 0] += 1; out[3, 1] += 1; out[3, 2] += settle_or_exit(t, y, sell, i, side, d, BIG, 0.6 * e, res)
            break
    # T5 with the trend, quick exit
    for ds in range(6600, 7801, 100):
        g = px_at(px, ds) - K; P = px_at(px, ds)
        if g == 0: continue
        side = 1 if g > 0 else 0; w = 1 if g > 0 else -1
        if (P - px_at(px, ds - 9000)) * w <= 0 or (P - px_at(px, ds - 36000)) * w <= 0: continue
        b, a = seen(t, y, ps, pb, ds / 10); q = ask_of(side, b, a)
        if not (5000 <= q <= 8900): continue
        orders[4] += 1
        i = take(t, y, sell, ds / 10, side, 8900, d)
        if i >= 0:
            e = y[i] if side == 1 else 10000 - y[i]
            out[4, 0] += 1; out[4, 1] += 1; out[4, 2] += settle_or_exit(t, y, sell, i, side, d, e + 2000, NEVER, res)
            break
    # T6 to T9: one signal each
    for r in (5, 6, 7, 8):
        side = -1; s = 0.0; lim = 9500
        if r == 5:
            s = 720.0; w = 0
            for k in range(1, 13):
                g = px_at(px, 600 * k) - K; z = 1 if g > 0 else (-1 if g < 0 else 0)
                if k == 1: w = z
                elif z != w: w = 0
                if w == 0: break
            if w != 0: side = 1 if w > 0 else 0
        elif r in (6, 7):
            m = 100 if r == 6 else 600; s = m / 10; B = S = 0.0
            for j in range(PRE, PRE + m): B += bv[j]; S += sv[j]
            if B + S > 0 and abs(B - S) >= 0.5 * (B + S): side = 1 if B > S else 0
        else:
            s = 60.0; g = px_at(px, 600) - K; lim = 7500
            if abs(g) >= 50: side = 1 if g > 0 else 0
        if side >= 0:
            orders[r] += 1
            i = take(t, y, sell, s, side, lim, d)
            if i >= 0: out[r, 0] += 1; out[r, 1] += 1; out[r, 2] += settle_or_exit(t, y, sell, i, side, d, BIG, NEVER, res)
    # T10 the 1-cent sniper
    s = -1.0; side = -1
    b, a = seen(t, y, ps, pb, 870.0)
    if 0 < a <= 100: s = 870.0; side = 1
    elif b >= 0 and 0 < 10000 - b <= 100: s = 870.0; side = 0
    if side < 0:
        for j in range(before(t, 870.0), len(t)):
            if t[j] > 900: break
            o = 0 if sell[j] else 1; p = y[j] if o == 1 else 10000 - y[j]
            if 0 < p <= 100: s = t[j]; side = o; break
    if side >= 0:
        orders[9] += 1
        i = take(t, y, sell, s, side, 100, d)
        if i >= 0 and t[i] <= 900: out[9, 0] += 1; out[9, 1] += 1; out[9, 2] += settle_or_exit(t, y, sell, i, side, d, BIG, NEVER, res)


def run_market(t, y, sell, res_yes, px, bv, sv):
    """Rows: test index, orders (takers only), fills, contracts, profit in hundredths of a cent."""
    t = np.asarray(t, np.float64); y = np.asarray(y, np.int64); sell = np.asarray(sell, np.bool_)
    res = 1 if res_yes else 0
    ps, pb = prevs(sell)
    rows = []
    for d in DELAYS:
        for q in ("first", "last"):
            o = np.zeros((4, 3)); makers(t, y, sell, ps, pb, res, d, q == "last", o)
            for k, m in enumerate(MAKERS): rows.append((TESTS.index((m, d, q)), 0, *o[k]))
        if px is not None:
            o = np.zeros((10, 3)); n = np.zeros(10, np.int64)
            takers(t, y, sell, ps, pb, res, np.asarray(px, np.float64), np.asarray(bv, np.float64), np.asarray(sv, np.float64), d, o, n)
            for k, m in enumerate(TAKERS): rows.append((TESTS.index((m, d, "take")), int(n[k]), *o[k]))
    return sorted(rows)
