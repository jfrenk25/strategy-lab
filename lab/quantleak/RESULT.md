# Study 19: quantleak.zip's 78 trading formulas (December 5, 2026)

Jeff sent an X post by @Maidaboii ("no more paying for trading strategies") linking quantleak.zip/strategies,
a list of 78 textbook formulas, each with an "Ask Claude to ..." line. He asked for every entry to be reviewed,
compared with the lab and executed one by one, following each Claude line exactly.

**Verdict: nothing on the list beats the lab's bar. No new rule goes to the book or the forward watch.**

The page itself says "No backtest results are claimed here." These are definitions, not tested strategies.

## What was run
- **All 78 Claude lines**, in order, done as written. Lab prices where the line allowed. Inputs marked MADE UP where the lab has no data. Refusals kept where a line asks for them (k, cutoffs, weights, invented formulas).
- **14 indicator rules the lab had never run**, through the screen on all 15 markets.
- **Three one-time tests:** Sell in May, volatility targeting, currency carry.
- Rules were written and pushed before any run (commit a7ab104, "Study 19" in `LAB_RULES.md`).

## Screen: 14 indicator rules, 2,400 versions, 15 markets
| Rule | Typical profit factor | Passed first screen | Held up 2024-2026 |
|---|---|---|---|
| Ichimoku | 0.92 | 0 of 160 | - |
| Williams %R / stochastic | 0.91 | 0 of 160 | - |
| Money flow index | 0.93 | 8 of 160 | 0 |
| Heikin-Ashi | 0.92 | 0 of 160 | - |
| Renko, 1 ATR box | 0.93 | 0 of 160 | - |
| Renko, 3 ATR box | 0.95 | 6 of 160 | 0 |
| 50/200 SMA cross | 0.94 | 4 of 160 | 0 |
| 50/200 EMA cross | 0.98 | 2 of 160 | 0 |
| MACD | 0.92 | 0 of 160 | - |
| Parabolic SAR | 0.90 | 1 of 160 | 0 |
| ADX-gated Donchian | 0.92 | 0 of 160 | - |
| Keltner | 0.93 | 1 of 160 | 0 |
| RSI(14) 30/70 | 0.93 | 1 of 160 | 0 |
| Bollinger 20/2 | 0.92 | 0 of 160 | - |
| CCI | 0.91 | 0 of 160 | - |

- A profit factor under 1 means the typical version lost money after costs.
- 23 versions passed the loose first screen. None held up on 2024-2026: best t-stat 1.80, needed 3.72.

## One-time tests
- **Sell in May (S&P 500, July 2010 to October 2026): FAIL.** November-April months averaged +1.23%, May-October +1.06%. Gap +0.17 points a month, t 0.28 (needed 2.58). It reversed in 2021-2026. Holding cash in summer made +192% against +682% for staying in. Nasdaq and Dow: no gap either.
- **Volatility targeting (S&P 500 futures, 2010-2021): FAIL.** Weight = 15% / last month's volatility, capped at 2. Alpha +2.8% a year, t 0.92. Sharpe 0.91 against 0.88. It did cut the worst drawdown from -34.2% to -19.5%. Nasdaq 2010-2026 showed the same: drawdown -22.1% against -35.4%, alpha t 1.66.
- **Currency carry (five CME currency futures, 2010-2021): FAIL.** Long the two highest-carry currencies, short the two lowest. +0.23% a year, t 0.19. Each half was flat.
- A second program, written separately (`rebuild.py`), matched every headline number.

## Against the lab's record
- **15 entries got new screen tests** (01, 02, 04, 07, 08, 21, 22, 23, 26, 27, 28, 30, 31, 32, 33). All failed.
- **3 got one-time tests** (47, 51, 70). All failed.
- **10 were already tested here and had failed:** OBV divergence, floor pivots, trend following, Donchian, Supertrend, time-series momentum, both pairs methods, VWAP, perpetual funding.
- **34 can't be tested here:** single stocks, fundamentals, options, bonds, VIX futures or order books. FTMO offers none of these except stock CFDs, and the lab has no stock data.
- **11 are sizing methods, a diagnostic, a warning or have no single definition** (05, 36, 48, 49, 52, 53, 54, 55, 56, 69, 72).
- **4 are price checks, not strategies** (index arbitrage, triangular FX, cash and carry, roll yield). None showed a gap after costs.
- **1 waits on Jeff:** COT extreme (76). Its Claude line says not to pick the cutoff for him.

## Worth knowing from the Claude lines
- **Kelly on the lab's one pass (study 14's overnight hold, S&P alone):** full Kelly says 6.3x leverage, half Kelly 3.1x. The mean's own error is 47% of the mean, so those sizes rest on a number the lab barely knows.
- **Martingale at 0.5% risk:** a 10% max-loss account is gone at the fifth loss in a row.
- **CPPI with FTMO's 10% floor and multiplier 5:** stepwise losses never reach the floor, but one 20% gap takes the whole cushion.
- **Volatility targeting:** theory, not tested against prop rules: it halved drawdowns without an edge, which matters under a drawdown limit.
- **COT, gold:** speculators' net long (151,238 contracts on December 1, 2026) sits at percentile 3 of the last three years.
- **50/200 cross on S&P futures 2010-2021:** 7.6% a year against 13.5% for holding, with the same worst drawdown.
- **12-month time-series momentum on S&P futures 2010-2021:** 3.1% a year against 13.9%.
- **March 2020:** the three lowest-volatility futures fell 1.6% on average; the three highest fell 25.9%.

## All 78, one line each
Full arithmetic for every line: `instructions_out.txt`. The Keltner plot asked for by 28: `keltner_spx.png`.

| # | Entry | Claude line, done | Lab |
|---|---|---|---|
| 01 | Ichimoku | Tenkan 7,408, Kijun 7,474; S&P close 7,179 is below the cloud | screened: FAIL |
| 02 | Williams %R | %R = -97.2 (S&P, 14 sessions to Nov 19) | screened: FAIL |
| 03 | On-balance volume | Five Nasdaq futures sessions to Oct 6: the new high was confirmed by OBV | tested before: FAIL |
| 04 | Money flow index | Nasdaq futures, Nov 26: up flow; up/down ratio 0.72, MFI 42 | screened: FAIL |
| 05 | Fibonacci | Gold's 2026 swing 5,597 to 3,514: 4,310 / 4,556 / 4,801, labelled conventions | no single definition |
| 06 | Floor pivots | S&P cash session Nov 19: P 7,255, R1 7,337, S1 7,093 (for Nov 20) | tested before: REJECT |
| 07 | Heikin-Ashi | Nov 19 smoothed bar: open 7,403, close 7,271, falling | screened: FAIL |
| 08 | Renko | 2.5 boxes print 2 bricks; a reversal needs 2 boxes back and prints 1 | screened: FAIL |
| 09 | Dogs of the Dow | Made-up yields ranked; the screen ignores the ex-date drop, cuts and taxes | can't (stocks) |
| 10 | Magic formula | Made-up firms: rank sums B 2, A 4, C 6; no third ratio | can't |
| 11 | CAN SLIM | 15 markets' 12-month percentiles (oil 100, Ether 7); letters left as a checklist | can't |
| 12 | Long straddle | Made-up: breakevens 6,730 and 7,470; the short side is uncapped | can't (options) |
| 13 | Long strangle | Real Nov 20 SPX prints: breakevens 6,715 and 7,470 | can't |
| 14 | Call butterfly | Made-up: max profit 36, max loss 14 | can't |
| 15 | Box spread | 100 points is worth 99.68 at 4.16% for 28 days; reasons the price differs listed | can't |
| 16 | Delta hedge | Short 450 shares; a gap leaves a miss of about gamma x gap | can't |
| 17 | Volatility arbitrage | P&L ~ vega x (implied - realised) - hedging error; short is uncapped | can't |
| 18 | Residual stat arb | Nasdaq vs S&P residual z = +0.72; k not picked | can't (stocks) |
| 19 | Trend following | S&P long, gold short, EURUSD short; weights +0.63, -0.41, -2.03 at a 10% target | tested before: REJECT |
| 20 | Dividend capture | Made-up: -0.065 a share after tax and spread | can't |
| 21 | Moving-average cross | S&P futures 2010-2021: 7.6% a year vs 13.5% buy and hold | before: REJECT; screened: FAIL |
| 22 | Exponential-average cross | Weight of a price 10 bars back: 2.9% at n 12, 0.9% at n 200 | before: REJECT; screened: FAIL |
| 23 | MACD | Three S&P rows by hand; MACD -94.85, signal -61.64 on Nov 19 | screened: FAIL |
| 24 | Donchian | 362 honest breakouts; a same-bar channel "fills" at the day's own high | tested before: REJECT |
| 25 | ATR stop / Supertrend | ATR 141; a long at 7,179 gets a stop at 6,756 | tested before: FAIL |
| 26 | Parabolic SAR | Eight steps shown; flips on Nov 11 and Nov 17 | screened: FAIL |
| 27 | ADX filter | Removes 292 of 441 Donchian signals on S&P daily (66%) | screened: FAIL |
| 28 | Keltner | Plotted; 28 closes above and 5 below in a year | screened: FAIL |
| 29 | Time-series momentum | 252-day lookback on S&P futures: 3.1% a year vs 13.9% | tested before: REJECT |
| 30 | RSI extremes | RSI(14) first defined at close 15 of 20 | screened: FAIL |
| 31 | Bollinger | Fade chosen first; 211 closes above, 224 below since 2010 | screened: FAIL |
| 32 | Stochastic | %K = 2.8, the same as %R + 100 | screened with 02: FAIL |
| 33 | CCI | 0.015 puts +/-100 at 1.5 mean deviations; only 53% of S&P readings sit inside | screened: FAIL |
| 34 | Distance pairs | S&P vs Dow: no entry in the six-month window | tested before: FAIL |
| 35 | Cointegration | Fit on the first half; second-half z reached +3.3, so the link broke | tested before: FAIL |
| 36 | OU half-life | 18 trading days, under a 20-day holding rule | diagnostic |
| 37 | Distance from VWAP | Nasdaq futures Nov 25: close 1.53 sigmas above VWAP | tested before: REJECT |
| 38 | Cross-sectional momentum | 15 markets ranked, oil first, Ether last; none missing data | can't (stocks) |
| 39 | One-month reversal | October losers Ether, Bitcoin, Nasdaq; holding window set before any P&L | can't |
| 40 | Post-earnings drift | Made-up surprises; a missing consensus is left out, not filled | can't |
| 41 | Size and value | Made-up B/M 0.326, each number dated | can't |
| 42 | Gross profitability | Made-up 10-K lines: 0.271 | can't |
| 43 | Betting against beta | Betas: Nasdaq 1.29, Dow 0.81, DAX 0.76; scaled book beta 0 | can't |
| 44 | Low volatility | March 2020: lowest-vol three -1.6%, highest-vol three -25.9% | can't |
| 45 | Quality minus junk | Four buckets listed; the weights not invented | can't |
| 46 | Dual momentum | S&P vs DAX: DAX wins and beats bills; hold DAX for December | can't as published |
| 47 | Carry | USD/JPY earns about 2.62% a year; a 5% yen rise turns it to -2.38% | tested now: FAIL |
| 48 | Risk parity | S&P 0.19, gold 0.12, EURUSD 0.61, Bitcoin 0.08 | sizing |
| 49 | Equal weight | Five-market rebalance after a month: 2.1% turnover | sizing |
| 50 | Sixty-forty | 2025 drift to 62/38; move $2.24 per $112.59 (bond return assumed) | can't (bonds) |
| 51 | Volatility targeting | S&P 21-day vol 22.9%, so weight 0.65 under a cap of 2 | tested now: FAIL |
| 52 | CPPI | FTMO floor, multiplier 5: steps never hit the floor; one 20% gap does | sizing |
| 53 | Kelly | Overnight hold: 6.3x full, 3.1x half; the mean is too uncertain to trust | sizing |
| 54 | Black-Litterman | Made-up market weights plus a gold view: gold 42%, S&P 48% | sizing |
| 55 | Hierarchical risk parity | First split 0.46 / 0.54, no return forecast | sizing |
| 56 | Mean-variance | Minimum variance puts 91% in EURUSD | sizing |
| 57 | Iron condor | Made-up: max profit 16, max loss 34 | can't |
| 58 | Calendar spread | Near IV up, far unchanged: the position loses | can't |
| 59 | Covered call | Made-up: +7 at 110, +2 at 100, -28 at 70 | can't |
| 60 | Cboe BuyWrite | Sells a one-month at-the-money call each expiry Friday (Nov 20: the 7,095 call) | can't |
| 61 | Cboe PutWrite | Premium 2.84% of collateral vs bill yield 0.32% for the month | can't |
| 62 | Protective put | Made-up: worst result -8 a share | can't |
| 63 | Merger arbitrage | Made-up: 5.45% a year; the deal-break loss is left out | can't |
| 64 | Convertible arbitrage | Short 12 shares a bond; default is not hedged | can't |
| 65 | Index arbitrage | Nasdaq future 3 points over fair; +0.96 after a 2-point cost; the CFD is not the basket | check |
| 66 | Triangular FX | No trade after spreads; mid gaps are timing noise | check |
| 67 | Cash and carry | Gold: -0.17 an ounce after fees | check |
| 68 | Roll yield | Oil roll, May 2019: -0.25% for a long | check |
| 69 | Dollar-cost averaging | Gold: average cost 4,332 vs average price 4,374 | plan |
| 70 | Sell in May | +1.23% vs +1.06% a month | tested now: FAIL |
| 71 | January effect | 16 Januarys: +1.19% vs +1.14% (large caps, not the small-cap effect) | can't (small caps) |
| 72 | Martingale | From $500: $128,000 stake after 8 losses; a 10% line goes at loss 5 | warning |
| 73 | Curve steepener | Long 20 two-year, short 10 ten-year with the DV01s given | can't |
| 74 | VIX curve | Made-up curve is contango; the short loss has no bound | can't |
| 75 | Perpetual funding | Long 1 BTC pays $1.13 an hour at 0.00125% (Hyperliquid's sign rule) | tested before: FAIL |
| 76 | COT extreme | Gold net long at percentile 3 of three years; cutoff not picked | waits on Jeff |
| 77 | Avellaneda-Stoikov | q = +5 moves the reservation price to 99.0; spread quoted from eq. 30 | can't |
| 78 | Inventory-aware quotes | Inventory term (2q +/- 1)/2 x sqrt(...); intensity terms A and k | can't |

## Files (repo `jfrenk25/strategy-lab`)
- Rules: `lab/LAB_RULES.md`, "Study 19". Entry plan: `lab/quantleak/entries.md`.
- Triggers: `lab/triggers/ql_*.py`. Screen log: `lab/screen/log.csv`.
- Studies: `lab/quantleak/studies.py`, `studies_result.txt`, rebuild in `rebuild.py`, `rebuild_result.txt`.
- Claude lines: `lab/quantleak/instructions.py`, `instructions_out.txt`, `keltner_spx.png`, COT data `cot_gold.json`.

## Sources
- quantleak.zip/strategies (read December 5, 2026)
- CFTC public reporting API, legacy futures-only report, gold 088691
- Cboe benchmark roll information (BXM and PUT rolls of November 20, 2026); Cboe's BXM paper (HewittEnnisKnupp, 2012)
- Hyperliquid funding docs
- Avellaneda and Stoikov, "High-frequency trading in a limit order book" (2008), eqs. 8 and 30
- Gueant, Lehalle and Fernandez-Tapia, arXiv 1105.3115, Section 4
- Fed range 3.75-4.00% and 13-week bill 4.27%: 247wallst.com, November 28, 2026. BoJ 1.25% from September 18, 2026: news reports of the hike.
