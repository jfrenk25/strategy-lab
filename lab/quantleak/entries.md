# quantleak.zip/strategies: the 78 entries against the lab (written December 5, 2026, before any new run)

Source: quantleak.zip/strategies, linked from an X post by @Maidaboii on December 4, 2026. Each entry gives a formula,
a public source and one "Ask Claude to ..." line. Rules for what runs: `LAB_RULES.md`, "Study 19".

Handling: **A** = the entry's Claude line, done as written (all 78 get this). **B** = new screen trigger.
**C1-C3** = one-time study. **D** = waits on Jeff. **can't** = the lab holds no data for it (single stocks,
fundamentals, options, bonds, order books), or FTMO does not offer it.

| # | Entry | Kind | Lab before today | Handling |
|---|---|---|---|---|
| 01 | Ichimoku cloud | trend | never run (indicator class skipped) | A, B `ql_ichimoku` |
| 02 | Williams %R | mean rev. | never run (stochastic class skipped) | A, B `ql_williams_r` |
| 03 | On-balance volume | trend | `obv_divergence` trigger, 320 ideas, 1 passed the screen, 0 confirmed | A |
| 04 | Money flow index | mean rev. | never run (skipped with RSI class) | A, B `ql_mfi` |
| 05 | Fibonacci retracement | mean rev. | left out 2026-11-24: no single swing definition | A |
| 06 | Floor pivots | mean rev. | `pivot_support_resistance` (attempt 103) REJECT | A |
| 07 | Heikin-Ashi trend | trend | never run | A, B `ql_heikin_ashi` |
| 08 | Renko bricks | trend | never run | A, B `ql_renko` |
| 09 | Dogs of the Dow | factor | can't (single stocks) | A |
| 10 | Magic formula | factor | can't (fundamentals) | A |
| 11 | CAN SLIM | factor | can't (stocks, earnings) | A |
| 12 | Long straddle | options | can't (no options at FTMO; study 17 ran SPX same-day options) | A |
| 13 | Long strangle | options | can't | A |
| 14 | Call butterfly | options | can't | A |
| 15 | Box spread | options | can't | A |
| 16 | Delta hedge | options | can't | A |
| 17 | Volatility arbitrage | options | can't | A |
| 18 | Residual stat arb | factor | can't (stock factor model) | A |
| 19 | Trend following | trend | `ts_momentum` REJECT: no better than late copies of its positions | A |
| 20 | Dividend capture | factor | can't (single stocks) | A |
| 21 | Moving-average cross | trend | golden cross and others in Volrix V2, all REJECT | A, B `ql_sma_cross` (1-hour) |
| 22 | Exponential-average cross | trend | EWMAC in Volrix V2, study 18, all REJECT | A, B `ql_ema_cross` (1-hour) |
| 23 | MACD cross | trend | never run (crossover class skipped) | A, B `ql_macd` |
| 24 | Donchian breakout | trend | `donchian_breakout` REJECT; built-in `breakout` 480 ideas, 2 passed the screen, 0 confirmed | A |
| 25 | ATR stop and Supertrend | trend | `supertrend_flip` 160 ideas, 1 passed the screen, 0 confirmed; adaptive Supertrend studies failed | A |
| 26 | Parabolic SAR | trend | never run | A, B `ql_psar` |
| 27 | ADX trend filter | trend | never run (ADX mixes skipped) | A, B `ql_adx_donchian` |
| 28 | Keltner breakout | trend | never run as such (channel class) | A, B `ql_keltner` |
| 29 | Time-series momentum | trend | `ts_momentum` REJECT (market exposure, not timing) | A |
| 30 | RSI extremes | mean rev. | `rsi2_reversion` REJECT; RSI(14) 30/70 never run | A, B `ql_rsi14` |
| 31 | Bollinger bands | mean rev. | Connors %b study (2026-11-25); 20/2 band never run as a trigger | A, B `ql_bollinger` |
| 32 | Stochastic oscillator | mean rev. | never run; same number as 02 | A (B via `ql_williams_r`) |
| 33 | Commodity channel index | mean rev. | never run | A, B `ql_cci` |
| 34 | Distance pairs trade | mean rev. | spread-pairs study (2026-11-29) failed | A |
| 35 | Cointegration spread | mean rev. | spread-pairs study failed | A |
| 36 | Ornstein-Uhlenbeck half-life | diagnostic | not a rule | A |
| 37 | Distance from VWAP | mean rev. | study 12 (VWAP pullback, Nasdaq futures) REJECT; CFD volume cannot make a VWAP | A |
| 38 | Cross-sectional momentum | factor | can't (stock universe) | A |
| 39 | One-month reversal | mean rev. | can't (stock universe) | A |
| 40 | Post-earnings drift | factor | can't (earnings data) | A |
| 41 | Size and value | factor | can't (fundamentals) | A |
| 42 | Gross profitability | factor | can't (fundamentals) | A |
| 43 | Betting against beta | factor | can't (stock universe) | A |
| 44 | Low volatility | factor | can't (stock universe) | A |
| 45 | Quality minus junk | factor | can't (fundamentals) | A |
| 46 | Dual momentum | factor | can't as published (bonds, T-bills) | A |
| 47 | Carry | factor | futures carry plan of 2026-11-29 not pursued; FX carry never run | A, C3 |
| 48 | Risk parity | portfolio | sizing method, not a rule | A |
| 49 | Equal weight | portfolio | sizing method | A |
| 50 | Sixty-forty | portfolio | can't (no bond data) | A |
| 51 | Volatility targeting | portfolio | only inside Volrix V2's crypto EWMAC | A, C2 |
| 52 | CPPI | portfolio | sizing method | A |
| 53 | Kelly fraction | portfolio | sizing method | A |
| 54 | Black-Litterman | portfolio | sizing method | A |
| 55 | Hierarchical risk parity | portfolio | sizing method | A |
| 56 | Mean-variance weights | portfolio | sizing method | A |
| 57 | Iron condor | options | can't | A |
| 58 | Calendar spread | options | can't | A |
| 59 | Covered call | options | can't | A |
| 60 | Cboe BuyWrite | options | can't | A |
| 61 | Cboe PutWrite | options | can't | A |
| 62 | Protective put | options | can't | A |
| 63 | Merger arbitrage | factor | can't (deal data) | A |
| 64 | Convertible arbitrage | options | can't (bonds) | A |
| 65 | Index arbitrage | execution | can't as a trade (needs the cash basket); a check on Nasdaq future vs CFD | A |
| 66 | Triangular FX | execution | never run; a check on the lab's dollar and yen pairs | A |
| 67 | Cash and carry | crypto | funding carry study (2026-11-28) failed; a check on gold future vs spot | A |
| 68 | Futures roll yield | factor | a split of one real roll | A |
| 69 | Dollar-cost averaging | portfolio | a plan, not an edge | A |
| 70 | Sell in May | calendar | turn-of-month, pre-holiday, month-end, opex run; Sell in May never | A, C1 |
| 71 | January effect | calendar | can't as published (small caps) | A |
| 72 | Martingale staking | portfolio | the page's own warning | A |
| 73 | Curve steepener | portfolio | can't (bond futures) | A |
| 74 | VIX futures curve | options | can't (VIX futures) | A |
| 75 | Perpetual funding | crypto | funding carry study failed | A |
| 76 | COT extreme | calendar | never run; needs CFTC data and a cutoff from Jeff | A, D |
| 77 | Avellaneda-Stoikov quotes | execution | can't (market making needs order books) | A |
| 78 | Inventory-aware quotes | execution | can't | A |
