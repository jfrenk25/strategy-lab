> Copy of the Trading Lab project file `claude/madcharts-baseline-rules-2026-12-16.md`. Saved there before the run; added to this repo after it. Names starting with `claude/` are project files; the same code sits in this folder.

# MadCharts "Baseline": test rules with a 4,800-setting scan (written December 16, 2026, before any trade result was computed)

Jeff sent the video on December 16, 2026 and asked for the strategy to be written out, tested, and scanned across all combinations of settings. Strategy: `claude/madcharts-baseline-strategy-2026-12-16.md`. Code: `claude/baseline_engine.py`, `claude/baseline_study.py`, `claude/baseline_data.py`. Result: `claude/madcharts-baseline-result-2026-12-16.md`.

Two questions:
1. **Does the strategy as taught make money on gold and Nasdaq after costs?**
2. **Does any combination of settings, picked on 2021 to 2023, still work on 2024 to 2026?**

## Data
- **Gold, his main chart:** 1-minute bars. HistData 2021 to 2025, the lab's own file for 2026. Checked: 99.9 to 100% of hours match the lab's hourly gold within $0.50 in every year.
- **Nasdaq futures:** the lab's 1-minute file, joined at each contract change. Stands in for the Dow, which the lab only has for US hours.
- July 1, 2021 to April 20, 2026. Later bars are held back for anything that passes.

## What has been seen
- His three example trades. No backtest from him.
- **Entry check only, no exits or results:** on June to September 18, 2026 gold, the coded entry fires on both of his gold trades. September 17 buy at the bar closing 12:30 (his clock). September 8 sell at the bar closing 18:00, price 4,394.6 against his 4,394.3. These bars are in the held-back part and are used for nothing else. No definition was changed after the check.
- Related fails: EMA 13 touch, EMA 9/15 pullback with a reversal candle, VWAP pullback, EMA 8-13-21 cross.

## The strategy as taught (buy shown, sell is the mirror)
- **Bars:** 15 minutes. **Baseline:** 50 EMA. **Fast lines:** 9 and 18 EMA.
- **Touch:** the bar before closed above the baseline and this bar's low comes within 0.1 ATR(14) of it. The setup lives 8 more bars. A close more than 0.5 ATR below the baseline kills it.
- **Candle flip:** a bullish bar closes above the high of the last bearish bar and above both fast lines. Can be the touch bar itself.
- **Context:** the close is above the day's open and the previous day's close, and London has broken Asia's high or New York has broken London's high that day. Day: 17:00 to 17:00 New York. Asia 20:00 to 02:00, London 03:00 to 07:00, New York from 08:00, read off his chart boxes.
- **Entry:** the open of the next minute. **Stop:** the flip bar's low.
- **Exit:** 25% at the day's high so far, 25% at the previous day's high, then stop to breakeven. A level already behind the entry is skipped and its share runs. The rest leaves when price has touched the same baseline on bars four times as long, at 1R profit or better, and then breaks the low of a finished bearish bar.
- One position at a time. Out after 7,200 minutes of trading (about 5 days).
- No trade if costs would be more than a third of the risk.

Left out because he gives no rule: the 5-minute check, order flow, volume delta, options levels, news, and "not one big candle".

## The scan: 4,800 combinations on each market
| Input | Values |
|---|---|
| Bars, minutes | 5, 15, 30, 60 |
| Baseline type | EMA, SMA |
| Baseline length | 20, 50, 100, 200 |
| Fast lines to reclaim | 9/18, 5/13, none |
| Context | none, baseline slope (10 bars), open and close, session break, both of the last two |
| Stop | flip bar, lowest low since the touch |
| Exit | his scale-out, 2R, 3R, 5R, a close back through the slower fast line |

## Fills and costs
- Stops and targets are checked minute by minute. A minute that reaches both counts as the stop. Gaps through a stop fill at the open.
- `lab/costs.py`: gold 0.006% a side, Nasdaq 0.005% a side, and the same again on a stopped exit. Overnight financing is not charged.
- Results in R (1R is the trade's own risk), added up by day of entry.

## Verdict on the strategy as taught, per market, July 2021 to April 20, 2026 (all must hold)
1. 150 or more traded days.
2. Average day above zero, t-stat 2.58 or more (two markets tested).
3. Profit factor 1.15 or more.
4. Above zero at double cost.
5. Positive total in at least four of six calendar years.
6. Buys and sells each above zero.

## The scan
- **Scan years:** July 1, 2021 to December 31, 2023.
- **Gets through if:** 150 or more trades, t-stat 2.00 or more, profit factor 1.10 or more, above zero at double cost, and the average t-stat of its neighbours (one step in bar size or baseline length) is above zero.
- **At most five per market go on,** best t-stat first. No two with the same bar size and exit, so they are not five copies of one idea.
- **Luck check:** each setting's days are shifted to an average of zero and whole days redrawn 2,000 times, the same days for all settings. Reported: how often luck alone beats the real best.

## Confirm years: January 1, 2024 to April 20, 2026 (all must hold)
Only for settings that got through.
1. 100 or more trades.
2. t-stat at the 1% level shared over all settings confirmed on both markets (2.33 for one, 2.88 for five, 3.09 for ten).
3. Profit factor 1.15 or more.
4. Above zero at double cost.
5. Positive total in at least two of 2024, 2025 and 2026.
6. Buys and sells each above zero.

## Checks before the run
- Hand-built cases for the exits, a look-ahead test, and a dry run on made-up prices with no edge.

## What I expect
- As taught: a fail. With 4,800 combinations, some will look good in the scan years by luck. I expect none to hold up in 2024 to 2026.

## What a result means
- PASS: one run on the held-back bars, then the forward watch. FAIL: rejected on these bars, no further versions.
- A fail does not test his discretion, the order flow reading or his choice of days.
- This runs once.
