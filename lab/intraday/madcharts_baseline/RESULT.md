> Copy of the Trading Lab project file `claude/madcharts-baseline-result-2026-12-16.md`.  Names starting with `claude/` are project files; the same code sits in this folder, with the full scan in `scan*.csv.gz`.

# MadCharts "Baseline": result with a 4,800-setting scan on each market (December 16, 2026)

Strategy: `madcharts-baseline-strategy-2026-12-16.md`. Rules, saved before the run: `madcharts-baseline-rules-2026-12-16.md`. Code: `baseline_study.py`, `baseline_engine.py`, `baseline_data.py`. Rebuild: `baseline_verify.py`. All 9,600 scan rows: `madcharts-baseline-scan-2026-12-16.csv`, sent to Jeff in the chat (the code rebuilds it). One run.

## Short answer
- **As taught: FAIL on both markets.** Gold came out just under break-even. Nasdaq lost badly.
- **The scan: FAIL.** Of 9,600 combinations, two reached the confirm years, both on Nasdaq. Both lost money there.
- **The scan's best settings look like luck.** Luck alone beats the best gold setting 96% of the time and the best Nasdaq setting 83% of the time.

## As taught (15-minute bars, July 2021 to April 20, 2026)
| | Needed | Gold | Nasdaq futures |
|---|---|---|---|
| Trades (days) | 150 days | 1,569 (794) | 1,984 (849) |
| Win rate | | 30% | 31% |
| Average trade | above zero | -0.01R | -0.15R |
| t-stat of daily results | 2.58 | -0.19 | -3.65 |
| Profit factor | 1.15 | 0.98 | 0.75 |
| Average day at double cost | above zero | -0.31R | -0.58R |
| Positive years | 4 of 6 | 3 of 6 | 0 of 6 |
| Buys / sells, total | both above zero | +71R / -92R | -163R / -141R |
| Total | | -21R | -304R |
| Largest drawdown | | 100R | 309R |

- Gold by year: 2021 +19R, 2022 +41R, 2023 -35R, 2024 -38R, 2025 -21R, 2026 +13R.
- **Gold before costs was positive:** +0.13R a trade, profit factor 1.23, t-stat 1.88. Not strong enough to rule out luck. It came from buys (+193R) and not sells (+9R), in years when gold rose a lot.
- **Costs ate it.** The stop sits under one 15-minute candle, so costs are about 0.14R a trade on gold and 0.10R on Nasdaq.
- **A few trades carry everything.** The ten best gold trades made 240R. All the others together lost 260R.
- At 0.5% risk a trade, the gold drawdown is about 50% of the starting account. A 10% max-loss challenge ends long before that.

## The scan (July 2021 to December 2023)
| | Gold | Nasdaq |
|---|---|---|
| Combinations with 150+ trades | 4,704 | 4,723 |
| Made money after costs | 518 | 1,384 |
| Made money before costs | 2,411 | 3,075 |
| Median profit factor after costs | 0.84 | 0.93 |
| Best t-stat | 2.05 | 2.43 |
| Typical best t-stat from luck alone | 2.95 | 2.91 |
| Got through | 0 | 4 |

The four that got through on Nasdaq were reduced to two by the rule against near-copies.

| Nasdaq setting | 2021 to 2023 | 2024 to April 2026 |
|---|---|---|
| 15-minute, 100 EMA, 9/18, session break, stop past the structure, his exit | 609 trades, profit factor 1.49, t 2.43 | 626 trades, profit factor 0.74, t -2.42 |
| 30-minute, 50 EMA, no fast lines, baseline slope, stop past the structure, his exit | 511 trades, profit factor 1.49, t 2.09 | 544 trades, profit factor 0.81, t -1.54 |

## What each choice did (average profit factor after costs, scan years)
- **Bars:** slower was less bad. Gold 5 minutes 0.75, 15 minutes 0.83, 30 minutes 0.89, 60 minutes 0.95. Nasdaq 0.82, 0.97, 0.99, 0.99.
- **Stop:** past the structure beat the flip candle, 0.88 against 0.83 on gold and 0.96 against 0.92 on Nasdaq. He teaches the flip candle.
- **Context:** open, close and session filters together helped a little: 0.87 against 0.83 with none on gold, 0.96 against 0.93 on Nasdaq.
- **Fast lines:** 9/18, 5/13 or none made almost no difference.
- **Exit:** his scale-out was no worse than the others and best on gold before costs.
- No choice brought the average above 1.00.

## Checks
- Entry check before the run: the code fires on both of his gold trades.
- Hand-built exits, look-ahead, and a mirror test (prices upside down swap buys and sells). Dry run on three sets of made-up prices: as taught, -0.06R, +0.02R and -0.06R before costs.
- One dry-run set drifted strongly and let 146 settings through the scan. Many settings are near-copies and pass or fail together, which is why the confirm years matter.
- Separate plain-Python code rebuilt all 3,553 trades as taught, with every entry, exit and result the same, and matched both confirmed settings in both periods.

## What follows, by the rules set beforehand
- Rejected on gold and Nasdaq. No further versions on these bars. The bars after April 20, 2026 were not used for any result.

## Not answered
- His discretion: order flow, volume delta, options levels, news, and which setups he skips. He gives no rule for these.
- The Dow around the clock. The lab has only US hours.
