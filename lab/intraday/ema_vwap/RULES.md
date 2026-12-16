> Copy of the Trading Lab project file `claude/ema-vwap-rules-2026-12-16.md`. Saved there before the run; added to this repo after it. Names starting with `claude/` are project files; the same code sits in this folder.

# EMA 11 + VWAP on Nasdaq futures, with a settings scan: test rules (written December 16, 2026, before any signal, trade or result was computed)

Jeff sent the post on December 16, 2026, approved one run on the NQ futures bars, then asked for a range of input settings to be scanned as well. Code: `claude/ema_vwap.py`. Result: `claude/ema-vwap-result-2026-12-16.md`.

Two questions:
1. **Does the posted rule make money on Nasdaq futures after costs?**
2. **Does any nearby setting, picked on 2021 to 2023, still work on 2024 to 2026?**

## Where the rule comes from
- @algojan on X, December 16, 2026 (status 2133185374495092767). EMA 11 above VWAP and a candle closing above the EMA buys. EMA below VWAP and a close below it sells. A close back through the EMA exits. After one winner, done for the day.
- His claim: Roboquant backtest on MES since 2023, 396 trades, 56.6% winners, profit factor 1.92, +$31,822, largest drawdown 22%.
- The post does not give bar size, hours, contracts or costs. An earlier post of his with the same idea (bookmark review, November 25, 2026) used 3-minute bars.

## What has been seen
- His numbers above. No result of this rule on any lab data.
- Layout counts only: the NQ file runs from April 21, 2021 to November 27, 2026. 1,398 sessions have all 390 minute bars from 9:30 to 15:59. 50 short sessions are skipped. There are 22 contract changes, all at 18:00 New York.
- Related fails: VWAP pullback with two 200-bar averages on this same file (lab study 12, November 29; its 2024 to 2026 part was never computed), EMA 13 touch, EMA 9/15 pullback, EMA 8-13-21 cross. Every moving-average rule so far has failed.

## The posted rule, as tested (New York time)
- Data: `lab/data_fut/NAS100_fut_1m.csv.gz`, 1-minute bars with exchange volume. Full sessions only. The first session of a new contract is skipped.
- Bars: 3 minutes, on the clock, built from the 1-minute bars.
- EMA: 11 bars, weight 2 / 12, on 3-minute closes, run around the clock so it is warm at 9:30.
- VWAP: typical price (high + low + close) / 3 times volume, from 9:30, read at the bar's close.
- **Buy:** flat, EMA above VWAP, bar closes above the EMA. **Sell:** the mirror. First decision at the 9:33 close, last new entry at the 15:45 close.
- **Exit:** a bar closes on the other side of the EMA. Anything open at the end leaves at the 15:59 close.
- Entries and exits fill at the open of the next 1-minute bar. An exit and a new entry can share that open.
- **Done for the day** after the first trade that makes money after costs. Otherwise no limit on trades.
- Costs: `lab/costs.py`, 0.005% of price a side.
- Results are in percent of price per trade, added up by day. Also shown in dollars for one MNQ contract ($2 a point).

## Verdict on the posted rule: May 3, 2021 to November 27, 2026 (all must hold)
1. At least 150 traded days.
2. Average day above zero, t-stat 2.33 or more.
3. Profit factor 1.15 or more.
4. Average day above zero at double cost.
5. A positive total in at least four of the six calendar years.
6. A positive total both before 2023 (years he did not show) and from 2023 on (his years).

## The scan: 504 settings
| Input | Values |
|---|---|
| EMA length | 5, 8, 11, 15, 21, 34, 50 |
| Bar size, minutes | 1, 2, 3, 5, 10, 15 |
| VWAP starts | 9:30, 18:00 the evening before |
| Last new entry | 12:00, 15:45 |
| Day rule | done after one winner, first trade only, no limit |

- Everything else stays as above. No value is added after the run.
- **Scan years:** May 3, 2021 to December 31, 2023. All 504 are reported.
- **A setting gets through the scan if:** 150 or more trades, t-stat of 2.00 or more on its daily totals, profit factor 1.10 or more, average day above zero at double cost, and the average t-stat of its direct neighbours (one step in EMA length or bar size, all else equal) is above zero.
- **At most five go on,** the highest t-stats first.
- **Luck check on the whole scan:** every setting's daily results are shifted to an average of zero, whole days are redrawn 2,000 times with the same days for all settings, and the best t-stat of each redraw is kept. Reported: how often luck alone beats the real best.

## Confirm years: January 1, 2024 to November 27, 2026 (all must hold)
Computed only for the settings that got through. If none do, no scanned setting is run on these years.
1. At least 100 trades.
2. t-stat at the 1% level shared over the number of settings confirmed (2.33 for one, 2.58 for two, 2.88 for five).
3. Profit factor 1.15 or more.
4. Average day above zero at double cost.
5. A positive total in at least two of 2024, 2025 and 2026.

The posted rule is one of the 504 cells and its own verdict covers all years. That does not feed into which settings are picked.

## Also reported, without changing any verdict
- Before costs. Buys and sells. Each year. Trades since 2023, to set against his 396.
- **His market, roughly:** the posted rule on the lab's SPX500 contract bars (April 2021 to November 20, 2026). Their volume is quote activity, so that VWAP is only approximate. The same on the NAS100 contract bars shows how far that shortcut moves the answer.

## Checks before the run
- Hand-built days: a buy closed through the EMA, a sell, a loser then a new entry, stop after a winner, first trade only, the entry cutoff, the exit at the close, the cost arithmetic.
- Look-ahead: prices after a point are changed and no earlier trade may move.
- A dry run on made-up prices with no edge: before costs the average should be near zero.

## What I expect
- A fail on both. The rule trades often and short moving averages flip a lot, so costs should eat whatever is there.

## What a result means
- PASS: goes on the forward watch. FAIL: rejected on these bars. No further EMA, bar, hour or VWAP versions on this file.
- NQ is not MES. A fail does not prove his S&P numbers wrong. That needs 1-minute S&P futures.
- This runs once.
