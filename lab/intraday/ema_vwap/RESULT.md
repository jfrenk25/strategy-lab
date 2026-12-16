> Copy of the Trading Lab project file `claude/ema-vwap-result-2026-12-16.md`.  Names starting with `claude/` are project files; the same code sits in this folder, with the full scan in `scan*.csv.gz`.

# EMA 11 + VWAP on Nasdaq futures, with a settings scan: result (December 16, 2026)

Rules, saved before the run: `ema-vwap-rules-2026-12-16.md`. Code: `ema_vwap.py`. Rebuild: `ema_vwap_verify.py`. All 504 settings: `ema-vwap-scan-2026-12-16.csv`, sent to Jeff in the chat (the code rebuilds it). One run.

## Short answer
- **The posted rule: FAIL.** It lost money after costs, with a profit factor of 0.91.
- **The scan: nothing got through.** 0 of 504 settings met the bar on 2021 to 2023, so none was run on 2024 to 2026.
- **The best setting looks like luck.** Its t-stat was 1.78. Pure luck across this many settings beats that 65% of the time.
- **His numbers do not come from the rule as he posted it.** See below.

## The posted rule (3-minute bars, May 3, 2021 to November 27, 2026)
| Check | Needed | Got | |
|---|---|---|---|
| Traded days | 150 | 1,368 (4,652 trades) | ok |
| Average day, t-stat | above zero, 2.33 | -0.028%, -1.94 | miss |
| Profit factor | 1.15 | 0.91 | miss |
| Average day at double cost | above zero | -0.062% | miss |
| Positive years | 4 of 6 | 1 of 6 | miss |
| Positive before 2023 and from 2023 | both | neither | miss |

- Total: -38.1% of price, or about -$15,100 on one MNQ contract. Largest drawdown about $16,500.
- By year, % of price: 2021 -6.3, 2022 -2.6, 2023 -11.1, 2024 +0.6, 2025 -7.6, 2026 -11.2.
- Win rate 29%. Median hold 12 minutes. 3.4 trades a traded day. Buys and sells both lost.
- **Before costs it was a coin flip:** profit factor 1.02, t-stat 0.45. That is about $0.52 a trade on one MNQ.
- **Cheaper costs do not save it.** The lab's table charges about $3.77 a round trip on MNQ, which is more than many futures accounts pay. At $1.00 a round trip it still loses.

## Against his claim
| | His post (MES, since 2023) | Posted rule here (NQ, since 2023) |
|---|---|---|
| Trades | 396 | 3,329 |
| Win rate | 56.6% | 29% |
| Profit factor | 1.92 | 0.90 |

- Across all 504 settings the highest win rate was 39%. An exit on a close through a short average gives many small losses and a few large gains.
- Theory, not tested: his backtest has something the post leaves out, such as a profit target, a filter or a time window.
- **His market, roughly:** on the lab's S&P 500 bars, where VWAP is only approximate, the rule also lost (profit factor 0.84, t-stat -3.67; since 2023, 0.85). On Nasdaq the same shortcut gave 0.90 against 0.91 with real volume, so the shortcut moves the answer little.

## The scan (May 3, 2021 to December 31, 2023)
- 504 settings: EMA 5 to 50, bars of 1 to 15 minutes, VWAP from 9:30 or 18:00, last entry 12:00 or 15:45, three day rules.
- 152 of 504 made money after costs. 351 did before costs. Median profit factor 0.94 after costs, 1.03 before.
- None reached a t-stat of 2.00. The best was EMA 8, 15-minute bars, VWAP from 18:00, done after one winner: 1,655 trades, profit factor 1.14, t-stat 1.78.
- Luck check: the typical best t-stat from 504 settings with no edge was 2.04. The real best was below that.

| Bar size | Average profit factor | Average t-stat |
|---|---|---|
| 1 minute | 0.88 | -2.89 |
| 2 minutes | 0.93 | -1.54 |
| 3 minutes | 0.94 | -1.14 |
| 5 minutes | 0.95 | -0.76 |
| 10 minutes | 0.97 | -0.33 |
| 15 minutes | 1.05 | +0.55 |

- Slower bars did better mostly because they trade less and pay less in costs. 69 of the 84 settings on 15-minute bars were above zero. They are near-copies of each other, so that is closer to one weak result than 69.

## Checks
- Before the run: hand-built days, the lines against slow versions, a look-ahead test, and a dry run on four sets of made-up prices (before-cost t-stats -0.24, +0.04, -0.03, +0.94; nothing got through the scan).
- After the run: separate plain-Python code rebuilt all 4,652 trades of the posted rule. Every one matched. Ten scan settings, the best one included, matched on trades, t-stat and profit factor.

## What follows, by the rules set beforehand
- Rejected on these bars. No further EMA, bar, hour or VWAP versions on this file. Nothing goes on the forward watch.
- The 2024 to 2026 years were not read for any scanned setting.
- Not answered: real MES futures. The lab has no 1-minute S&P futures file. The exact Roboquant settings were not seen.
