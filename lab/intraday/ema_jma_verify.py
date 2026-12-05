"""Study 18, after the run: the judged trades recomputed a second way, the timing guard by direct slides, and the financing figure.

    python lab/intraday/ema_jma_verify.py

1. Four markets (gold, Nasdaq 100, EURUSD, Bitcoin): 4-hour bars rebuilt row by row from the raw hourly files with zoneinfo,
   and the script's logic run bar by bar in the order Pine runs it (its own EMA, JMA, ATR, crossunder and state lines).
   Every long trade must match `ema_jma_trades.csv.gz` (entry and exit times and prices, R).
2. The timing guard with np.roll for every slid copy instead of the FFT shortcut, on the same lags.
3. Nights held, counted with zoneinfo. The run's own count was zero for every trade (pandas 3 reads times in microseconds and
   `night_index` assumed nanoseconds; fixed after the run). Only the reported financing figure used it; no check did.
Reads nothing from April 21, 2026 on. Changes no result file.
"""
import os, sys, csv, gzip, datetime as dt
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
import costs
import ema_jma as S

NYZ, UTC = ZoneInfo("America/New_York"), dt.timezone.utc
START, CUT = dt.datetime(2021, 4, 21, tzinfo=UTC), dt.datetime(2026, 4, 21, tzinfo=UTC)


def raw_hourly(m):
    path = os.path.join(S.LAB, "data" if m in costs.SIX else "data_new", f"{m}_1h.csv.gz")
    with gzip.open(path, "rt") as f:
        for row in csv.DictReader(f):
            t = dt.datetime.fromisoformat(row["time"])
            if START <= t < CUT:
                yield t, float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])


def bars_4h(m):
    out, key = [], None
    for t, o, h, l, c in raw_hourly(m):
        loc = t.astimezone(NYZ).replace(tzinfo=None) - dt.timedelta(hours=17)
        k = (loc.date(), loc.hour // 4)
        if k != key:
            out.append([t, o, h, l, c]); key = k
        else:
            b = out[-1]; b[2] = max(b[2], h); b[3] = min(b[3], l); b[4] = c
    return out


def pine_trades(m):
    bars = bars_4h(m); n = len(bars)
    e = {8: None, 13: None, 21: None}; hist = {8: [], 13: [], 21: []}
    beta = 0.45 * 54 / (0.45 * 54 + 2); al = beta; j0 = j1 = j2 = jv = 0.0
    prev = dict(e1=None, e2=None, e3=None, j=None, full=False); state = 0; trs = []; tr_hist = []; atr = None; pc = None
    sig_buy, sig_sell, atrs = [], [], []
    for i, (t, o, h, l, c) in enumerate(bars):
        for N in (8, 13, 21):                                             # ta.ema: na until N bars, then the SMA seed, then the recursion
            hist[N].append(c)
            if i == N - 1: e[N] = sum(hist[N][:N]) / N
            elif i >= N: e[N] = 2 / (N + 1) * c + (1 - 2 / (N + 1)) * e[N]
        j0 = (1 - al) * c + al * j0; j1 = (c - j0) * (1 - beta) + beta * j1
        j2 = (j0 + 2.0 * j1 - jv) * (1 - al) ** 2 + al ** 2 * j2; jv = j2 + jv
        tr = h - l if pc is None else max(h - l, abs(h - pc), abs(l - pc)); pc = c; tr_hist.append(tr)
        if i == 13: atr = sum(tr_hist) / 14
        elif i > 13: atr = (atr * 13 + tr) / 14
        atrs.append(atr)
        e1, e2, e3 = e[8], e[13], e[21]
        full = e3 is not None and e1 > e2 and e2 > e3 and e1 > jv
        al_kosul = full and not prev["full"]
        def xu(a, a1):
            return a is not None and a1 is not None and a < jv and a1 >= prev["j"]
        sat = xu(e1, prev["e1"]) or xu(e2, prev["e2"]) or xu(e3, prev["e3"])
        b_, s_ = False, False
        if al_kosul and state != 1: b_, state = True, 1
        elif sat and state != -1: s_, state = True, -1
        sig_buy.append(b_); sig_sell.append(s_)
        prev = dict(e1=e1, e2=e2, e3=e3, j=jv, full=full)
    cost = costs.COST[m]
    for i in range(n):
        if not sig_buy[i] or i < S.WARMUP or i + 1 >= n: continue
        j = next((k for k in range(i + 1, n) if sig_sell[k]), None)
        if j is not None and j + 1 < n: px, tx = bars[j + 1][1], bars[j + 1][0]
        else: px, tx = bars[-1][4], None
        en = bars[i + 1][1]
        trs.append(dict(t_entry=bars[i + 1][0], t_exit=tx, entry=en, exit=px, r=(px - en - cost * (en + px)) / atrs[i]))
    return trs


def nights(t0, t1):
    f = lambda t: (t.astimezone(NYZ).replace(tzinfo=None) - dt.timedelta(hours=17)).date().toordinal()
    return f(t1) - f(t0)


def main():
    tr = pd.read_csv(os.path.join(HERE, "ema_jma_trades.csv.gz"))
    four = tr[tr["tf"] == "4h"].copy()

    # 1. second way
    total = 0
    for m in ("XAUUSD", "NAS100", "EURUSD", "BTCUSD"):
        mine = four[(four["market"] == m) & (four["side"] == 1)].reset_index(drop=True)
        pt = pine_trades(m)
        assert len(pt) == len(mine), (m, len(pt), len(mine))
        for a, row in zip(pt, mine.itertuples(index=False)):
            assert pd.Timestamp(a["t_entry"]) == pd.Timestamp(row.t_entry), (m, a["t_entry"], row.t_entry)
            assert a["entry"] == row.entry and a["exit"] == row.exit, (m, a, row)
            if a["t_exit"] is not None: assert pd.Timestamp(a["t_exit"]) == pd.Timestamp(row.t_exit)
            assert abs(a["r"] - row.r) <= 1e-6 * max(1.0, abs(row.r)), (m, a["r"], row.r)
        total += len(pt)
        print(f"  {m}: {len(pt)} long trades, all match")
    print(f"1. second way: {total} of {total} trades match (4-hour bars rebuilt row by row, the script's logic bar by bar)")

    # 2. the guard by direct slides
    pos, z = {}, {}
    for m in S.MARKETS:
        b = S.make_bars(S.load_hourly(m), "4h"); n = len(b)
        t = four[(four["market"] == m) & (four["side"] == 1)]
        w = np.zeros(n - S.WARMUP)
        for row in t.itertuples(index=False): w[row.entry_bar - S.WARMUP: row.last_bar - S.WARMUP + 1] = 1.0
        pos[m], z[m] = w, S.moves(b, S.WARMUP)
    u = np.random.default_rng(S.SEED).random(S.N_SLIDE); K = S.SLIDE_DAYS * S.PER_DAY["4h"]
    real = sum(float(pos[m] @ z[m]) for m in pos); copies = np.zeros(S.N_SLIDE)
    for m in pos:
        N = len(z[m]); lags = K + np.floor(u * (N - 2 * K)).astype(int)
        copies += np.array([float(np.roll(pos[m], L) @ z[m]) for L in lags])
    print(f"2. timing guard by direct slides: real total {real:.1f}, beats {(copies < real).mean() * 100:.1f}% of 1,000 slid copies "
          f"(median copy {np.median(copies):.1f})")

    # 3. nights and financing (reported only)
    out = {}
    for side, name in ((1, "long"), (-1, "short")):
        t = four[four["side"] == side].copy()
        t0 = pd.to_datetime(t["t_entry"]); t1 = pd.to_datetime(t["t_exit"])
        t["nights_zi"] = [nights(a.to_pydatetime(), b.to_pydatetime()) for a, b in zip(t0, t1)]
        t["fin"] = -S.FIN_NIGHT * t["entry"] * t["nights_zi"] / t["atr"]
        t["day"] = t0.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
        d = t.groupby("day")["r"].mean(); df = (t["r"] + t["fin"]).groupby(t["day"]).mean()
        out[name] = (t["nights_zi"].mean(), d.mean(), df.mean(), (t["pct"] * 100).mean(), (t["pct"] * 100 - S.FIN_NIGHT * 100 * t["nights_zi"]).mean())
        print(f"3. {name} 4h: {t['nights_zi'].mean():.2f} nights a trade; {d.mean():+.3f}R a day -> {df.mean():+.3f}R after 0.02% a night; "
              f"average trade {out[name][3]:+.3f}% of price -> {out[name][4]:+.3f}%")


if __name__ == "__main__":
    main()
