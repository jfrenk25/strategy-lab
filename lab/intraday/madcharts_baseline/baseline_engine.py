"""Engine for the MadCharts "Baseline" study. Shorts run as longs on prices turned upside down (index 1 of every 2 x n array)."""
import numpy as np, pandas as pd
from numba import njit

RATE = {"gold": 0.00006, "nq": 0.00005}                       # lab/costs.py: per side; the same again on a stopped exit
TOUCH, BREAK, WINDOW, MAXMIN, LOOK = 0.1, 0.5, 8, 7200, 10    # touch within 0.1 ATR, setup dead at 0.5 ATR beyond, 8 bars, 5 days of minutes, slope over 10 bars


def ema(x, n): return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()
def sma(x, n): return pd.Series(x).rolling(n).mean().to_numpy()


class Market:
    def __init__(self, d, rate):
        self.rate = rate; self.d = d; self.t = d.index
        o, h, l, c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.O, self.H, self.L, self.C = np.stack([o, -o]), np.stack([h, -l]), np.stack([l, -h]), np.stack([c, -c])
        self.raw = d["off"].to_numpy(float)
        self.min = np.asarray(d.index.as_unit("s").asi8) // 60
        ny = d.index.tz_convert("America/New_York").tz_localize(None); m = np.asarray(ny.hour * 60 + ny.minute)
        self.day = np.asarray((ny + pd.Timedelta(hours=7)).normalize().as_unit("s").asi8) // 86400   # trading day: 17:00 to 17:00 New York
        self.ctx = context(self.H, self.L, self.O, self.C, self.day, (m + 420) % 1440)
        self.bars = {}

    def tf(self, k):
        if k not in self.bars:
            b = self.min // k; last = np.flatnonzero(np.r_[b[1:] != b[:-1], True]); first = np.r_[0, last[:-1] + 1]
            O, C = self.O[:, first], self.C[:, last]
            H = np.stack([np.maximum.reduceat(self.H[s], first) for s in (0, 1)]); L = np.stack([np.minimum.reduceat(self.L[s], first) for s in (0, 1)])
            pc = np.r_[C[0, 0], C[0, :-1]]; tr = np.maximum(H[0], pc) - np.minimum(L[0], pc)
            atr = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
            nxt = np.r_[self.min[last[:-1] + 1] - self.min[last[:-1]], 99999] <= 5       # the next minute trades soon after this bar
            self.bars[k] = dict(first=first, last=last, O=O, H=H, L=L, C=C, atr=atr, nxt=nxt, id=np.repeat(np.arange(len(last)), last - first + 1))
        return self.bars[k]

    def line(self, k, kind, n):
        B = self.tf(k); key = (kind, n)
        if key not in B: B[key] = (ema if kind == "ema" else sma)(B["C"][0], n)
        return B[key]

    def htf_line(self, k, kind, n):
        """The same baseline on bars four times as long, as known at each minute (last finished bar)."""
        B = self.tf(4 * k); x = self.line(4 * k, kind, n); known = B["id"] - 1; known[B["last"]] += 1
        return np.where(known >= 0, x[np.maximum(known, 0)], np.nan)


@njit(cache=True)
def context(H, L, O, C, day, m):
    """Per side, as known at each minute's close (a long's view; row 1 is upside down). m: minutes since 17:00 New York.
    0 day's high so far, 1 previous day's high, 2 day's open, 3 previous close, 4 an earlier session's high was broken today (1/0)."""
    n = len(day); X = np.full((2, 5, n), np.nan)
    for s in range(2):
        hi = op = pc = ph = np.nan; asia = lon = -np.inf; brk = 0.0; size = 0
        for i in range(n):
            if i == 0 or day[i] != day[i - 1]:
                if i > 0 and size >= 300: ph = hi; pc = C[s, i - 1]
                hi = -np.inf; op = O[s, i]; asia = lon = -np.inf; brk = 0.0; size = 0
            size += 1; hi = max(hi, H[s, i])
            if 180 <= m[i] < 540: asia = max(asia, H[s, i])            # Asia 20:00 to 02:00 New York
            if 600 <= m[i] < 840: lon = max(lon, H[s, i])              # London 03:00 to 07:00
            if m[i] >= 600 and asia > -np.inf and H[s, i] > asia: brk = 1.0
            if m[i] >= 900 and lon > -np.inf and H[s, i] > lon: brk = 1.0   # New York from 08:00 breaks London
            X[s, 0, i], X[s, 1, i], X[s, 2, i], X[s, 3, i], X[s, 4, i] = hi, ph, op, pc, brk
    return X


@njit(cache=True)
def signals(O, H, L, C, atr, base, f, g, ok, nxt, warm, out):
    """Touch of the baseline from the right side, then a candle flip that closes back over both fast lines. Rows: bar, side, flip low, low since the touch."""
    n = 0; N = C.shape[1]; age = np.array([99, 99]); low = np.zeros(2); bear = np.full(2, np.nan)
    for i in range(1, N):
        for s in range(2):
            q = 1.0 if s == 0 else -1.0; b, bp = q * base[i], q * base[i - 1]
            if i >= warm:
                if C[s, i - 1] > bp and L[s, i] <= b + TOUCH * atr[i]:
                    low[s] = L[s, i] if age[s] >= WINDOW else min(low[s], L[s, i]); age[s] = 0
                elif age[s] < WINDOW:
                    age[s] += 1; low[s] = min(low[s], L[s, i])
                if C[s, i] < b - BREAK * atr[i]: age[s] = 99
                if age[s] < WINDOW and C[s, i] > O[s, i] and C[s, i] > bear[s] and C[s, i] > q * f[i] and C[s, i] > q * g[i] and ok[s, i] and nxt[i]:
                    out[n, 0], out[n, 1], out[n, 2], out[n, 3] = i, s, L[s, i], low[s]; n += 1; age[s] = 99
            if C[s, i] < O[s, i]: bear[s] = H[s, i]
    return n


@njit(cache=True)
def simulate(sig, ns, stopkind, xkind, O, H, L, C, raw, last, bid, bO, bL, bC, trail, htf, ctx, rate, lo, hi, out):
    """xkind 0: his scale-out. 2, 3, 5: a fixed target in R. 9: leave when a bar closes back through the slower fast line. One position at a time.
    Rows: entry minute, exit minute, side, R net, R before costs, R at double cost, risk in price, how (0 stop, 1 target, 2 rule, 3 time)."""
    n = 0; busy = -1; N = O.shape[1]
    for z in range(ns):
        b = int(sig[z, 0]); s = int(sig[z, 1]); e = last[b] + 1
        if e <= busy or e < lo or e >= hi: continue
        q = 1.0 if s == 0 else -1.0
        px = O[s, e]; st = sig[z, 2 + stopkind]; risk = px - st; rpx = q * px - raw[e]
        if risk <= 0 or 2 * rate * rpx > risk / 3: continue
        left = 1.0; gross = 0.0; cost = rate * rpx; stop = st; how = 3; be = False
        t1 = t2 = np.inf
        if xkind == 0:
            if ctx[s, 0, e - 1] > px: t1 = ctx[s, 0, e - 1]
            if ctx[s, 1, e - 1] > px: t2 = ctx[s, 1, e - 1]
        elif xkind < 9: t1 = px + xkind * risk
        armed = False; lvl = -np.inf; pend = False; i = e
        while True:
            fill = np.nan
            if pend: fill = O[s, i]; slip = 0.0; how = 2
            else:
                x = max(stop, lvl)
                if L[s, i] <= x: fill = min(x, O[s, i]); slip = 1.0; how = 0 if stop >= lvl else 2
            if not np.isnan(fill):
                gross += left * (fill - px); cost += left * rate * (1 + slip) * (q * fill - raw[i]); break
            if xkind == 0:
                if t1 < np.inf and H[s, i] >= t1:
                    gross += 0.25 * (t1 - px); cost += 0.25 * rate * (q * t1 - raw[i]); left -= 0.25; t1 = np.inf
                    if t2 == np.inf: be = True
                if t2 < np.inf and H[s, i] >= t2:
                    gross += 0.25 * (t2 - px); cost += 0.25 * rate * (q * t2 - raw[i]); left -= 0.25; t2 = np.inf; be = True
                if be: stop = max(stop, px)
                w = q * htf[i]
                if not armed and w >= px + risk and L[s, i] <= w <= H[s, i]: armed = True
                j = bid[i]
                if armed and last[j] == i and bC[s, j] < bO[s, j]: lvl = bL[s, j]
            elif H[s, i] >= t1:
                gross += t1 - px; cost += rate * (q * t1 - raw[i]); how = 1; break
            elif xkind == 9:
                j = bid[i]
                if last[j] == i and bC[s, j] < q * trail[j]: pend = True
            if i - e >= MAXMIN or i == N - 1:
                gross += left * (C[s, i] - px); cost += left * rate * (q * C[s, i] - raw[i]); how = 3; break
            i += 1
        out[n, 0], out[n, 1], out[n, 2], out[n, 3] = e, i, s, (gross - cost) / risk
        out[n, 4], out[n, 5], out[n, 6], out[n, 7] = gross / risk, (gross - 2 * cost) / risk, risk, how
        n += 1; busy = i
    return n


CTXS = ["none", "slope", "openclose", "sessions", "both"]
PAIRS = {"9/18": (9, 18), "5/13": (5, 13), "none": None}
EXITS = {"his": 0, "2R": 2, "3R": 3, "5R": 5, "trail": 9}


def get_signals(M, k, kind, n, pair, ctx):
    B = M.tf(k); base = M.line(k, kind, n); e = B["last"]; X = M.ctx[:, :, e]; C = B["C"]
    if PAIRS[pair]: f, g = M.line(k, "ema", PAIRS[pair][0]), M.line(k, "ema", PAIRS[pair][1])
    ok = np.ones(C.shape, bool)
    if ctx == "slope":
        p = np.r_[np.full(LOOK, np.nan), base[:-LOOK]]; ok = np.stack([base > p, base < p])
    if ctx in ("openclose", "both"): ok &= (C > X[:, 2]) & (C > X[:, 3])
    if ctx in ("sessions", "both"): ok &= X[:, 4] == 1
    out = np.empty((2 * C.shape[1], 4))
    if not PAIRS[pair]:
        ninf = np.full(C.shape[1], np.nan)                    # no fast lines: compare with the baseline itself, which the setup already needs
        f = g = base
    m = signals(B["O"], B["H"], B["L"], C, B["atr"], base, f, g, ok, B["nxt"], max(n, 50) * 3, out)
    return out[:m].copy()


def run(M, sig, k, kind, n, pair, stop, exit_, lo=0, hi=None):
    B = M.tf(k); tr = M.line(k, "ema", PAIRS[pair][1] if PAIRS[pair] else 18)
    key = ("htf", kind, n)
    if key not in B: B[key] = M.htf_line(k, kind, n)
    out = np.empty((len(sig) + 1, 8))
    m = simulate(sig, len(sig), 0 if stop == "flip" else 1, EXITS[exit_], M.O, M.H, M.L, M.C, M.raw, B["last"], B["id"], B["O"], B["L"], B["C"], tr, B[key], M.ctx, M.rate, lo, len(M.t) if hi is None else hi, out)
    return out[:m]
