"""Study 19, part A: each entry's "Ask Claude to ..." line, done as written, in entry order.
Lab prices where the line allows; inputs marked MADE UP where the lab has no data; outside numbers cite their page.
Run from the repo root:  python lab/quantleak/instructions.py > lab/quantleak/instructions_out.txt
"""
import os, sys, math, json
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qlib_data import LAB, NY, FIFTEEN, h1, fut, close_at_16, sessions, wilder_atr
sys.path.insert(0, LAB)
from costs import COST

OUTDIR = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: print(*a)
f2 = lambda x: f"{x:,.2f}"

# ------------------------------------------------------------------ shared data
spx_h = h1("SPX500")
spx = sessions(spx_h)
spx = spx[spx.index <= pd.Timestamp("2026-11-19")]            # the 2026-11-20 session is incomplete in the file
spx_fut_d = close_at_16(fut("SPX500"))
spx_fut_s = sessions(fut("SPX500"))
gold = h1("XAUUSD")


def nq_1m():
    d = pd.read_csv(os.path.join(LAB, "data_fut", "NAS100_fut_1m.csv.gz"), parse_dates=["time"]).set_index("time")
    return d


# ------------------------------------------------------------------ 01-08
def e01():
    t = spx.tail(80)
    h, l = t["high"], t["low"]
    tenkan = (h.tail(9).max() + l.tail(9).min()) / 2
    kijun = (h.tail(26).max() + l.tail(26).min()) / 2
    past = t.iloc[:-26]                                       # the cloud under today was computed 26 sessions ago
    tk_p = (past["high"].tail(9).max() + past["low"].tail(9).min()) / 2
    kj_p = (past["high"].tail(26).max() + past["low"].tail(26).min()) / 2
    span_a = (tk_p + kj_p) / 2; span_b = (past["high"].tail(52).max() + past["low"].tail(52).min()) / 2
    c = t["close"].iloc[-1]
    side = "above" if c > max(span_a, span_b) else "below" if c < min(span_a, span_b) else "inside"
    P("01 Ichimoku. S&P 500 daily sessions (lab CFD, 18:00-17:00 New York). Last 9 sessions, high / low:")
    P("   " + "; ".join(f"{d:%m-%d} {f2(a)} / {f2(b)}" for d, a, b in zip(t.index[-9:], h.tail(9), l.tail(9))))
    P(f"   Tenkan (9) = ({f2(h.tail(9).max())} + {f2(l.tail(9).min())}) / 2 = {f2(tenkan)}; Kijun (26) = ({f2(h.tail(26).max())} + {f2(l.tail(26).min())}) / 2 = {f2(kijun)}")
    P(f"   Cloud under {t.index[-1]:%Y-%m-%d} (from 26 sessions earlier): Span A {f2(span_a)}, Span B {f2(span_b)}. Close {f2(c)} is {side} the cloud; Tenkan {'above' if tenkan > kijun else 'below'} Kijun.")


def e02_32():
    t = spx.tail(14); hh, ll, c = t["high"].max(), t["low"].min(), t["close"].iloc[-1]
    wr = -100 * (hh - c) / (hh - ll)
    P(f"02 Williams %R. S&P 500, 14 sessions to {t.index[-1]:%Y-%m-%d}: highest high {f2(hh)}, lowest low {f2(ll)}, close {f2(c)}.")
    P(f"   %R = -100 x ({f2(hh)} - {f2(c)}) / ({f2(hh)} - {f2(ll)}) = {wr:.1f}")
    return hh, ll, c, wr


def e03_04():
    d = nq_1m(); s = sessions(d); s = s[s.index <= pd.Timestamp("2026-11-26")]
    s["chg"] = np.sign(s["close"].diff())
    s["obv"] = (s["chg"].fillna(0) * s["volume"]).cumsum()
    newhigh = s["close"] >= s["close"].rolling(20).max()
    last = s.index[newhigh.to_numpy()][-1]
    w = s.loc[:last].tail(5)
    P(f"03 On-balance volume. Nasdaq 100 future (real CME volume), five sessions ending {last:%Y-%m-%d}, the latest 20-session closing high:")
    obv = 0.0
    for d_, r in w.iterrows():
        step = r["volume"] if r["chg"] > 0 else -r["volume"] if r["chg"] < 0 else 0
        obv += step
        P(f"   {d_:%m-%d} close {f2(r['close'])} ({'up' if r['chg'] > 0 else 'down' if r['chg'] < 0 else 'flat'}), volume {r['volume']:,.0f}, OBV change {step:+,.0f}, running {obv:+,.0f}")
    obv20 = s.loc[:last, "obv"].tail(20)
    conf = obv20.iloc[-1] >= obv20.max()
    P(f"   The close was a 20-session high; OBV {'was' if conf else 'was not'} at its own 20-session high ({obv20.iloc[-1]:,.0f} vs max {obv20.max():,.0f}): the high was {'confirmed' if conf else 'NOT confirmed (a divergence by the page reading)'}.")
    tp = (s["high"] + s["low"] + s["close"]) / 3; flow = tp * s["volume"]
    up = flow.where(tp.diff() > 0, 0).tail(14).sum(); dn = flow.where(tp.diff() < 0, 0).tail(14).sum()
    b = s.index[-1]
    P(f"04 Money flow index. Nasdaq 100 future, session {b:%Y-%m-%d}: typical price {f2(tp.iloc[-1])} vs {f2(tp.iloc[-2])} the session before, so the bar is {'UP' if tp.iloc[-1] > tp.iloc[-2] else 'DOWN'} flow ({f2(flow.iloc[-1] / 1e9)} bn index-points x contracts).")
    P(f"   14-session up flow / down flow = {up / 1e9:,.1f} / {dn / 1e9:,.1f} = {up / dn:.2f}; MFI = 100 - 100 / (1 + {up / dn:.2f}) = {100 - 100 / (1 + up / dn):.1f}")


def e05():
    g = gold[gold.index >= pd.Timestamp("2026-01-01", tz="UTC")]
    lo_t = g["low"].idxmin(); hi_t = g["high"].idxmax(); lo = g["low"].min(); hi = g["high"].max()
    rng = hi - lo
    P(f"05 Fibonacci. Gold (lab CFD), the swing chosen: 2026 low {f2(lo)} ({lo_t:%Y-%m-%d}) and 2026 high {f2(hi)} ({hi_t:%Y-%m-%d}).")
    if lo_t < hi_t:
        P("   An upswing, so the levels are pullback levels: " + "; ".join(f"{r} -> {f2(hi - r * rng)}" for r in (0.382, 0.5, 0.618)))
    else:
        P("   A downswing, so the levels are bounce levels: " + "; ".join(f"{r} -> {f2(lo + r * rng)}" for r in (0.382, 0.5, 0.618)))
    P(f"   Last price {f2(g['close'].iloc[-1])}. These ratios are conventions: another pair of swing points moves every level, and price is not required to stop on any of them.")


def e06():
    d = pd.read_csv(os.path.join(LAB, "data_1m", "SPX500_1m_full.csv.gz"))
    d["t"] = pd.to_datetime(d["time"], unit="s", utc=True).dt.tz_convert(NY)
    day = d[(d["t"].dt.date == pd.Timestamp("2026-11-19").date()) & (d["t"].dt.time >= pd.Timestamp("09:30").time()) & (d["t"].dt.time < pd.Timestamp("16:00").time())]
    H, L, C = day["high"].max(), day["low"].min(), day["close"].iloc[-1]
    p = (H + L + C) / 3
    P(f"06 Floor pivots. S&P 500 (lab CFD 1-minute bars), New York cash session 9:30-16:00 of Thu 2026-11-19: high {f2(H)}, low {f2(L)}, close {f2(C)}.")
    P(f"   P = ({f2(H)} + {f2(L)} + {f2(C)}) / 3 = {f2(p)}; R1 = 2P - low = {f2(2 * p - L)}; S1 = 2P - high = {f2(2 * p - H)}. They are levels for the next session, Fri 2026-11-20. A 24-hour session would give other numbers.")


def e07():
    t = spx.tail(60).copy()
    hc = (t["open"] + t["high"] + t["low"] + t["close"]) / 4
    ho = np.empty(len(t)); ho[0] = (t["open"].iloc[0] + t["close"].iloc[0]) / 2
    for i in range(1, len(t)):
        ho[i] = (ho[i - 1] + hc.iloc[i - 1]) / 2
    o, h, l, c = t.iloc[-1][["open", "high", "low", "close"]]
    pho, phc = ho[-2], hc.iloc[-2]
    hac = (o + h + l + c) / 4; hao = (pho + phc) / 2
    P(f"07 Heikin-Ashi. S&P 500 session {t.index[-1]:%Y-%m-%d}: open {f2(o)}, high {f2(h)}, low {f2(l)}, close {f2(c)}; previous HA open {f2(pho)}, HA close {f2(phc)}.")
    P(f"   HA close = (O+H+L+C)/4 = {f2(hac)}; HA open = ({f2(pho)} + {f2(phc)}) / 2 = {f2(hao)}; HA high = {f2(max(h, hao, hac))}; HA low = {f2(min(l, hao, hac))}. HA close {'above' if hac > hao else 'below'} HA open: a {'rising' if hac > hao else 'falling'} smoothed bar.")


def e08():
    tr, atr = wilder_atr(spx["high"], spx["low"], spx["close"])
    box = atr[-1]
    P(f"08 Renko. A move of 2.5 boxes in the trend's direction prints 2 bricks; the last half box prints nothing until price covers a full box. "
      f"A reversal prints only after a move of 2 boxes against the last brick's close, and then it prints 1 brick.")
    P(f"   With an S&P 500 box of one daily ATR(14) = {f2(box)} points: from a last up-brick close X, a rise to X + {f2(2.5 * box)} prints 2 up bricks; "
      f"the first down brick prints when the close reaches X - {f2(2 * box)}.")


# ------------------------------------------------------------------ 09-20 (no lab data for most)
def e09_20():
    P("09 Dogs of the Dow. MADE-UP yield table (dividend / price): A 6.1%, B 4.8%, C 4.4%, D 3.9%, E 3.1%, F 2.2% -> ranked A, B, C, D, E, F; with 30 names the top 10 are held, equal weight.")
    P("   What the screen ignores: the ex-date drop (the price falls by about the dividend, so the yield is not extra return); why a yield is high (often a falling price or a coming cut); taxes on dividends; sector clumping; costs of the yearly rebalance.")
    rows = [("A", 900, 7000, 1200, 2600), ("B", 450, 2500, 300, 900), ("C", 300, 6000, 500, 1400)]
    out = []
    for n, ebit, ev, nwc, nfa in rows:
        out.append((n, ebit / ev, ebit / (nwc + nfa)))
    ey = sorted(out, key=lambda x: -x[1]); roc = sorted(out, key=lambda x: -x[2])
    rk = {n: ey.index(next(o for o in ey if o[0] == n)) + 1 + roc.index(next(o for o in roc if o[0] == n)) + 1 for n, _, _ in out}
    P("10 Magic formula. MADE-UP figures ($m): A EBIT 900, EV 7,000, NWC 1,200, net fixed assets 2,600; B 450, 2,500, 300, 900; C 300, 6,000, 500, 1,400.")
    P("   " + "; ".join(f"{n}: EY {e*100:.1f}%, ROC {r*100:.1f}%" for n, e, r in out) + " -> rank sums " + ", ".join(f"{k} {v}" for k, v in sorted(rk.items(), key=lambda x: x[1])) + " (lowest is best; no third ratio added).")


def e11():
    rets = {}
    for m in FIFTEEN:
        c = close_at_16(h1(m)) if m not in ("BTCUSD", "ETHUSD") else h1(m)["close"].resample("1D").last().dropna().tz_localize(None)
        c = c[c.index <= pd.Timestamp("2026-11-19")]
        rets[m] = c.iloc[-1] / c[c.index <= c.index[-1] - pd.Timedelta(days=365)].iloc[-1] - 1
    s = pd.Series(rets).sort_values()
    pct = s.rank(pct=True) * 100
    P("11 CAN SLIM. Percentile rank of the 12-month return to 2026-11-19 across the lab's 15 markets (highest = 100):")
    P("   " + "; ".join(f"{m} {s[m]*100:+.0f}% -> {pct[m]:.0f}" for m in s.index[::-1]))
    P("   Checklist, not scored: C (current quarterly earnings), A (annual earnings), N (new product or high), S (supply and demand), L (leader), I (institutional sponsorship), M (market direction).")
    return s


def e12_17():
    P("12 Long straddle. MADE-UP premiums on S&P 500 at strike 7,100: call 175, put 195 -> debit 370; breakevens 7,100 + 370 = 7,470 and 7,100 - 370 = 6,730; max loss 370. The short straddle's loss is uncapped.")
    P("13 Long strangle. Real Cboe roll prints of 2026-11-20 (one-month SPX): put 7,090 at 201.70 (PUT index roll) and call 7,095 at 172.92 (BXM roll) -> debit 374.62;"
      " breakevens 7,090 - 374.62 = 6,715.38 and 7,095 + 374.62 = 7,469.62; max loss 374.62. (Both expire the same day, as the page requires.)")
    P("14 Call butterfly. MADE-UP: strikes 7,050 / 7,100 / 7,150, debit 14 -> max profit (7,100 - 7,050) - 14 = 36 at 7,100; max loss 14.")
    pv = 100 * math.exp(-0.0416 * 28 / 365)
    P(f"15 Box spread. Strike distance 100 points, rate 4.16% (Cboe's 3-month bill rate in the 2026-11-20 PUT roll), 28 days to 2026-12-18 -> fair price 100 x e^(-0.0416 x 28/365) = {pv:.2f}.")
    P("   Why the traded price will not match: bid-ask on four legs, fees, the box's implied rate differs from bills (credit and margin terms), early exercise on American-style options (SPX is European), and dividends on stock options.")
    P("16 Delta hedge. MADE-UP: long 10 calls with delta 0.45, multiplier 100 -> short 0.45 x 100 x 10 = 450 shares. A gap moves the price before you can rehedge; the hedge was set for the old delta,"
      " so the miss is about gamma x gap per share (and a short-option book loses on it), and nothing in the one-line hedge covers it.")
    P("17 Volatility arbitrage. Rough P&L ~ vega x (implied vol - realised vol) - hedging error. When implied is rich, the usual book is short the option and delta-hedged; a short option's loss is not capped by the premium.")


def e18(nq_d, sp_d):
    r = pd.DataFrame({"nq": nq_d.pct_change(), "sp": sp_d.pct_change()}).dropna()
    fit = r[r.index < pd.Timestamp("2026-01-01")]; score = r[r.index >= pd.Timestamp("2026-01-01")]
    b, a = np.polyfit(fit["sp"], fit["nq"], 1)
    e = score["nq"] - (a + b * score["sp"])
    w = e.tail(61)
    z = (w.iloc[-1] - w.iloc[:-1].mean()) / w.iloc[:-1].std(ddof=1)
    P(f"18 Residual stat arb. Model fit on April 2021 to December 2025: Nasdaq 100 daily return = {a*100:+.3f}% + {b:.2f} x S&P 500 return. Residual on {e.index[-1]:%Y-%m-%d}: {e.iloc[-1]*100:+.2f}%;"
      f" against the 60 residuals before it, z = {z:+.2f}.")
    P("   The threshold k is not picked here: it is your choice, to be written down before any test.")


def e19():
    rows = []
    for m in ("SPX500", "XAUUSD", "EURUSD"):
        c = close_at_16(h1(m)); c = c[c.index <= pd.Timestamp("2026-11-19")]
        r12 = c.iloc[-1] / c.iloc[-253] - 1; vol = c.pct_change().tail(60).std() * np.sqrt(252)
        rows.append((m, r12, vol, np.sign(r12) * 0.10 / vol))
    P("19 Trend following. Sign of the trailing 252-day return, scaled to a 10% volatility target (60-day volatility), at 2026-11-19:")
    P("   " + "; ".join(f"{m}: {r*100:+.1f}% -> sign {int(np.sign(r)):+d}, vol {v*100:.1f}%, weight {w:+.2f}" for m, r, v, w in rows))


def e20():
    d, drop, tax, spread = 0.50, 0.46, 0.075, 0.03
    P(f"20 Dividend capture. MADE-UP: dividend {d:.2f}, ex-date drop {drop:.2f} -> residual {d - drop:+.3f}; minus tax ({tax:.3f}, 15% of the dividend) and spread ({spread:.2f}) -> {d - drop - tax - spread:+.3f} a share.")


# ------------------------------------------------------------------ 21-37
def perf(r):
    eq = (1 + r).cumprod(); yrs = len(r) / 252
    return dict(total=eq.iloc[-1] - 1, cagr=eq.iloc[-1] ** (1 / yrs) - 1, sharpe=r.mean() / r.std() * np.sqrt(252), maxdd=(eq / eq.cummax() - 1).min())


def e21():
    for label, px in (("S&P 500 future, June 2010 to April 2021", spx_fut_d[spx_fut_d.index <= pd.Timestamp("2021-04-20")]),
                      ("S&P 500 CFD, April 2021 to November 2026 (price only)", close_at_16(spx_h))):
        r = px.pct_change().fillna(0)
        pos = (px.rolling(50).mean() > px.rolling(200).mean()).astype(float).where(px.rolling(200).mean().notna())
        pos = pos.fillna(0)
        trades = pos.diff().abs().fillna(0)
        strat = pos.shift(1).fillna(0) * r - trades.shift(1).fillna(0) * 2 * COST["SPX500"]
        live = px.index >= px.index[199]
        a, b = perf(strat[live]), perf(r[live])
        P(f"21 Moving-average cross, {label}: long when SMA50 > SMA200 else flat, fee {2*COST['SPX500']*100:.3f}% a switch, {int(trades[live].sum())} switches, in the market {pos[live].mean()*100:.0f}% of days.")
        P(f"   Rule: total {a['total']*100:+.0f}%, CAGR {a['cagr']*100:.1f}%, Sharpe {a['sharpe']:.2f}, max drawdown {a['maxdd']*100:.1f}%. Buy and hold: total {b['total']*100:+.0f}%, CAGR {b['cagr']*100:.1f}%, Sharpe {b['sharpe']:.2f}, max drawdown {b['maxdd']*100:.1f}%.")


def e22():
    P("22 EMA weights. Weight of the price 10 bars ago = alpha x (1 - alpha)^10, alpha = 2 / (n + 1):")
    P("   " + "; ".join(f"n {n}: alpha {2/(n+1):.4f} -> {2/(n+1)*(1-2/(n+1))**10*100:.2f}% (newest {2/(n+1)*100:.2f}%)" for n in (5, 12, 26, 50, 200)))


def e23():
    c = spx["close"]
    e12 = c.ewm(span=12, adjust=False).mean(); e26 = c.ewm(span=26, adjust=False).mean()
    macd = e12 - e26; sig = macd.ewm(span=9, adjust=False).mean()
    a12, a26, a9 = 2 / 13, 2 / 27, 2 / 10
    P("23 MACD by hand. S&P 500 daily closes; alphas 2/13, 2/27, 2/10; the averages run from April 2021 so they are settled:")
    for i in range(-3, 0):
        P(f"   {c.index[i]:%m-%d}: P {f2(c.iloc[i])}; EMA12 = {a12:.4f} x {f2(c.iloc[i])} + {1-a12:.4f} x {f2(e12.iloc[i-1])} = {f2(e12.iloc[i])}; "
          f"EMA26 = {a26:.4f} x {f2(c.iloc[i])} + {1-a26:.4f} x {f2(e26.iloc[i-1])} = {f2(e26.iloc[i])}; MACD {macd.iloc[i]:+.2f}; signal = {a9:.1f} x {macd.iloc[i]:+.2f} + {1-a9:.1f} x {sig.iloc[i-1]:+.2f} = {sig.iloc[i]:+.2f}")


def e24():
    s = spx_fut_s[spx_fut_s.index <= pd.Timestamp("2021-04-20")]
    hi_prior = s["high"].rolling(20).max().shift(1); hi_same = s["high"].rolling(20).max()
    honest = (s["close"] > hi_prior); cheat_close = (s["close"] > hi_same); cheat_touch = (s["high"] >= hi_same)
    d = s.index[honest.to_numpy()][-1]
    P(f"24 Donchian. S&P 500 future sessions, June 2010 to April 2021. Channel from the 20 prior sessions: {int(honest.sum())} closes above it.")
    P(f"   With the same session's high inside the channel: a close above it is impossible ({int(cheat_close.sum())} cases), and 'high touches the channel' is true on every new 20-session high ({int(cheat_touch.sum())} sessions).")
    P(f"   Example {d:%Y-%m-%d}: prior-session channel {f2(hi_prior[d])}, that day's high {f2(s.loc[d,'high'])}. A test that fills a buy stop at the same-bar channel buys at the day's own high,"
      " a level only known after the session ended: that is the cheat.")


def e25():
    t = spx.tail(6)
    P("25 True range by hand. S&P 500 sessions:")
    for i in range(1, 6):
        H, L, pc = t["high"].iloc[i], t["low"].iloc[i], t["close"].iloc[i - 1]
        P(f"   {t.index[i]:%m-%d}: H-L {H-L:.2f}, |H-prevC| {abs(H-pc):.2f}, |L-prevC| {abs(L-pc):.2f} -> TR {max(H-L, abs(H-pc), abs(L-pc)):.2f}")
    _, atr = wilder_atr(spx["high"], spx["low"], spx["close"])
    e = spx["close"].iloc[-1]
    P(f"   Wilder ATR(14) = {atr[-1]:.2f}. A long bought at the {spx.index[-1]:%m-%d} close {f2(e)}: stop = {f2(e)} - 3 x {atr[-1]:.2f} = {f2(e - 3*atr[-1])}; it trails up from the highest price after entry.")


def e26():
    t = spx.tail(120); h, l, c = t["high"].to_numpy(), t["low"].to_numpy(), t["close"].to_numpy()
    trend = 1 if c[1] >= c[0] else -1; sar = min(l[0], l[1]) if trend == 1 else max(h[0], h[1]); ep = max(h[0], h[1]) if trend == 1 else min(l[0], l[1]); af = 0.02
    log = []
    for i in range(2, len(c)):
        nxt = sar + af * (ep - sar); flip = ""; old_af = af
        if trend == 1:
            nxt = min(nxt, l[i-1], l[i-2])
            if l[i] < nxt: trend = -1; nxt = ep; ep = l[i]; af = 0.02; flip = "FLIP to short"
            elif h[i] > ep: ep = h[i]; af = min(af + 0.02, 0.2)
        else:
            nxt = max(nxt, h[i-1], h[i-2])
            if h[i] > nxt: trend = 1; nxt = ep; ep = h[i]; af = 0.02; flip = "FLIP to long"
            elif l[i] < ep: ep = l[i]; af = min(af + 0.02, 0.2)
        log.append((t.index[i], nxt, ep, old_af, af, flip, trend)); sar = nxt
    P("26 Parabolic SAR, S&P 500 sessions, the last 8 steps (SAR used that session, best price EP, alpha before -> after):")
    for d, s_, e_, a0, a1, fl, tr in log[-8:]:
        P(f"   {d:%m-%d} {'long ' if tr == 1 else 'short'} SAR {f2(s_)} EP {f2(e_)} alpha {a0:.2f} -> {a1:.2f}{'  (alpha up: new extreme)' if a1 > a0 else ''} {fl}")


def e27():
    def adx(h, l, c, n=14):
        sys.path.insert(0, os.path.join(LAB, "triggers"))
        import importlib.util
        sp = importlib.util.spec_from_file_location("q", os.path.join(LAB, "triggers", "ql_adx_donchian.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
        return m._adx(np.asarray(h, float), np.asarray(l, float), np.asarray(c, float), n)
    s = pd.concat([spx_fut_s[spx_fut_s.index <= pd.Timestamp("2021-04-20")], spx[spx.index >= pd.Timestamp("2021-04-21")]])
    hi = s["high"].rolling(20).max().shift(1); lo = s["low"].rolling(20).min().shift(1)
    up = (s["close"] > hi).to_numpy(); dn = (s["close"] < lo).to_numpy()
    sig = (up & ~np.r_[False, up[:-1]]) | (dn & ~np.r_[False, dn[:-1]])
    a = adx(s["high"], s["low"], s["close"])
    kept = sig & (a >= 25)
    P(f"27 ADX filter on a Donchian 20 rule, S&P 500 daily, June 2010 to November 2026: {int(sig.sum())} breakout signals; with ADX(14) >= 25, {int(kept.sum())} remain; the filter removes {int(sig.sum()-kept.sum())} ({(1-kept.sum()/sig.sum())*100:.0f}%).")


def e28():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    t = spx.tail(300).copy()
    _, atr = wilder_atr(t["high"], t["low"], t["close"], 20)
    mid = t["close"].ewm(span=20, adjust=False).mean(); up = mid + 2 * atr; dn = mid - 2 * atr
    v = t.iloc[60:]; up, dn, mid = up[60:], dn[60:], mid[60:]
    out_up = v["close"] > up; out_dn = v["close"] < dn
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
    ax.plot(v.index, v["close"], color="#1f2937", lw=1.1, label="S&P 500 close")
    ax.plot(v.index, mid, color="#6b7280", lw=0.8, label="EMA 20")
    ax.fill_between(v.index, dn, up, color="#93c5fd", alpha=0.25, label="EMA 20 +/- 2 ATR(20)")
    ax.scatter(v.index[out_up], v["close"][out_up], color="#059669", s=18, zorder=3, label=f"close above ({int(out_up.sum())})")
    ax.scatter(v.index[out_dn], v["close"][out_dn], color="#dc2626", s=18, zorder=3, label=f"close below ({int(out_dn.sum())})")
    ax.set_title("Keltner channel on S&P 500 daily sessions (lab CFD)", fontsize=10); ax.legend(fontsize=7, loc="upper left"); ax.grid(alpha=0.2)
    fig.tight_layout(); fig.savefig(os.path.join(OUTDIR, "keltner_spx.png")); plt.close(fig)
    P(f"28 Keltner. Plotted in keltner_spx.png: S&P 500 sessions {v.index[0]:%Y-%m-%d} to {v.index[-1]:%Y-%m-%d}, EMA20 +/- 2 x ATR(20). Closes outside: {int(out_up.sum())} above, {int(out_dn.sum())} below, of {len(v)}.")


def e29():
    px = spx_fut_d[spx_fut_d.index <= pd.Timestamp("2021-04-20")]
    r = px.pct_change()
    sgn = np.sign(px.shift(1) / px.shift(253) - 1)
    strat = (sgn * r).dropna(); bh = r[strat.index]
    a, b = perf(strat), perf(bh)
    P(f"29 Time-series momentum. One futures series: S&P 500, June 2010 to April 2021. Lookback k = 12 months = 252 trading days (P[t-1] / P[t-253] - 1); position = its sign.")
    P(f"   Long {(sgn[strat.index] > 0).mean()*100:.0f}% of days, short {(sgn[strat.index] < 0).mean()*100:.0f}%. Rule CAGR {a['cagr']*100:.1f}%, Sharpe {a['sharpe']:.2f}, max drawdown {a['maxdd']*100:.1f}%; buy and hold {b['cagr']*100:.1f}%, {b['sharpe']:.2f}, {b['maxdd']*100:.1f}% (no costs).")


def e30():
    c = spx["close"].tail(20).to_numpy(); n = 14
    g = l = 0.0; rows = []
    for i in range(1, len(c)):
        ch = c[i] - c[i - 1]; up, dn = max(ch, 0), max(-ch, 0)
        if i < n: g += up; l += dn; rows.append(None); continue
        if i == n: g = (g + up) / n; l = (l + dn) / n
        else: g = (g * (n - 1) + up) / n; l = (l * (n - 1) + dn) / n
        rows.append(100 - 100 / (1 + g / l) if l > 0 else 100.0)
    first = next(i for i, v in enumerate(rows) if v is not None) + 1
    P(f"30 RSI(14) on the last 20 S&P 500 closes: no value for closes 1 to 14; the first average needs 14 changes, so RSI is first defined at close {first + 1} of 20 ({spx.index[-20 + first]:%Y-%m-%d}).")
    P("   RSI from there: " + ", ".join(f"{v:.1f}" for v in rows if v is not None))


def e31():
    s = pd.concat([spx_fut_s[spx_fut_s.index <= pd.Timestamp("2021-04-20")], spx[spx.index >= pd.Timestamp("2021-04-21")]])
    mid = s["close"].rolling(20).mean(); sd = s["close"].rolling(20).std(ddof=0)
    up = mid + 2 * sd; dn = mid - 2 * sd
    P("31 Bollinger. Rule chosen before counting: FADE (buy at the lower band, sell at the upper).")
    P(f"   S&P 500 daily, June 2010 to November 2026: closes above the upper band {int((s['close'] > up).sum())}, below the lower band {int((s['close'] < dn).sum())};"
      f" sessions whose high touched the upper band {int((s['high'] >= up).sum())}, whose low touched the lower band {int((s['low'] <= dn).sum())}, of {int(mid.notna().sum())} sessions.")


def e33():
    s = spx; tp = (s["high"] + s["low"] + s["close"]) / 3
    sma = tp.rolling(20).mean(); mad = tp.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    cci = (tp - sma) / (0.015 * mad)
    inside = ((cci.abs() <= 100) & cci.notna()).sum() / cci.notna().sum()
    P("33 CCI's 0.015. From the definition, CCI = 100 when TP sits 1.5 mean absolute deviations above its average (0.015 x 100 = 1.5). Lambert chose the scale so that most readings fall between -100 and +100:"
      f" for bell-shaped deviations, 1.5 MAD is about 1.2 standard deviations, about 77% of cases. On S&P 500 daily sessions 2021-2026, {inside*100:.0f}% of CCI(20) readings are inside +/-100.")


def e34_36():
    a = close_at_16(spx_h); b = close_at_16(h1("USA30")); df = pd.DataFrame({"sp": a, "dj": b}).dropna()
    form = df.iloc[:252]; trade = df.iloc[252:378]
    na, nb = df["sp"] / form["sp"].iloc[0], df["dj"] / form["dj"].iloc[0]
    spread = na - nb; sdv = spread.iloc[:252].std(ddof=1); mu = spread.iloc[:252].mean()
    tr = spread.iloc[252:378]
    opened = int(((tr.abs() > 2 * sdv) & ~(tr.abs().shift(1) > 2 * sdv)).sum())
    P(f"34 Distance pair, S&P 500 vs Dow (lab CFD daily). Formation {form.index[0]:%Y-%m-%d} to {form.index[-1]:%Y-%m-%d}: both scaled to 1 at the start; spread = S&P - Dow; "
      f"formation mean {mu:+.4f}, sd {sdv:.4f}. Entry when the spread is beyond +/-{2*sdv:.4f} (2 sd), exit when it is back at 0 (the paper exits when the prices cross).")
    P(f"   Trading window {trade.index[0]:%Y-%m-%d} to {trade.index[-1]:%Y-%m-%d}: {opened} entries; spread ranged {tr.min():+.4f} to {tr.max():+.4f}.")
    la, lb = np.log(df["sp"]), np.log(df["dj"]); half = len(df) // 2
    bb, aa = np.polyfit(lb.iloc[:half], la.iloc[:half], 1)
    e1 = la.iloc[:half] - (aa + bb * lb.iloc[:half]); e2 = la.iloc[half:] - (aa + bb * lb.iloc[half:])
    z = (e2 - e1.mean()) / e1.std(ddof=1)
    P(f"35 Cointegration. log S&P = {aa:.3f} + {bb:.3f} x log Dow, fitted on {df.index[0]:%Y-%m-%d} to {df.index[half-1]:%Y-%m-%d} only. Scored on {df.index[half]:%Y-%m-%d} to {df.index[-1]:%Y-%m-%d}:"
          f" z from {z.min():+.1f} to {z.max():+.1f}, last {z.iloc[-1]:+.1f}; |z| > 2 on {(z.abs() > 2).mean()*100:.0f}% of days. A z that stays far from 0 means the first-half relation did not hold.")
    x = e2; dx = x.diff().dropna(); xl = x.shift(1).dropna().loc[dx.index]
    bslope, _ = np.polyfit(xl, dx, 1)
    if bslope < 0:
        hl = math.log(2) / (-math.log(1 + bslope))
        P(f"36 OU half-life of that second-half spread: b = {bslope:.4f}, kappa = {-math.log(1+bslope):.4f}, half-life = {hl:.0f} trading days. Against a 20-day holding rule (ours, for the example): "
          f"{'shorter' if hl < 20 else 'longer'} than the holding rule.")
    else:
        P(f"36 OU half-life: b = {bslope:+.4f} is not negative, so this spread shows no pull back to its mean in the sample: no half-life.")


def e37():
    d = nq_1m(); t = d.index.tz_convert(NY)
    day = d[(t.date == pd.Timestamp("2026-11-25").date())]
    tt = day.index.tz_convert(NY)
    sess = day[(tt.time >= pd.Timestamp("09:30").time()) & (tt.time < pd.Timestamp("16:00").time())]
    tp = (sess["high"] + sess["low"] + sess["close"]) / 3
    tape = sess.head(5)
    P("37 VWAP. Nasdaq 100 future, Wed 2026-11-25 from 9:30 New York, the first five 1-minute bars as the tape (price = (H+L+C)/3):")
    cum_pv = cum_v = 0.0
    for (ts, r), p in zip(tape.iterrows(), tp.head(5)):
        cum_pv += p * r["volume"]; cum_v += r["volume"]
        P(f"   {ts.tz_convert(NY):%H:%M} price {f2(p)} volume {r['volume']:,.0f} -> VWAP so far {f2(cum_pv / cum_v)}")
    vw = (tp * sess["volume"]).sum() / sess["volume"].sum()
    sig = math.sqrt((sess["volume"] * (tp - vw) ** 2).sum() / sess["volume"].sum())
    last = sess["close"].iloc[-1]
    P(f"   Whole session to 15:59: VWAP {f2(vw)}; session sigma (volume-weighted sd of price around VWAP) {f2(sig)}; last close {f2(last)} is {(last - vw)/sig:+.2f} sigmas from VWAP.")


# ------------------------------------------------------------------ 38-56
def monthly_ret(m):
    c = close_at_16(h1(m)) if m not in ("BTCUSD", "ETHUSD") else h1(m)["close"].resample("1D").last().dropna().tz_localize(None)
    return c.groupby(c.index.to_period("M")).last()


def e38_39():
    me = pd.DataFrame({m: monthly_ret(m) for m in FIFTEEN})
    r121 = me.loc[pd.Period("2026-10", "M")] / me.loc[pd.Period("2025-10", "M")] - 1
    r121 = r121.sort_values(ascending=False)
    P("38 Cross-sectional momentum, the lab's 15 markets, 12-1 return (end of October 2025 to end of October 2026, the latest month skipped):")
    P("   " + "; ".join(f"{i+1}. {m} {v*100:+.0f}%" for i, (m, v) in enumerate(r121.items())))
    P("   Flags: none. All 15 have prices for the whole window (each file starts April 21, 2021).")
    oct_ = (me.loc[pd.Period("2026-10", "M")] / me.loc[pd.Period("2026-09", "M")] - 1).sort_values()
    P("39 One-month reversal. October 2026 returns, ranked: losers " + ", ".join(f"{m} {v*100:+.1f}%" for m, v in oct_.head(3).items())
      + "; winners " + ", ".join(f"{m} {v*100:+.1f}%" for m, v in oct_.tail(3)[::-1].items()) + ".")
    P("   Holding window, stated before any P&L: long the three losers and short the three winners from the last close of October 2026 to the last close of November 2026. No P&L is computed here.")


def e40_42():
    P("40 Post-earnings drift. MADE-UP table (reported EPS, consensus, price): A 1.30, 1.10, 50 -> surprise +0.40%; B 0.80, 0.95, 30 -> -0.50%; C 2.10, -, 75 -> no consensus.")
    P("   Missing consensus: leave the stock out of that quarter's sort and log it; do not fill it with zero or last year's EPS.")
    be, px, sh = 52_000, 145.0, 1_100
    P(f"41 Book-to-market. MADE-UP: book equity ${be:,}m from the 10-K for fiscal year ended 2025-12-31 (filed 2026-02-20); price ${px:.2f} on 2026-06-30 x {sh:,}m shares = ${px*sh:,.0f}m market equity -> B/M = {be/(px*sh):.3f}."
      " Each number carries its own date; Fama and French match December book equity with market equity known later, so nothing unknown at the sort date is used.")
    rev, cogs, ta_ = 96_000, 58_000, 140_000
    P(f"42 Gross profitability. MADE-UP 10-K lines used: 'Total net revenue' {rev:,}, 'Cost of goods sold' {cogs:,}, 'Total assets' {ta_:,} ($m) -> ({rev:,} - {cogs:,}) / {ta_:,} = {(rev-cogs)/ta_:.3f}. Nothing else, no adjusted figure.")


def e43_44():
    d = pd.DataFrame({m: close_at_16(h1(m)) for m in ("SPX500", "NAS100", "USA30", "DEU30")}).dropna().pct_change().dropna()
    betas = {m: np.polyfit(d["SPX500"], d[m], 1)[0] for m in ("NAS100", "USA30", "DEU30")}
    lo = min(betas, key=betas.get); hi = max(betas, key=betas.get)
    P("43 Betting against beta. Betas against the S&P 500, daily 2021-2026: " + ", ".join(f"{m} {b:.2f}" for m, b in betas.items()) + ".")
    P(f"   Long the low-beta {lo} at 1/{betas[lo]:.2f} = {1/betas[lo]:.2f} and short the high-beta {hi} at 1/{betas[hi]:.2f} = {1/betas[hi]:.2f} per unit: book beta = {1/betas[lo]*betas[lo] - 1/betas[hi]*betas[hi]:.2f}.")
    fm = ("NAS100", "SPX500", "USA30", "XAUUSD", "USOIL", "EURUSD", "GBPUSD", "AUDUSD", "USDJPY", "USDCAD")
    px = pd.DataFrame({m: close_at_16(fut(m)) for m in fm}).dropna()
    hist = px[px.index <= pd.Timestamp("2020-02-28")].pct_change().tail(252)
    vol = (hist.std() * np.sqrt(252)).sort_values()
    mar = px.loc[pd.Timestamp("2020-03-31")] / px[px.index <= pd.Timestamp("2020-02-28")].iloc[-1] - 1
    lowv, highv = vol.index[:3], vol.index[-3:]
    P("44 Low volatility. Ten futures ranked by trailing one-year volatility at 2020-02-28: " + ", ".join(f"{m} {v*100:.0f}%" for m, v in vol.items()) + ".")
    P(f"   Crash month March 2020: lowest-vol three ({', '.join(lowv)}) averaged {mar[lowv].mean()*100:+.1f}%; highest-vol three ({', '.join(highv)}) {mar[highv].mean()*100:+.1f}%."
      " A long-only low-vol book falls less in a crash but still falls; the rule does nothing to step aside.")


def e45_47():
    P("45 Quality minus junk. The paper's four buckets: profitability, growth, safety, payout. The weights that turn their z-scores into one score are not invented here: use the paper's construction.")
    m = "SPX500"; c = close_at_16(h1(m)); de = c[c.index <= pd.Timestamp("2026-11-19")]
    dax = close_at_16(h1("DEU30")); dax = dax[dax.index <= pd.Timestamp("2026-11-19")]
    r_sp = de.iloc[-1] / de[de.index <= de.index[-1] - pd.Timedelta(days=365)].iloc[-1] - 1
    r_dx = dax.iloc[-1] / dax[dax.index <= dax.index[-1] - pd.Timedelta(days=365)].iloc[-1] - 1
    bills = 0.0427
    win = "S&P 500" if r_sp > r_dx else "DAX"; wr = max(r_sp, r_dx)
    P(f"46 Dual momentum. Two-fund list: S&P 500 and DAX (lab CFDs, price only), 12 months to 2026-11-19: S&P {r_sp*100:+.1f}%, DAX {r_dx*100:+.1f}%. Relative test: {win}.")
    P(f"   Absolute test: {win} {wr*100:+.1f}% against bills about {bills*100:.2f}% (13-week bill yield on 2026-11-27, as a stand-in for the past year's bill return) -> hold {win if wr > bills else 'T-bills'} for December 2026.")
    usd, jpy = 0.03875, 0.0125
    P(f"47 FX carry. Rates: US {usd*100:.3f}% (middle of the 3.75-4.00% Fed range held on 2026-10-28) and Japan {jpy*100:.2f}% (BoJ, raised 2026-09-18). Long USD/JPY earns about {usd*100:.3f} - {jpy*100:.2f} = {(usd-jpy)*100:.2f}% a year.")
    P(f"   Add a hypothetical 5% rise in the yen over the year: about {(usd-jpy)*100:.2f}% - 5.00% = {(usd-jpy)*100-5:+.2f}%. The spot move can erase the income.")


def e48_56():
    mk = ("SPX500", "XAUUSD", "EURUSD", "BTCUSD")
    vols = {}
    for m in mk:
        c = close_at_16(h1(m)) if m != "BTCUSD" else h1(m)["close"].resample("1D").last().dropna().tz_localize(None)
        c = c[c.index <= pd.Timestamp("2026-11-19")]
        vols[m] = c.pct_change().tail(60).std() * np.sqrt(252 if m != "BTCUSD" else 365)
    inv = {m: 1 / v for m, v in vols.items()}; tot = sum(inv.values())
    P("48 Naive risk parity from four 60-day volatilities: " + ", ".join(f"{m} {vols[m]*100:.1f}% -> {inv[m]/tot:.3f}" for m in mk) + f" (sum {sum(inv[m]/tot for m in mk):.3f}).")
    five = ("SPX500", "XAUUSD", "EURUSD", "USOIL", "NAS100")
    p0 = {m: close_at_16(h1(m))[lambda s: s.index <= pd.Timestamp("2026-10-19")].iloc[-1] for m in five}
    p1 = {m: close_at_16(h1(m))[lambda s: s.index <= pd.Timestamp("2026-11-19")].iloc[-1] for m in five}
    val = {m: 20_000 * p1[m] / p0[m] for m in five}; book = sum(val.values()); tgt = book / 5
    trades = {m: tgt - val[m] for m in five}
    P(f"49 Equal weight. $20,000 in each of five markets at 2026-10-19 closes; at 2026-11-19 the book is ${book:,.0f}: " + ", ".join(f"{m} ${val[m]:,.0f} -> trade {trades[m]:+,.0f}" for m in five)
      + f". Turnover = half the sum of trades / book = {sum(abs(x) for x in trades.values())/2/book*100:.2f}%.")
    c = close_at_16(spx_h); eq = c[c.index <= pd.Timestamp("2025-12-31")].iloc[-1] / c[c.index <= pd.Timestamp("2024-12-31")].iloc[-1] - 1
    bond = 0.07
    e1, b1 = 60 * (1 + eq), 40 * (1 + bond); tot = e1 + b1
    P(f"50 Sixty-forty. Year 2025: equities = the lab's S&P 500 price change {eq*100:+.1f}% (no dividends); bonds = an ASSUMED +7.0% for the example (the lab has no bond prices).")
    P(f"   $60 / $40 becomes ${e1:.2f} / ${b1:.2f} = {e1/tot*100:.1f}% / {b1/tot*100:.1f}%. To restore 60/40 of ${tot:.2f}: sell ${e1 - 0.6*tot:.2f} of equities, buy ${0.4*tot - b1:.2f} of bonds.")
    v21 = close_at_16(spx_h).pct_change().tail(21).std() * np.sqrt(252)
    P(f"51 Volatility targeting. S&P 500 21-day volatility to 2026-11-19: {v21*100:.1f}%. Scale = 15% / {v21*100:.1f}% = {0.15/v21:.2f}; with our cap of 2.0 the weight is {min(2, 0.15/v21):.2f}.")
    A, F, m_ = 100_000.0, 90_000.0, 5
    P(f"52 CPPI. ${A:,.0f} account, floor ${F:,.0f} (a 10% max-loss line, as at FTMO), multiplier {m_}: exposure = {m_} x cushion.")
    a = A; steps = []
    for k in range(1, 6):
        cush = a - F; expo = min(m_ * cush, a); a = a - expo * 0.05; steps.append(f"step {k}: exposure ${expo:,.0f}, after a -5% move assets ${a:,.0f}, cushion ${a-F:,.0f}")
    P("   " + "; ".join(steps) + ".")
    P(f"   With rebalancing after each -5% step the exposure shrinks but never reaches zero. One gap of -20% (= 1 / multiplier) before rebalancing takes the whole ${A-F:,.0f} cushion: exposure hits zero at the floor, and any bigger gap breaks the floor.")
    s = fut("SPX500"); t = s.index.tz_convert(NY)
    cl = s[t.hour == 15]["close"]; cl.index = pd.DatetimeIndex(cl.index.tz_convert(NY).date)
    op = s[t.hour == 9]["open"]; op.index = pd.DatetimeIndex(op.index.tz_convert(NY).date)
    cl = cl[~cl.index.duplicated()]; op = op[~op.index.duplicated()]
    nights = (op.shift(-1).reindex(cl.index) / cl - 1).dropna()                 # 16:00 close to next 9:00 open
    nights = nights[nights.index <= pd.Timestamp("2021-04-20")] - 2 * COST["SPX500"]
    mu, sd = nights.mean(), nights.std()
    P(f"53 Kelly. Edge stated from the lab's one pass (study 14's overnight hold), S&P 500 future alone, 16:00 to 9:00, 2010-2021, after costs: mean {mu*100:+.4f}% a night, sd {sd*100:.3f}%.")
    P(f"   f* = mu / sigma^2 = {mu:.6f} / {sd**2:.8f} = {mu/sd**2:.1f}x leverage; half Kelly {mu/sd**2/2:.1f}x. What makes it wrong: Kelly treats mu and sigma as known;"
      f" here mu's own standard error is {sd/np.sqrt(len(nights))/mu*100:.0f}% of mu, night gaps have fat tails, and a prop daily loss limit stops you long before the long run arrives.")
    ex = pd.DataFrame({m: close_at_16(h1(m)) for m in ("SPX500", "XAUUSD", "EURUSD")}).dropna().pct_change().dropna()
    S = ex.cov().to_numpy() * 252; names = list(ex.columns)
    w_m = np.array([0.6, 0.3, 0.1]); delta, tau = 2.5, 0.05
    pi = delta * S @ w_m
    Pm = np.array([[-1.0, 1.0, 0.0]]); Q = np.array([0.02]); Om = tau * Pm @ S @ Pm.T
    post = np.linalg.inv(np.linalg.inv(tau * S) + Pm.T @ np.linalg.inv(Om) @ Pm) @ (np.linalg.inv(tau * S) @ pi + Pm.T @ np.linalg.inv(Om) @ Q)
    w_new = np.linalg.solve(delta * S, post)
    P("54 Black-Litterman. MADE-UP market weights S&P 60%, gold 30%, EURUSD 10%; covariance from the lab's daily returns 2021-2026; delta 2.5, tau 0.05.")
    P("   Prior excess returns Pi = delta x Sigma x w: " + ", ".join(f"{n} {v*100:.2f}%" for n, v in zip(names, pi)) + ". One view: gold beats the S&P by 2% a year (confidence tau x P Sigma P').")
    P("   Posterior: " + ", ".join(f"{n} {v*100:.2f}%" for n, v in zip(names, post)) + "; weights " + ", ".join(f"{n} {w*100:.0f}% ({(w-wm)*100:+.0f})" for n, w, wm in zip(names, w_new, w_m)) + ": the tilt is toward gold and away from the S&P only.")
    five = ("SPX500", "NAS100", "XAUUSD", "EURUSD", "USDJPY")
    r5 = pd.DataFrame({m: close_at_16(h1(m)) for m in five}).dropna().pct_change().dropna()
    C = r5.corr(); D = np.sqrt(0.5 * (1 - C))
    from scipy.cluster.hierarchy import linkage, leaves_list
    from scipy.spatial.distance import squareform
    Z = linkage(squareform(D.to_numpy(), checks=False), "single"); order = [five[i] for i in leaves_list(Z)]
    left, right = order[:len(order) // 2], order[len(order) // 2:]
    cov = r5.cov() * 252

    def cvar(items):
        sub = cov.loc[items, items].to_numpy(); iv = 1 / np.diag(sub); w = iv / iv.sum(); return w @ sub @ w

    v1, v2 = cvar(left), cvar(right); alpha = 1 - v1 / (v1 + v2)
    P("55 HRP. Correlations 2021-2026: " + ", ".join(f"{a}-{b} {C.loc[a,b]:+.2f}" for i, a in enumerate(five) for b in five[i + 1:] if abs(C.loc[a, b]) > 0.3) + " (others within +/-0.3).")
    P(f"   Single-linkage order: {', '.join(order)}. First split: [{', '.join(left)}] vs [{', '.join(right)}]; cluster variances {v1:.4f} and {v2:.4f}; the left cluster gets 1 - {v1:.4f}/({v1:.4f}+{v2:.4f}) = {alpha:.2f} of the capital. No return forecast enters.")
    S3 = (ex.cov() * 252).to_numpy(); one = np.ones(3); w = np.linalg.solve(S3, one); w /= w.sum()
    P("56 Minimum variance, three assets (lab daily 2021-2026, annualised covariance): " + ", ".join(f"{n} {x*100:.1f}%" for n, x in zip(names, w))
      + f"; portfolio volatility {math.sqrt(w @ S3 @ w)*100:.1f}% a year against {math.sqrt(S3[2,2])*100:.1f}% for EURUSD alone.")


# ------------------------------------------------------------------ 57-78
def e57_64():
    P("57 Iron condor. MADE-UP: short 7,250 call / long 7,300 call, short 6,950 put / long 6,900 put, credit 16 -> max profit 16; max loss = wider wing 50 - 16 = 34.")
    P("58 Calendar spread. If the near option's implied vol rises and the far one's does not, the short near option gains value against you while the long far option is unchanged: the position loses, whatever the index does.")
    P("59 Covered call. MADE-UP entry 100, call strike 105 sold for 2: at expiry price 110 -> 105 - 100 + 2 = +7 (capped); at 100 -> +2; at 70 -> 70 - 100 + 2 = -28.")
    P("60 Cboe BuyWrite. Pasted: 'writing an at-the-money S&P 500 covered call option on the third Friday of every month' (Cboe's BXM paper, HewittEnnisKnupp 2012).")
    P("   One sentence: each monthly expiry Friday the index sells a new one-month S&P 500 call at the money against the index it holds (on 2026-11-20: the 7,095 call against a 7,091.84 reference, at a VWAP of 172.92).")
    prem = 201.70 / 7090; bill = 0.0405 * 28 / 360
    P(f"61 Cboe PutWrite. Pasted from Cboe's roll table for 2026-11-20: put 7,090 sold at a VWAP of 201.70; T-bill discount rates 1M 4.05%, 3M 4.16%.")
    P(f"   Premium received: 201.70 / 7,090 = {prem*100:.2f}% of the collateral for the month. Collateral yield: about 4.05% x 28/360 = {bill*100:.2f}% over the same 28 days. Two separate sources; the put's payout at expiry comes out of both.")
    P("62 Protective put. MADE-UP entry 100, put strike 95 bought for 3: worst result = 95 - 100 - 3 = -8 a share, for any expiry price at or below 95.")
    days = (pd.Timestamp("2027-06-30") - pd.Timestamp("2026-12-05")).days
    P(f"63 Merger arbitrage. MADE-UP: cash offer $50.00, price $48.50, expected close 2027-06-30 ({days} days): spread $1.50 = {1.5/48.5*100:.2f}%, annualised {1.5/48.5*365/days*100:.2f}%.")
    P("   Left out: the loss if the deal breaks (back to an estimated standalone value), delays, financing and borrow, dividends in between, and the chance the offer is cut or raised.")
    P("64 Convertible arbitrage. MADE-UP: one bond converts into 20 shares, delta 0.60 -> short 0.60 x 20 = 12 shares per bond, adjusted as delta moves. The shares do not cover the issuer's credit: a default or wider credit spread hits the bond, not the hedge.")


def e65_69():
    d = nq_1m(); cfd = pd.read_csv(os.path.join(LAB, "data_1m", "NAS100_1m_full.csv.gz")); cfd.index = pd.to_datetime(cfd["time"], unit="s", utc=True)
    ts = pd.Timestamp("2026-11-19 20:00", tz="UTC")
    F = d.loc[ts, "close"]; S = cfd.loc[ts, "close"]; r, q = 0.0427, 0.006
    T = (pd.Timestamp("2026-12-18") - pd.Timestamp("2026-11-19")).days / 365
    fair = S * math.exp((r - q) * T); cost = 2.0
    P(f"65 Index arbitrage. Typed inputs: S = {f2(S)} (the lab's Nasdaq 100 CFD at 2026-11-19 15:00 New York, standing in for the basket), r = 4.27%, q = 0.60% (ASSUMED Nasdaq 100 yield), T = {T*365:.0f} days to the December future's expiry.")
    P(f"   Fair future = S x e^((r - q) T) = {f2(fair)}; quoted Nasdaq future at that minute {f2(F)}; gap {F - fair:+.2f} points; minus a typed cost of {cost:.1f} points -> {F - fair - (cost if F > fair else -cost):+.2f}. The CFD is not the basket, so this is not a tradable edge.")
    eu, uj, ej = (h1(m)["close"] for m in ("EURUSD", "USDJPY", "EURJPY"))
    df = pd.DataFrame({"eu": eu, "uj": uj, "ej": ej}).dropna(); last = df.iloc[-1]
    hs = {"eu": 0.00004, "uj": 0.004, "ej": 0.008}            # half spreads: about 0.8 pip on the majors, 1.6 pips on the cross (cost table estimates)
    buy_syn = (last.eu + hs["eu"]) * (last.uj + hs["uj"]); sell_direct = last.ej - hs["ej"]
    sell_syn = (last.eu - hs["eu"]) * (last.uj - hs["uj"]); buy_direct = last.ej + hs["ej"]
    gap_mid = (df.eu * df.uj - df.ej) / df.ej * 1e4
    P(f"66 Triangular FX, closes of {df.index[-1]:%Y-%m-%d %H:%M} UTC: EURUSD {last.eu:.5f}, USDJPY {last.uj:.3f}, EURJPY {last.ej:.3f}; implied mid {last.eu*last.uj:.3f}.")
    P(f"   With the side you would hit (half spreads 0.4, 0.4 and 0.8 pips): buy EURJPY via the two legs at {buy_syn:.3f} vs sell it direct at {sell_direct:.3f} -> {sell_direct - buy_syn:+.3f}; the reverse -> {sell_syn - buy_direct:+.3f}. Both negative: no trade.")
    P(f"   Over {len(df):,} common hourly closes, the mid gap had a median of {gap_mid.abs().median():.2f} bp; it was above a 1.6 bp round trip on {(gap_mid.abs() > 1.6).mean()*100:.1f}% of closes, which are mostly closes stamped a moment apart, not tradable gaps.")
    g = gold; gf = fut("XAUUSD", adj=False)
    ts = pd.Timestamp("2021-04-21 15:00", tz="UTC")
    S = g.loc[ts, "close"]; F = gf.loc[ts, "close"]; r = 0.0002; T = (pd.Timestamp("2021-06-28") - pd.Timestamp("2021-04-21")).days / 365
    fair = S * math.exp(r * T); fee = 4 * COST["XAUUSD"] * S
    P(f"67 Cash and carry, gold, 2021-04-21 15:00 UTC (the one hour both lab files hold): spot {f2(S)}, June future {f2(F)}; supplied rate 0.02% (3-month bill then, ASSUMED), no storage or convenience yield, T {T*365:.0f} days.")
    P(f"   Fair {f2(fair)}; the future is {F - fair:+.2f} above fair; four legs of fees {fee:.2f} -> {F - fair - fee:+.2f} an ounce. The spot is a CFD quote and the future's hour is not the same tick, so the gap is mostly timing.")
    u = fut("USOIL", adj=False); a = fut("USOIL", adj=True)
    j = pd.DataFrame({"u": u["close"], "a": a["close"], "k": u["contract"]}).dropna(); j["ratio"] = j["a"] / j["u"]
    seg = (j["k"] != j["k"].shift()).cumsum(); g2 = j.groupby(seg).agg(start=("ratio", lambda s: s.index[0]), ratio=("ratio", "median"), last=("u", "last"))
    fct = (g2["ratio"].shift(1) / g2["ratio"]).dropna()
    pick = fct.index[(pd.DatetimeIndex(g2.loc[fct.index, "start"]) >= pd.Timestamp("2019-05-01", tz="UTC"))][0]
    near = g2.loc[pick - 1, "last"]; far = near * fct[pick]
    ry = (near - far) / far
    P(f"68 Roll yield. Oil, the roll of {pd.Timestamp(g2.loc[pick,'start']):%Y-%m-%d}: expiring contract about {near:.2f}, next one {far:.2f} (from the lab's roll factor). Roll term for a long = (near - far) / far = {ry*100:+.2f}% for that month.")
    P(f"   Hypothetical month: spot +3.00% -> futures return about 3.00% {ry*100:+.2f}% = {3 + ry*100:+.2f}%. The sign of the roll term flips for a short.")
    gm = close_at_16(gold); me = gm.groupby(gm.index.to_period("M")).last()
    px = me[(me.index >= pd.Period("2025-12", "M")) & (me.index <= pd.Period("2026-11", "M"))]
    C = 500.0; shares = C / px
    P(f"69 Dollar-cost averaging. $500 into gold at each month-end close, Dec 2025 to Nov 2026 (Nov = 11-19): {len(px)} buys, {shares.sum():.4f} oz for ${C*len(px):,.0f}.")
    P(f"   Average cost ${C*len(px)/shares.sum():,.2f} an ounce vs average price ${px.mean():,.2f}. Lower, as always with a fixed amount; it is a schedule, not an edge.")


def e70_72():
    sp = pd.concat([close_at_16(fut("SPX500")).pipe(lambda s: s.groupby(s.index.to_period("M")).last()).pct_change().loc["2010-07":"2021-03"],
                    close_at_16(spx_h).pipe(lambda s: s.groupby(s.index.to_period("M")).last()).pct_change().loc["2021-05":"2026-10"]])
    ins = sp.index.month.isin([11, 12, 1, 2, 3, 4])
    P(f"70 Sell in May. S&P 500 months July 2010 to October 2026 (study 19 C1 series, {len(sp)} months): in season (Nov-Apr) {ins.sum()} months average {sp[ins].mean()*100:+.2f}%; out (May-Oct) {(~ins).sum()} months average {sp[~ins].mean()*100:+.2f}%.")
    jan = sp.index.month == 1
    from scipy import stats
    t = stats.ttest_ind(sp[jan], sp[~jan], equal_var=False)
    P(f"71 January. Same S&P 500 series: {jan.sum()} Januarys, average {sp[jan].mean()*100:+.2f}% vs {sp[~jan].mean()*100:+.2f}% in other months (Welch t {t.statistic:+.2f}). Large caps, so this does not test the small-cap effect the entry describes.")
    f0 = 500
    P(f"72 Martingale. Start f0 = ${f0} (0.5% of a $100,000 account): after 8 losses the next stake is 2^8 x {f0} = ${f0*2**8:,}, and ${f0*(2**8-1):,} is already lost, more than the account.")
    P(f"   With a 10% max-loss line ($10,000) the account is gone at the 5th loss (${f0*(2**5-1):,} lost). Not a strategy: the page's own warning.")


def e73_78():
    d2, d10 = 38.0, 76.0
    P(f"73 Curve steepener. DV01s provided (MADE-UP, typical sizes): 2-year future ${d2:.0f}, 10-year future ${d10:.0f} per basis point. Ratio {d10/d2:.1f} : 1 -> long 20 two-year (20 x {d2:.0f} = ${20*d2:.0f}) and short 10 ten-year (10 x {d10:.0f} = ${10*d10:.0f}): flat to a parallel 1 bp move.")
    P("74 VIX futures curve. MADE-UP curve: spot 16.2, Dec 17.0, Jan 18.1, Feb 18.8, Mar 19.3 -> rising with maturity: contango. Short the front future collects the gap only if VIX stays put;"
      " in a spike the future can double in days (as in February 2018) and the loss has no upper bound.")
    pos, px, rate = 1.0, 90_000.0, 0.0000125
    P(f"75 Perpetual funding (Hyperliquid's docs: paid hourly; payment = position_size x oracle_price x funding_rate; a positive rate means longs pay shorts). Long {pos:.0f} BTC, oracle ${px:,.0f}, hourly rate {rate*100:.5f}% (the interest part alone):"
      f" the long pays ${pos*px*rate:.3f} this hour; the short receives it.")
    cot = json.load(open(os.path.join(OUTDIR, "cot_gold.json")))
    net = pd.Series({k: v[0] - v[1] for k, v in cot.items() if not k.startswith("_")}).sort_index()
    last = net.iloc[-1]; pct = (net <= last).mean() * 100
    P(f"76 COT. Gold (COMEX), net non-commercial = long - short, {len(net)} weekly reports {net.index[0]} to {net.index[-1]} (CFTC public reporting API): latest {last:,.0f} contracts,"
      f" at percentile {pct:.0f} of that history (share of weeks at or below it) (range {net.min():,.0f} to {net.max():,.0f}).")
    P("   The cutoff that would count as 'extreme' is not picked here: you write it down before any test.")
    s, q, g, sig, tt = 100.0, 5, 0.1, 2.0, 0.5
    P(f"77 Avellaneda-Stoikov. Inventory set at q = +{q} units, s = {s:.0f}, gamma = {g}, sigma = {sig}, T - t = {tt}: r = s - q gamma sigma^2 (T - t) = {s:.0f} - {q} x {g} x {sig**2:.0f} x {tt} = {s - q*g*sig**2*tt:.1f}"
      f" (the paper's eq. 8): quotes shift down to shed inventory.")
    P("   Spread, quoted from the paper (eq. 30): delta_a + delta_b = gamma sigma^2 (T - t) + (2 / gamma) ln(1 + gamma / k). Not a guessed multiple.")
    P("78 Gueant-Lehalle-Fernandez-Tapia. Paper's closed-form approximation (Section 4): delta_b(q) ~ (1/gamma) ln(1 + gamma/k) + ((2q + 1)/2) sqrt(sigma^2 gamma / (2 k A)) (1 + gamma/k)^((1 + k/gamma)/2);"
      " delta_a(q) the same with -(2q - 1)/2.")
    P("   Inventory term: the (2q +/- 1)/2 x sqrt(...) part, which moves both quotes with inventory q. Intensity terms: A and k from the arrival rate lambda(delta) = A e^(-k delta),"
      " in (1/gamma) ln(1 + gamma/k) and inside the square root. Spotted before any code.")


if __name__ == "__main__":
    e01(); e02_32_vals = e02_32()
    e03_04(); e05(); e06(); e07(); e08(); e09_20(); e11(); e12_17()
    e18(close_at_16(h1("NAS100")), close_at_16(spx_h)); e19(); e20()
    e21(); e22(); e23(); e24(); e25(); e26(); e27(); e28(); e29(); e30(); e31()
    hh, ll, c, wr = e02_32_vals
    P(f"32 Stochastic %K, the same session as 02: 100 x ({f2(c)} - {f2(ll)}) / ({f2(hh)} - {f2(ll)}) = {wr + 100:.1f} (= %R + 100).")
    e33(); e34_36(); e37(); e38_39(); e40_42(); e43_44(); e45_47(); e48_56(); e57_64(); e65_69(); e70_72(); e73_78()
