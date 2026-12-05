# Lab rules

These are fixed. An idea is rejected unless it passes every check. Do not edit thresholds to rescue an idea.

## Data and fills
- 1-hour bars for BTCUSD, ETHUSD, XAUUSD, GBPJPY, USA30 and DEU30 (`lab/data`).
- Entry at the next bar's open. Stops and targets are checked on highs and lows. Gaps fill at the open. If stop and target fall in one bar, the stop is hit first.
- Fees per side: BTC 0.03%, ETH 0.04%, gold 0.02%, GBPJPY 0.015%, indices 0.025%. Stop slippage 0.02%.
- Exits are the same for every idea: stop at 2 or 3 ATR, target at 1.5 or 2.5 times the stop. Six-bar cooldown.

## Walk-forward
- A block is 12 months starting April 21.
- For each market and each test block, the config is chosen on the three blocks before it (two if only two exist), by t-stat, with at least 20 trades.
- Results are pooled over markets and test blocks.

## Checks (all must pass)
1. Profit factor of 1.15 or more.
2. At least 150 out-of-sample trades.
3. Profitable in at least 60% of test years.
4. Profitable in at least half of the markets.
5. Profit factor above 1.0 with costs doubled.
6. Beats 95% of 1,000 random-entry runs with the same trade count, sides and exits.
7. t-stat at or above the bar for the attempt number.

## Permutation test (added November 19, 2026, before any idea beyond the two seeds)
- Runs only for an idea that passes all seven checks, and before quarantine.
- Each market's bars are shuffled into 200 random paths. Gaps and in-bar moves are shuffled separately, so volatility and drift stay and real patterns are destroyed.
- The whole walk-forward, including config selection, is re-run on each path.
- p is the share of shuffled paths that do at least as well as the real one. The idea needs p of 0.01 or less.
- A parameter plateau is checked by hand before promotion: the neighbouring settings must also be profitable.

## Position mode (added November 19, 2026)
For ideas that hold weights across markets day by day: trend, relative value, stat arb. The idea file sets `mode="position"`.

- Daily bars built from the hourly data. The day rolls at 22:00 UTC. A weight decided at a day's close earns the next day's return.
- Total exposure is capped at 1. Every change in a weight pays that market's fee plus slippage.
- Walk-forward is the same: the parameter set for each test year is chosen on the three years before it.
- Checks (all must pass):
  1. Annualised Sharpe of 0.8 or more.
  2. At least 500 days in the market.
  3. Profitable in at least 60% of test years.
  4. At least half of the markets contribute a profit.
  5. Still profitable with costs doubled.
  6. Beats 95% of 1,000 copies of itself with the positions shifted in time.
  7. t-stat at or above the rising bar.
  8. Permutation test, p of 0.01 or less. Days are shuffled jointly across markets, so same-day links between markets survive.
- Quarantine: at least 100 days in the held-back block and a positive total.

## The rising bar
- Every idea tested is one attempt. The counter started at 96, the number of ideas tested before the lab existed.
- Required t-stat = the normal quantile at 1 - 0.05 / attempts. At attempt 100 that is about 3.3.
- The bar only goes up. Changing an idea file and re-running it is a new attempt.

## Quarantine
- The block starting April 21, 2026 is held back. No idea sees it during the checks.
- An idea that passes all seven checks and the permutation test gets exactly one run on it. It needs 20 or more trades and a profit factor above 1.0.
- An idea that passes quarantine is a CANDIDATE. That means "worth watching on new data", never "proven".

## Ensembles
- Only CANDIDATE ideas may be combined. Weights are equal and fixed.
- An ensemble is itself an idea: it counts as an attempt and must pass the same checks.

## Journal
- Every run appends to `JOURNAL.md`. Entries are never edited or deleted.

## Screen and confirm (added November 20, 2026, before any idea ran under it)
A second track, separate from the one above. It tests many machine-built ideas cheaply, then checks the survivors on years the screen never saw. Code: `lab/screen.py`.

### Ideas
- An idea is built from parts: trigger, direction (follow or fade), regime filter, session filter and one of the four standard exits.
- The catalogue is fixed at 4,000 ideas (version 1) and is screened in a fixed shuffled order. Each idea is screened once.
- These ideas have no stated reason and no stated loser. Fresh data replaces the reason.
- Fills, fees, slippage and the six-bar cooldown are the same as above. One exit per idea, so nothing is tuned.

### Data split
- Screen years: every trade entered before April 21, 2024.
- Confirm years: April 21, 2024 to April 20, 2026. The screen never reads results from these years.
- Quarantine: the block starting April 21, 2026, as above.
- Caveat: the 100 ideas tested before this track did use the confirm years. They are unseen only by screened ideas.

### Screen (loose on purpose; all must pass)
1. At least 150 trades.
2. Profit factor of 1.10 or more.
3. t-stat of 1.65 or more.
4. Profitable in at least half of the markets.
5. Profit factor above 1.0 with costs doubled.

### Confirm (one run per survivor; all must pass)
1. At least 60 trades in the confirm years.
2. Profit factor of 1.15 or more.
3. Profitable in at least half of the markets.
4. Profit factor above 1.0 with costs doubled.
5. Beats 95% of 1,000 random-entry runs with the same trade count, sides and exits.
6. t-stat at or above the survivor bar: the normal quantile at 1 - 0.05 / survivors, where survivors is the number of ideas ever sent to confirm, counted as 20 until it passes 20. So the bar starts at about 2.81 and only goes up.
   - Amended November 20, 2026, after the first batch of 100: the count of 20 was added because the first few survivors would otherwise face a bar as low as 1.64. One survivor had been judged by then. It failed with a t-stat of -0.25, so no verdict changed.

### After confirm
- A confirmed idea gets one quarantine run: 20 or more trades and a profit factor above 1.0. Passing makes it a CANDIDATE.
- A CANDIDATE from this track means the same as above: worth watching on new data, never proven.

### Counting
- Screened ideas do not raise the attempt counter of the main track, and main-track ideas do not raise the survivor bar.
- Every screened idea is logged in `lab/screen/log.csv`. Every survivor gets a journal entry and a file in `lab/screen/confirm/`.
- Changing a threshold, a part or the split means a new catalogue version and a new log. Past results stay.

## Growing catalogue (added November 20, 2026, before any new trigger ran)
Catalogue version 1 (4,000 ideas) is fully screened. From here the catalogue grows.

- A new trigger is one file in `lab/triggers`. It returns +1, -1 or 0 at each bar, using the current bar and earlier bars only.
- Every trigger must cite an outside source: a paper, a book, a public write-up or open-source code. It must not be designed from this lab's own confirm results.
- A trigger has at most 3 parameter sets. Each set is expanded into every direction, regime filter, session filter and exit: 160 ideas, or 40 for a time-based trigger.
- `screen.py` checks each new file for look-ahead and registers it. A registered file never changes. A changed idea is a new trigger with a new name.
- The catalogue is append-only. The 4,000 ideas of version 1 and their results stay as they are.
- Screen and confirm thresholds, the data split and the survivor bar are unchanged. The survivor count carries on from 87, so a new survivor needs a t-stat of about 3.25 or more on the confirm years.
- Caveat: every new survivor is judged on the same confirm years. The rising bar is the defence. The forward watch below is the final judge.

## Forward watch (added November 20, 2026, before any forward price bar existed)
The third gate. An idea is tracked on price bars that did not exist when it was registered. No money is involved. Code: `lab/forward.py`.

### Who is watched
- Every CANDIDATE.
- Every near miss: a screen survivor that passed every confirm check except the survivor bar. The 12 near misses of catalogue version 1 were registered on November 20, 2026.
- An idea is registered once, with its parts frozen. It is never edited or removed.

### What counts
- Only trades entered at or after 00:00 UTC on the day after registration.
- Fills, fees, slippage and exits are the same as everywhere else in the lab.
- A market added to the lab later counts from its first bar after the idea's start date.

### Verdict (given once, at the first run with 200 or more forward trades)
All must hold, or the idea fails:
1. Profit factor of 1.15 or more.
2. Profit factor above 1.0 with costs doubled.
3. Profitable in at least half of the markets that traded.
4. t-stat at or above the normal quantile at 1 - 0.05 / watched, where watched is the number of ideas ever registered.

- Before 200 trades the status is WATCHING. Nothing is concluded from a partial count.
- FORWARD PASS means the idea may go to the account-fit check. It is still not a guarantee.
- The forward watch needs new price bars in `lab/data`. If the data is not refreshed, nothing moves.

## New-market test (added November 20, 2026, before any new-market data arrived)
A one-time check of the watched ideas on markets the lab has never used. It asks one question: does the rule work somewhere it was never looked at?

- Markets: NAS100, SPX500, USOIL, EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD and EURJPY. Hourly bars from April 21, 2021 to the day of the download.
- Who: every idea on the forward watch on November 20, 2026 (13 ideas). Their parts are frozen.
- Fees per side: forex 0.015%, indices 0.025%, oil 0.03%. Slippage, fills, exits and the cooldown are the same as everywhere else.
- One run per idea, on the new markets only. No second run, no changed parts, no dropped markets. A market whose download fails is left out and named in the journal.
- All must hold:
  1. At least 150 trades.
  2. Profit factor of 1.15 or more.
  3. Profit factor above 1.0 with costs doubled.
  4. Profitable in at least half of the new markets.
  5. Beats 95% of 1,000 random-entry runs with the same trade count, sides and exits.
  6. t-stat of 2.67 or more (the normal quantile at 1 - 0.05 / 13, for 13 ideas tested). First written as 2.65 by a rounding slip; corrected to the formula's value before the run.
- An idea that passes is a CANDIDATE. It stays on the forward watch, which is still the last gate before the account-fit check.
- An idea that fails stays on the forward watch too, marked as failed here. Nothing is removed.
- The new markets are kept apart in `lab/data_new`. They do not join the screen until a new catalogue version says so.

## Catalogue version 3: fifteen markets (added November 20, 2026, before any trigger ran under it)
The new-market test showed that every watched idea lost money on markets it was not found on. From here a new idea has to work broadly to survive.

- Applies to every trigger registered from now on. The 4,320 ideas already screened are not re-run, and their results stand.
- Markets: the six lab markets plus NAS100, SPX500, USOIL, EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD and EURJPY (`lab/data_new`).
- Fees per side for the nine: forex 0.015%, indices 0.025%, oil 0.03%. Everything else about fills and exits is unchanged.
- The data split is unchanged: screen years before April 21, 2024; confirm years to April 20, 2026; quarantine after that.
- Screen and confirm thresholds are unchanged. "Half of the markets" now means 8 of 15.
- The survivor count carries on from 109, so the bar keeps rising.
- The nine added markets were used once, for the new-market test of 13 older ideas. No new trigger has touched them.
- Forward watch: every watched idea, old or new, is tracked on all fifteen markets from its start date.

## Paper track (added November 20, 2026, before any paper was tested under it)
A paper is a published study that states trading rules. The paper track finds them, writes each one down, and tests the ones the lab's data can test. Files: `lab/papers/`. Tool: `lab/tools/paper.py`.

### Finding and filtering
- Sources: new listings on arXiv (quantitative finance), SSRN and NBER.
- Every abstract looked at is logged in `papers/seen.csv` as kept or dropped, with a reason. A paper is looked at once.
- Kept: the abstract points to explicit buy and sell rules. Dropped: everything else.

### One file per paper
- Each kept paper gets `papers/ID.yaml`: formulas, variables, entry and exit rules, market, timeframe, the data it needs, and the results the authors report.
- The authors' results are copied as they state them and are never mixed with the lab's numbers.
- The file is written in the lab's own words. Formulas are facts and may be stated. Long passages are not copied.

### What can be tested
- The lab has 1-hour bars for fifteen markets since April 2021 (gold since 2009) and nothing else.
- A paper whose rule needs other data is marked `cant_test`, with the missing data named. It is not approximated with data the lab happens to have.
- A testable paper is tested on its own market if the lab holds it. If the paper claims the rule is general, it runs on all fifteen.

### How a paper is tested
- It becomes one idea in the main track and counts as one attempt against the rising bar. The seven checks apply unchanged.
- The idea is coded from the paper's rule as written. Its settings are the paper's settings. Nothing is tuned to the lab's data.
- Formula check: the idea file carries a second, slow, literal version of each formula. `tools/check_formula.py` compares the two on random price paths before the test. They must agree on every bar. This catches slips in the code. It cannot catch a misreading of the paper.

### Nearby settings (applies to every signal idea in the main track from attempt 104 on)
- An idea that passes the seven checks and the permutation test is re-run with each number in its settings moved 20% down and 20% up, one at a time.
- At least two thirds of those re-runs must keep a walk-forward profit factor above 1.0. If not, the idea is rejected before the quarantine run.
- This check can only reject an idea. It never rescues one.

### Before and after publication
- The walk-forward test years are split at the paper's publication date. Years that end before it are "before". Years that start on or after it are "after". A year that straddles the date is left out of the split.
- Both halves are reported when they exist. Most papers were published before the lab's data begins, so often only "after" exists.

### Verdict for a paper
- `holds_up`: the idea reached CANDIDATE.
- `decayed`: not a candidate; at least two "before" years with a positive total and at least 60% of them profitable; and at least one "after" year with a total at or below zero.
- `failed`: tested and rejected, and not `decayed`. It means the rule failed on the lab's markets and costs, not that the paper is wrong about its own.
- `cant_test`: the lab lacks the data.

### Morning brief
- Each run writes `lab/briefs/DATE.md`: papers scanned, kept and dropped; each verdict; which missing data blocks the most papers; and the screen and forward-watch totals.
- For a paper that holds up, the brief says in which market conditions the edge might stop working. That part is a theory and is labelled as one.

### Main-track markets (amended November 20, 2026)
- An idea may name any of the fifteen markets, or ask for all fifteen. An idea that names none still runs on the original six, so earlier results are unchanged.

## Intraday study 1: opening range breakout (written November 21, 2026, before any 1-minute data was downloaded)
A one-off study on 1-minute bars, which the rest of the lab does not have. Code: `lab/intraday/orb.py`. Data: `lab/data_1m/`.

### Where the rule comes from
- A YouTube video, "I Built a Trading Bot to Pass Prop Firm Challenges" (Jan - Algo Trader, October 29, 2026). It reports 296 trades since 2024 with a 93% win rate and a profit factor of 2.45 on Nasdaq futures, after its filters were adjusted on that same period.
- The video states the range (9:30 to 9:45 New York time), the direction rule, a 10-minute time exit and a relative-volume filter of 0.5 to 1.5. It does not state the entry time clearly, the stop and target sizes, or its volatility band.
- So this study tests the core of the rule, with the unstated parts fixed below before any data is seen. It is the lab's version, not a copy of the video's bot.

### The rule
- Market: Nasdaq 100 index, 1-minute bars, New York time with daylight saving handled.
- Range: the highest high and lowest low of the bars from 9:30 to 9:44.
- Decision: at the close of the 9:59 bar. Close above the range high: buy. Close below the range low: sell. Inside the range: no trade.
- Entry: the open of the 10:00 bar. Exit: the open of the 10:10 bar. No stop and no target, so the test measures the signal itself.
- Test A uses the video's volume filter: the 9:59 bar's volume divided by the average volume of the 14 bars before it must be between 0.5 and 1.5.
- Test B uses no filter.
- A day is skipped if fewer than 12 of the 15 range bars exist, or if the 9:59, 10:00 or 10:10 bar is missing.
- Cost: 0.005% of price per round trip, about 1 Nasdaq point, covering commission and slippage on a futures contract. The double-cost check uses 0.01%.

### The data split
- Unseen years: April 21, 2021 to December 31, 2023. The video's backtest starts in 2024, so its settings were never fitted to these years. The verdict comes from here.
- The video's years: January 1, 2024 to the download date. Reported for comparison only.

### Pass, on the unseen years (each test is judged on its own)
1. At least 150 trades.
2. Average net return per trade above zero, with a t-stat of 2.58 or more (the normal quantile at 1 - 0.01 / 2, for two tests).
3. Profit factor of 1.15 or more.
4. Average return still above zero at double cost.
5. A positive total in at least two of the three calendar years 2021, 2022 and 2023.

### Also reported, without changing the verdict
- The same two tests on the S&P 500 and the Dow, to show whether the effect is broad.
- Win rate, average win and average loss, so the result can be compared with the video's.

### What a result means
- PASS: the rule earns a forward watch on new 1-minute data and a second study with stops and targets. It is not a reason to trade or to buy a challenge.
- FAIL: the rule is rejected. It is not re-run with a different range, entry time, holding time or filter on this data.
- If the video's exact settings are obtained later, testing them is a new study with its own count.

## Intraday study 2: opening range variations (written November 21, 2026, before any 1-minute data reached the lab)
Study 1 tests one version of the opening range rule. This study tests a fixed family of 36, so that trying variations cannot turn into tuning. Code: `lab/intraday/orb2.py`. Data: full-session 1-minute bars in `lab/data_1m/`.

### The 36 versions
Every combination of four parts. Times are New York time.
- Range: the high and low of the first 5, 15 or 30 minutes from 9:30.
- Entry, one of:
  - Breakout: the first 1-minute bar after the range ends, and before 11:00, that closes outside the range. Enter at the next bar's open.
  - Fixed check: the bar that ends 15 minutes after the range ends (9:49, 9:59 or 10:14). If it closes outside the range, enter at the next bar's open. Inside the range: no trade.
- Exit: the open of the bar 10 minutes after entry, 60 minutes after entry, or at 15:55.
- Direction: with the break (buy above, sell below) or against it.
- One trade per market per day at most. No stops and no targets, so each version measures a signal and nothing else.
- A day is skipped for a market if more than a fifth of its range bars are missing, or if the entry or exit bar is missing.
- Cost: 0.005% of price per round trip. The double-cost check uses 0.01%.

### Markets and counting
- Nasdaq 100, S&P 500 and Dow, tested together.
- The three move together, so a day counts once: each day's result is the average of the markets that traded that day. All statistics below are on those daily averages.

### Data split
- Screen years: April 21, 2021 to December 31, 2023.
- Confirm years: January 1, 2024 to the download date. A version sees these only if it passes the screen.
- One version (15-minute range, fixed check, 10-minute exit, with the break) is close to the video's rule and to study 1, whose results on both periods will already have been seen. That is noted, not corrected for: the steps below are mechanical.

### Screen (all must hold)
1. At least 150 traded days.
2. Average above zero, with a t-stat of 1.65 or more.
3. Profit factor of 1.10 or more.
4. Average above zero on at least two of the three markets taken alone.
5. Average above zero at double cost.

### Confirm (one run per survivor; all must hold)
1. At least 150 traded days.
2. Average above zero, with a t-stat at or above the normal quantile at 1 - 0.05 / survivors, where survivors is counted as 5 if fewer than 5 pass the screen. So the bar is 2.33 or higher.
3. Profit factor of 1.15 or more.
4. Average above zero on at least two of the three markets taken alone.
5. Average above zero at double cost.
6. A positive total in at least two of the calendar years 2024, 2025 and 2026.

### What a result means
- CONFIRMED: the version earns a forward watch on new 1-minute data and a later study with stops and position sizing against prop-firm limits. It is not a reason to trade or to buy a challenge.
- Everything else is rejected. No version is re-run with other numbers on this data, and no version is added to the family after the data has been seen.
- All 36 results are logged, including the ones that fail.

## Intraday study 3: the video's own settings (written November 21, 2026, before any 1-minute data reached the lab)
Study 1 said that if the video's exact settings turned up, testing them would be a new study. Jeff sent a screenshot of the settings panel after studies 1 and 2 were registered. Code: `lab/intraday/orb3.py`. Data: the same first-hour 1-minute files as study 1.

### The settings in the screenshot
Range 9:30 to 9:45. Entry time 9:59. One trade a day. ATR period 14. Stop 1 ATR. Target 2 ATR. Time exit 10 minutes. Relative volume: lookback 14, minimum 0.5, maximum 1.5. ATR regime: average length 14, minimum 1, maximum 3.

### The rule
- Range, decision bar, entry (open of the 10:00 bar) and volume filter: the same as study 1, test A.
- ATR: the average true range of the 14 one-minute bars ending with the 9:59 bar.
- Stop: 1 ATR against the trade from the entry price. Target: 2 ATR in favour.
- The bars from 10:00 to 10:09 are checked in order. Neither level reached: exit at the open of the 10:10 bar.
- A bar that opens beyond the stop exits at that open. A target is filled at the target price, never better.
- Test A adds the ATR regime filter: the ATR at 9:59 divided by the average of the last 14 ATR values must be between 1 and 3.
- Test B leaves the ATR regime filter out.
- Cost, skipped days, markets: the same as study 1. A day is also skipped if there are too few bars before 9:59 to work out the ATR figures.

### What is assumed, because the screenshot does not say
- That ATR is measured on 1-minute bars as a simple average of true range.
- That "ATR regime" means the ratio described above. Test B exists because this reading may be wrong.
- The volume is Dukascopy's index volume, not futures volume. The prices are bid prices.

### Stops inside a 1-minute bar
- A 1-minute bar can touch both the stop and the target. The bar does not say which came first. Tick data would.
- The verdict counts every such trade as a loss at the stop.
- The same trades counted as wins are reported next to it, with how many trades this affects. If the two differ enough to change the verdict, the answer needs tick data and the study says so.

### Pass, on the years before 2024 (each test is judged on its own)
The same five checks as study 1, including the t-stat of 2.58 for two tests. The years from 2024 are reported for comparison with the video's 93% win rate and 2.45 profit factor.

### What a result means
- PASS: a forward watch on new data and a tick-data check of the trades. It is not a reason to trade or to buy a challenge.
- FAIL: rejected. Not re-run with other settings on this data.

## Intraday study 4: hold to the close, as one group (written November 22, 2026, before these versions' results from 2024 on were computed)
One test, drawn from what study 2 showed. Code: `lab/intraday/orb4.py`. Data: the full-session files study 2 used.

### Where the idea comes from, and what has been seen
- In study 2's screen years, five of the six "with the break, exit at 15:55" versions had a positive average. None reached the screen bar, so all six were rejected one by one.
- This study asks a different question: do the six, taken together as one rule, make money in the years from 2024 on?
- The idea was picked after seeing the screen years. That is allowed here only because the test uses years in which none of the six has been computed.
- What has been seen from 2024 on: study 1 and study 3 (10-minute exits, with and without stops) and one study 2 version (5-minute range, 10-minute exit, against the break). None holds to the close.

### The rule
- The six versions: range of 5, 15 or 30 minutes; breakout or fixed check; with the break; exit at the open of the 15:55 bar. Entries, skipped days and cost exactly as in study 2.
- Markets: Nasdaq 100, S&P 500 and Dow.
- One number per day: for each version, the average across the markets it traded; then the average across the versions that traded. All statistics are on those daily numbers.
- Period: January 1, 2024 to November 20, 2026.

### Pass (all must hold)
1. At least 150 traded days.
2. Average above zero, with a t-stat of 2.58 or more.
3. Profit factor of 1.15 or more.
4. Average above zero on at least two of the three markets taken alone.
5. Average above zero at double cost.
6. A positive total in at least two of 2024, 2025 and 2026.
7. At least four of the six versions have an average above zero on their own.
8. The short trades taken alone have an average above zero, counting every short trade equally. Without this, a pass could be nothing more than the market rising.
   - The first draft of this check averaged short trades per day, like the group. A dry run on made-up prices showed that method is biased: on days when the versions disagree, the lone short is usually the one the price has already turned against, and it counted as a whole day. On random prices it made shorts look like losers. The check was changed to equal weight per trade before any real result was computed.

### Also reported, without changing the verdict
Each version alone, long trades alone (every trade counted equally), and win rate.

### What a result means
- PASS: a forward watch on new 1-minute data and a later study with stops and position sizing against prop-firm limits. It is not a reason to trade or to buy a challenge.
- FAIL: the opening range idea is closed on this data. No further versions, groups or filters are tried on these files.
- This study runs once.

## Intraday study 5: the video's 93% run, replayed on ticks (written November 22, 2026, before any tick data was downloaded)
Studies 1 and 3 could not reproduce the video's 93% win rate. Reading the video frame by frame showed why: the 93% run is not the settings the video shows being typed in. Code: `lab/intraday/orb5.py`. Data: Dukascopy tick quotes for the Nasdaq 100, a few minutes around 10:00 New York time each day.

### What the video shows on screen
- The settings in the panel (1 ATR stop, 2 ATR target, 10-minute exit, 17 parameters) produced, on the video's own screen: 77 trades, 40.3% win rate, profit factor 0.57, account down 98%. Study 3 found a 37% to 40% win rate for the same settings. The two agree.
- The 93% run has 21 parameters, 6 contracts on $10,000, and a cost of $0.80 a contract instead of $2.50. Its results panel shows an average win of $798 and an average loss of $5,021.
- Its trade list shows entries at 9:59:55 and most exits within seconds. Eight trades with stop and target prices visible give, against the lab's own 1-minute data: target 0.30 ATR and stop 2.29 ATR on average, with Wilder's 14-bar ATR at the 9:58 bar. One losing trade closed 8 minutes after entry.
- The on-screen assistant had just offered to optimise the stop, target and time exit. The video does not say this was done.
- Check of the entry rule: of 23 trades read off the screen, the lab's rule takes the same side on 22 and no trade on 1.

### The rule tested
- Range: high and low of the 1-minute bars from 9:30 to 9:44.
- Signal: the last quote at or before 9:59:55. Bid above the range high: buy. Bid below the range low: sell. Otherwise no trade.
- Entry: the first quote after 9:59:55.
- ATR: Wilder's 14-bar average true range on 1-minute bars, read at the 9:58 bar.
- Target 0.3 ATR, stop 2.3 ATR, both measured from the entry price. Time exit 8 minutes after entry.
- No volume or ATR regime filter: neither can be reproduced here. The video's run took 296 trades; this rule will take more.
- A day is skipped if fewer than 12 of the 15 range bars exist, if there is no quote in the 10 seconds before 9:59:55, or if there is no quote in the 30 seconds before the time exit.

### Three ways of filling the same trades
- A, the video's way: every fill at the mid price with no spread. The target fills the moment the mid price touches it. Cost 0.0004% a round trip ($0.80 a contract each way).
- B, realistic futures: market orders (entry, stop, time exit) fill a quarter point worse than mid. The target is a resting order and fills only when the mid price is a quarter point beyond it. Cost 0.001% a round trip.
- C, the index as quoted: buy at the ask, sell at the bid, target and stop judged on the side being sold or bought back. No commission. This is closest to an FTMO-style account.

### Pass (fill B, years before 2024, which the video's settings were never fitted to)
1. At least 150 trades.
2. Average above zero, with a t-stat of 2.58 or more.
3. Profit factor of 1.15 or more.
4. Average above zero when stop and time-exit fills are another half point worse.
5. A positive total in at least two of 2021, 2022 and 2023.

### Also reported, without changing the verdict
- Fills A and C, and all three from 2024 on, next to the video's 93.9% and 2.45.
- The same rule on 1-minute candles (entry at the 10:00 open, a bar that touches both levels counted as a loss), on the same days. This is the tick-against-candle comparison.
- Win rate needed to break even at this stop and target, for reference: a target of 0.3 and a stop of 2.3 wins about 88% of the time with no edge at all.

### What a result means
- PASS: a forward watch on new tick data and an account-fit study. One loss here is about eight wins, so sizing against prop-firm daily limits decides whether it is usable at all. It is not a reason to trade or to buy a challenge.
- FAIL: rejected. Not re-run with other stops, targets or times on this data.
- This study runs once.

## Intraday study 6: Coil Reclaim, a first-hour breakout with a pullback entry (written November 22, 2026, before this rule was run on any lab data)
One rule from one outside source, at its default settings. Code: `lab/intraday/coil.py`. Data: the full-session 1-minute files in `lab/data_1m/` and the lab's 1-hour files for the same three markets.

### Where the rule comes from
- A public GitHub repo, `Allencake/coil-reclaim-indicator` (MIT licence), sent by Jeff on November 22, 2026. It holds a TradingView indicator in Pine Script and a prompt for an AI agent. It was created that same day by an anonymous account.
- The repo gives no backtest, win rate or profit figure, and says so. It credits the rules to "a publicly shared idea" without naming it. Its sample alert is a Bitcoin perpetual on 15-minute bars.
- The indicator has about 35 settings. This study uses the defaults and changes none of them.

### Why this is run although the opening range idea is closed
- Study 4 closed the opening range idea on these files: no further versions, groups or filters.
- This is a different rule from a different source. Its range is any 3 to 20 bar pause, not the first minutes after 9:30. It takes its direction from the daily and 4-hour candles, enters only after a pullback, and uses a stop, a part exit and a target.
- It is still a first-hour breakout on the same three markets and the same files, so it is the same family. Jeff was told this, and that the family had failed four studies, and asked for the test.

### What has been seen
- Studies 1 to 4 ran on these files. None computed this rule or any part of it.
- Before these rules were written, the session looked at file coverage only: the 1-minute files run from 8:00 to 16:14 New York time, and the 1-hour files end on November 20, 2026 at 05:00 UTC.

### The rule (the indicator's defaults)
Times are New York time. Chart bars are 5-minute bars built from the 1-minute files. Every decision is made at the close of a 5-minute bar.
- Direction, fixed at the close of the 9:30 bar for the day:
  - Two candles: the last finished daily candle and the 4-hour candle from 5:00 to 9:00. Both up: buy only. Both down: sell only.
  - If they disagree: price within a quarter of the daily ATR of an unbroken daily ceiling means sell only; near a daily floor means buy only; otherwise follow the weekly swing direction (daily if the weekly is not yet defined); otherwise follow the daily candle.
- Levels: a ceiling is an up candle followed by a down candle, drawn at the higher of the two bodies. A floor is the mirror image. A level is broken when a candle of its own timeframe closes beyond it. The two most recent unbroken ceilings and floors are kept on the daily, 4-hour and 1-hour timeframes.
- Blocked for the day: during the window, if the direction is buy and price is at a daily ceiling (or sell at a daily floor).
- Clean zone: a run of at least 3 same-colour 5-minute bars covering at least 1.5 ATR, ended by two opposite bars. The 8 most recent are kept. A zone is dropped when a new 4-hour or 1-hour level forms inside it.
- Wait for a pullback: if the 5:00 to 9:00 candle already ran in the trade direction (body at least 60% of its range, range at least one 4-hour ATR), the range must sit at least 38.2% back into that candle.
- Trigger, only on bars that open from 9:30 to 10:25:
  - A range of 3 to 20 earlier bars, measured on candle bodies, with at least 2 bars against the direction and a height of 0.5 to 4 ATR.
  - A breakout bar in the direction that closes beyond the range, with a body of at least half its own range and a range of no more than half the range height. Its far end must lie in a clean zone.
  - A stop order at the breakout bar's high (low for a sell). The protective stop is the other end of that bar.
  - The order fills only after a pullback bar: a wick of at least 0.1 ATR and 20% of that bar's range. It is cancelled if price reaches it with no pullback first, if a bar closes back inside the range, or after 6 bars.
- Exit: at 1R close half and move the stop to the entry price. The stop also moves to entry if a level is touched before 1R. The rest is held to the nearest unbroken level beyond 1R, capped at 3R. Close everything if the trade is at least 1.5R ahead after 3 straight bars in its direction, or 240 minutes after entry. A bar that reaches the stop is a stop, whatever else it reached.
- At most 2 trades a day for each market, one at a time.

### Where the lab's version differs from the indicator on a TradingView chart
These were fixed before any result was computed. Each is forced by the data.
- New York session only. The lab has no 1-minute bars for the Asia or London hours.
- 5-minute bars only. On 15-minute bars the files hold too little of the morning before 9:30.
- Markets: Nasdaq 100, S&P 500 and Dow. The repo's sample is Bitcoin, which the lab does not hold below 1-hour bars.
- The 5-minute ATR (Wilder, 14 bars) restarts each day at 8:00, so the overnight gap does not inflate it. The range may only use bars from the same day.
- Clean zones can only form from bars between 8:00 and 16:14, because that is all the files hold. On a 24-hour chart there would be more zones, so the lab's version takes fewer trades than the indicator would.
- Daily candles run from 17:00 to 17:00 and 4-hour candles start at 17:00, 21:00, 1:00, 5:00, 9:00 and 13:00. A broker with another day boundary would give other candles.
- The first trades are on June 1, 2021, to let the daily and weekly measures fill in. The last possible day is November 19, 2026, where the 1-hour files end.
- A day is skipped for a market if fewer than 135 of the 150 one-minute bars from 8:00 to 10:29 exist, if any 5-minute bar in that stretch is missing, or if the 5:00 to 9:00 candle is incomplete. A trade still open when the day's bars end is closed at the last price, and such trades are counted in the report.

### Two ways of filling the same signals
- A, the indicator's own bookkeeping. A bar that both forms the pullback wick and touches the order counts as filled at the order price. On the fill bar, the stop counts only if the bar closes beyond it. This is what the chart labels would show.
- B, as it could be traded. The verdict is on B.
  - If the pullback wick and the touch come in the same bar, nobody can know it is a pullback bar until it closes. So the entry is at that bar's close, if the close is at or beyond the order price. If it is not, the order stays live as a resting stop order.
  - A resting order fills at the order price, or at the bar's open if that is worse. Inside the fill bar the 1-minute bars decide the stop: stopped if the fill minute closes beyond the stop, or if any later minute trades through it.
  - Everything after the fill bar is the same as A.
- Cost for both: 0.005% of price per round trip, charged once per trade whatever the part exits. The double-cost check uses 0.01%.

### Counting
- Results are in R: profit or loss divided by the distance from entry to the first stop.
- The three markets move together, so a day counts once: each market's trades for the day are added up, and the day's result is the average across the markets that traded. All statistics are on those daily numbers unless stated.
- Period: June 1, 2021 to November 19, 2026, as one test. The rule has no fitted period to keep apart, and it is run once.

### Pass, on fill B (all must hold)
1. At least 150 traded days.
2. Average above zero, with a t-stat of 2.58 or more.
3. Profit factor of 1.15 or more.
4. Average above zero at double cost.
5. Average above zero on at least two of the three markets taken alone.
6. A positive total in at least four of the six calendar years 2021 to 2026.
7. Long trades alone and short trades alone each have an average above zero, counting every trade equally.

### Also reported, without changing the verdict
- Fill A, next to B.
- Win rate, trades per market, how trades ended (stop, break-even, target, too fast, time), and how many orders were cancelled and why.
- A dry run of the same code on made-up prices with no cost. Made-up prices have no edge, so B should average about zero there. If A does not, the gap is how much the indicator's own bookkeeping flatters it.

### What a result means
- PASS: a forward watch on new 1-minute data, and the prop-rules calculator before any challenge. It is not a reason to trade or to buy a challenge.
- FAIL: the rule is rejected. It is not re-run with other settings, sessions, timeframes or filters on these files.
- Fewer than 150 traded days is a FAIL marked "too few trades": the rule was not shown to work, and loosening it to get more trades would be tuning.
- Testing it on the market it was written for (Bitcoin, 15-minute bars) would be a new study with new data and its own count.
- This study runs once.

## Study 7: the "7H Profile · Fractal Model" script on 1-hour bars (written November 23, 2026, before this rule was run on any lab data)
One rule from one outside source, at its default settings, on the lab's fifteen markets. Code: `lab/intraday/fractal7h.py`. Data: the lab's 1-hour files.

### Where the rule comes from
- An anonymous paste, pastebin.com/9AMMivPh, sent by Jeff on November 23, 2026. It is a TradingView indicator in Pine Script, 1,155 lines, titled "7H Profile · Fractal Model Pro". It was posted on November 22, 2026 by a user called "ajiim" with no author, licence or credits in the code. Where it came from before that is unknown.
- It gives no backtest. Its on-chart panel counts wins and losses for the few setups on screen, which is not evidence.
- It has about 90 settings, most of them drawing options. This study uses the defaults and changes none.
- The script says it works on charts of 1 hour or lower and recommends 15, 5 or 3 minutes. The lab holds 24-hour data on 1-hour bars only, so this is the script's slowest allowed chart, not its recommended one. On 1-hour bars the script picks its "method A" by itself.

### What has been seen
- These 1-hour files have been used for the whole screen track. None of that computed this rule. The built-in `sweep` trigger is a simpler relative and confirmed nothing.
- Before these rules were written, the session read the script in full and checked file coverage in New York time, by market and by season: every market has the hours from 1:00 to 11:00 on at least 99% of weekdays, summer and winter. No result of any kind was computed.

### The rule (the script's defaults)
Times are New York time. Every decision is made at the close of a 1-hour bar.
- The day starts at 18:00 and is cut into blocks of 7 hours: 18:00 to 1:00 (Asia), 1:00 to 8:00 (London), 8:00 to 15:00 (New York), and the rest to 18:00. A gap of 7 hours or more in the bars also starts a new day.
- Daily direction, set when a day ends:
  - A swing low is a day whose low is below the day before and not above the day after. A swing high is the mirror. One of each is kept as the "relevant" swing. A newer swing replaces it if it is more extreme, or if it stands at least half a daily ATR (14 days) away and the pullback to it was no more than 50% of the move since.
  - A day that dips below the relevant swing low and closes back above it turns the direction up, and that day's low becomes the new relevant low. The mirror turns it down.
  - A day that closes below the relevant swing low turns the direction down. A close above the relevant swing high turns it up.
  - No trading for a day if the day before left a wick against the direction of more than 40% of its range.
  - No trading for the rest of a day once a bar closes beyond the midpoint between the previous day's close and the relevant swing on the other side.
- The 7-hour profile, which must agree with the daily direction:
  - Asia or London: the block dips below the previous block's low and closes back above it (up), or the mirror (down).
  - New York: a bar in the New York block closes back above the low of the Asia and London blocks after the block has dipped below it, on an up bar (up), or the mirror (down). Only if no earlier profile formed that day.
  - The profile is dead once price trades beyond its extreme. An Asia or London profile is also dead once price, in the New York block, trades beyond the midpoint between its extreme and the close of its block (for an Asia profile, the close of the London block).
- Entry, from 1:00 to 11:59 only, one a day for each market, at least 4 bars after the last one:
  - A swing low on 1-hour bars is a bar with a low below the 3 bars on each side.
  - A sweep: a bar trades below the latest swing low not yet used. The lowest low from there on is the sweep low. It is dropped after 20 bars.
  - The trigger: an up bar closes above the open of the most recent run of down bars, as it stood at the sweep low.
  - Buy if the daily direction is up and an up profile is alive. Selling is the mirror in every part.
- Stop at the sweep low (the bar's own low if that is not below the close). Target at twice the risk. Everything is closed at the open of the 15:00 bar.
- A bar that opens beyond the stop or target is closed at its open. A bar that reaches both stop and target counts as a stop.

### Where the lab's version differs from the script on a TradingView chart
Fixed before any result was computed.
- 1-hour bars, for the reason above. A sweep followed by a trigger within 20 bars means within 20 hours here and within 5 hours on a 15-minute chart.
- Entry at the open of the bar after the trigger, as everywhere else in the lab. The script books the trigger bar's close. The stop and target stay where the script put them, and R is measured against the risk the script set.
- A tie between two equal lows or highs does not make a swing. TradingView's own tie rule is not documented, and ties are rare.
- Cost as in the rest of the lab: the market's fee on entry and exit, and 0.02% slippage on a stop. The double-cost check doubles both.
- Gold is read from April 21, 2021, like the other markets, although its file starts earlier.

### Counting
- Results are in R, after costs.
- One number per day: the average across the markets that traded that day. All statistics are on those daily numbers unless stated.
- Period: trades entered from June 1, 2021 to April 20, 2026, as one test. Later bars are the lab's quarantine and are not touched.

### Pass (all must hold)
1. At least 150 traded days.
2. Average above zero, with a t-stat of 2.58 or more.
3. Profit factor of 1.15 or more.
4. Average above zero at double cost.
5. Average above zero on at least 8 of the 15 markets taken alone.
6. A positive total in at least four of the six calendar years 2021 to 2026.
7. Long trades alone and short trades alone each have an average above zero, counting every trade equally.

### Also reported, without changing the verdict
- The same figures before costs, so that a rule killed only by costs can be told from a rule with nothing in it.
- Trades by market group (crypto, forex, indices, gold and oil), by profile (Asia, London, New York), and how trades ended.
- A dry run of the same code on made-up prices with no cost, which should average about zero.

### What a result means
- PASS: one run on the quarantine bars, then the forward watch, then the prop-rules calculator. It is not a reason to trade or to buy a challenge.
- FAIL: the rule is rejected on 1-hour bars. It is not re-run here with other settings, hours or markets.
- A fail here says nothing certain about 15-minute or 5-minute charts. Testing those needs 24-hour data on those bars, which the lab does not hold, and would be a new study.
- This study runs once.

## Study 8: sweep, fair value gap, return to the gap, on 1-minute bars (written November 23, 2026, before this rule was run on any lab data)
One setup from one outside source, in 96 fixed scenarios, so that trying variations cannot turn into tuning. Code: `lab/intraday/sweep_fvg.py`. Data: `lab/data_1m/*_1m_full.csv.gz` and the 1-hour files.

### Where the rule comes from
- A post by @L2WTrades on X, x.com/L2WTrades/status/2124841683896406023, November 23, 2026, sent by Jeff the same day.
- The post's steps: mark a significant high or low on the 4-hour or daily chart; wait for price to trade through it; wait for a fair value gap to form after that; enter when price returns to the gap; stop on the far side of the gap; target the liquidity on the other side, at least 3R away. Trade 9:30 to 12:00 New York time and stop for the day at 12:00.
- It gives no backtest. The author says he makes over $100,000 a month and shows no record. His profile sells a paid community and carries a prop-firm affiliate code.
- The post does not say what makes a high "significant", when the sweep has to happen, which chart the gap is on, where in the gap to enter, or what the target is. Each scenario part below is one reading of one of those.

### Why this is run although sweep rules on 1-hour bars are a dead class
- The built-in `sweep` trigger (480 ideas), the `fair_value_gap` trigger (320 ideas) and study 7 all showed nothing on 1-hour bars.
- The post trades the New York morning on small charts. The lab has 1-minute bars for three index markets in exactly those hours, and none of the three earlier tests could use them. That is different information.
- Jeff approved the 96 scenarios on November 23, 2026, before any of this was computed.

### What has been seen
- The 1-minute files have been used by intraday studies 1 to 6, in both the years before 2024 and the years from 2024. None of that computed this rule.
- Before these rules were written, the session counted bars: every market has at least 27 of the 30 minutes from 9:00 to 9:29 and at least 140 of the 150 minutes from 9:30 to 11:59 on about 99% of days, summer and winter, and 15 hourly bars from 18:00 to 8:59 on about 99% of days. The 1-hour and 1-minute files agree on the high and low of every full hour they share.
- The code was checked on made-up prices only: against a plain bar-by-bar version of the same rule (0 mismatches in 6,250 trades), and in a dry run with no cost.
- The first dry run showed a mistake in a draft rule: an order was cancelled if its 2R or 3R target traded before the fill. With a stop as small as the gap, that target often sits where price already is, so nearly every order was cancelled. The cancel rule now applies only to the opposite-level target. This was fixed on made-up prices, before any lab data was read by the rule.
- No result of any kind was computed on lab data.

### The 96 scenarios
Every combination of six parts. Times are New York time. The high side is described; the low side is the mirror in every part.
- Level, fixed at 17:00 the day before:
  - `pdhl`: the previous trading day's high and low. A trading day runs from 17:00 to 17:00. If the previous day has fewer than 18 hourly bars, there is no level.
  - `swing4h`: the latest 4-hour swing high and low. 4-hour candles start at 17:00, 21:00, 1:00, 5:00, 9:00 and 13:00. A swing high is a candle whose high is above the highs of the 2 candles on each side. It counts only if no later candle up to 17:00 traded above it. The most recent one among the last 30 candles is used. If there is none, there is no level on that side.
- Sweep: the first bar since 18:00 the evening before that trades above the level, by any amount. A touch is not a sweep.
  - `window`: the sweep must come between 9:30 and 11:59. If price traded above the level before 9:30, there is no setup on that side that day.
  - `overnight`: the sweep may come at any time from 18:00 the evening before to 11:59.
- Gap chart: `m1`, 1-minute bars, or `m5`, 5-minute bars counted from 9:00.
  - A down gap is three bars in a row where the low of the first is above the high of the third. The gap is the space between those two prices.
  - It must be at least 0.25 times the average range of the bars before it on the same chart: up to 24 bars, counted from 9:00, at least 6. This is the same floor as the lab's `fair_value_gap` trigger, and it keeps out gaps of a tick or two.
  - The first of the three bars is the bar that holds the sweep, or a later one, and opens at 9:30 or later. The third bar ends by 11:58. A bar with a missing minute cannot be part of a gap.
  - Only the first such gap of the day on each side is used. If its order does not lead to a trade, that side is finished for the day.
- Entry: a sell order placed when the third bar closes. `edge`: at the bottom of the gap (the third bar's high). `mid`: at the middle of the gap.
- Stop: `gapstop`: at the top of the gap (the first bar's low). `sweepstop`: at the highest price since 18:00 the evening before, as it stands when the order is placed.
- Target: `2r` or `3r`: twice or three times the risk below the entry. `opp`: the level of the same kind on the other side (the previous day's low, or the latest 4-hour swing low). With `opp` there is no trade if that level does not exist, has already been touched since 18:00, or is closer than 3 times the risk.
- Names read `level.timing.chart.entry.stop.target`, for example `pdhl.window.m5.edge.gapstop.3r`.

### Fills and exits, the same for every scenario
- The order fills in the first minute, up to 11:59, whose high reaches the order price. It fills at the order price. Not filled by 12:00: cancelled.
- With the `opp` target only: if the target level trades before the fill, or in the fill minute, the order is cancelled.
- If the fill minute's high reaches the stop, the trade is stopped for a loss of 1R. A target cannot be hit in the fill minute.
- After that, minute by minute: a bar that opens beyond the stop or the target is closed at its open. A bar that reaches both counts as a stop. Anything still open is closed at the open of the 15:55 bar, or at the last price before it if that bar is missing.
- One trade per market per day: the first order to fill. If both sides fill in the same minute, the order placed first counts. If they were also placed in the same minute, the day is skipped.
- Cost: 0.005% of price per round trip, as in the other studies on these files. The double-cost check uses 0.01%. In R, the cost is that amount divided by the risk, so a small stop makes it large.
- A day is skipped for a market if it has fewer than 27 of the 30 minutes from 9:00 to 9:29, fewer than 140 of the 150 minutes from 9:30 to 11:59, or fewer than 13 hourly bars from 18:00 to 8:59.
- Minute bars before 9:00 are not used, because the files only have them in winter. Sweeps before 9:00 are read from the 1-hour bars.

### Markets and counting
- Nasdaq 100, S&P 500 and Dow, tested together.
- Results are in R: profit or loss divided by the distance from entry to stop, after costs.
- The three markets move together, so a day counts once: the day's result is the average of the markets that traded that day. All statistics are on those daily averages unless stated.

### Data split
- Screen years: June 1, 2021 to December 31, 2023.
- Confirm years: January 1, 2024 to November 19, 2026, where the 1-hour files end. A scenario sees these only if it passes the screen.

### Screen (all must hold)
1. At least 150 traded days.
2. Average above zero, with a t-stat of 1.65 or more.
3. Profit factor of 1.10 or more.
4. Average above zero on at least two of the three markets taken alone.
5. Average above zero at double cost.

### Confirm (one run per survivor; all must hold)
1. At least 150 traded days.
2. Average above zero, with a t-stat at or above the normal quantile at 1 - 0.05 / survivors, where survivors is counted as 5 if fewer than 5 pass the screen. So the bar is 2.33 or higher.
3. Profit factor of 1.15 or more.
4. Average above zero on at least two of the three markets taken alone.
5. Average above zero at double cost.
6. A positive total in at least two of the calendar years 2024, 2025 and 2026.
7. Long trades alone and short trades alone each have an average above zero, counting every trade equally.

### Also reported, without changing the verdict
- The family in the screen years: how many of the 96 scenarios have an average above zero, after costs and before costs, and the median average, profit factor and cost in R. A real edge shows up across most of the family, not in one scenario.
- For each scenario: the average before costs, the average cost in R, win rate, results by market and year, longs and shorts, and how trades ended.
- The dry run on made-up prices with no cost. With no edge in the prices, every scenario should average about zero.

### What a result means
- CONFIRMED: a forward watch on new 1-minute data, then the prop-rules calculator before any challenge. It is not a reason to trade or to buy a challenge.
- Everything else is rejected. No scenario is re-run with other numbers on these files, and no scenario is added to the family after the data has been seen.
- Fewer than 150 traded days is a reject marked "too few trades". The `window` scenarios need the level untouched all night, so some of them may end this way. That is not evidence for or against them, and loosening the rule to get more trades would be tuning.
- With `m1` gaps and `gapstop`, the risk is about the size of one minute's range. The files cannot show what happened inside a minute, and the fill rules count the unclear minutes against the trade. A reject there is a reject on 1-minute data, not proof about tick data.
- The study covers three index markets in the New York morning. It says nothing about forex, gold or crypto on small charts, which the lab cannot test.
- All 96 results are logged, including the ones that fail. This study runs once.

## Rules version 4: fixes from the audit (written November 23, 2026, before anything was run under it)
An audit on November 23, 2026 checked the lab against an outside backtesting library, planted known edges in shuffled prices, and had an independent reviewer read the code. The arithmetic held up. Four things in the rules made passing much harder than intended, and two checks were weak. This section replaces the parts named below. Everything else in this file stands. Jeff asked for the fixes and a re-run on November 23, 2026.

Version 3 results are kept as they were: `lab/screen/v3/` and `lab/results/v3/`. The version 3 code is commit 413dae0.

### 1. One cost table for every track
The 1-hour tracks charged about five to ten times what the intraday studies charged for the same index, and several times a prop firm's published commission. A no-edge idea started about 3 standard errors below zero on fifteen markets. From version 4 there is one table, in `lab/costs.py`.

| Market | Per side | Round trip at November 2026 prices |
|---|---|---|
| Nasdaq 100, S&P 500, Dow, DAX | 0.005% | Nasdaq 2.8 points, S&P 0.8, Dow 5.2 |
| EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD | 0.006% | EURUSD 1.3 pips |
| EURJPY, GBPJPY | 0.008% | GBPJPY 3.4 pips |
| Gold | 0.006% | 0.48 USD |
| Oil | 0.02% | 3.5 cents |
| Bitcoin | 0.065% | about 97 USD |
| Ether | 0.075% | about 2.90 USD |

- The cost is charged on entry and on exit. A stopped exit pays the per-side cost once more. The double-cost check doubles all of it.
- Position mode trades at the daily close, when spreads are wide, so each change of weight pays twice the per-side cost.
- Where the numbers come from: FTMO US publishes 5 USD per forex lot round trip and 0.0025% per side on expiring index, commodity and metal contracts; its rolling index and oil contracts carry no commission. FTMO publishes 0.0325% per side on crypto. FTMO publishes no typical spreads, so the spread part is an estimate from third-party listings. It is the weakest part of the table.
- Crypto is now dearer than before (0.03% and 0.04% per side under version 3). Everything else is cheaper.
- To correct a number, read the spread and commission off the trading platform. A changed table is a new rules version.
- Intraday studies from here on use this table too. Studies 1 to 8 ran at 0.005% per round trip, which is about half of it for an index. They all failed at the lower cost, so no verdict changes.
- A third-party page says FTMO US offers three US indices, gold, oil, Bitcoin and forex. The DAX and Ether may not be tradable there. They stay in the lab as markets, and this is noted where it matters.

### 2. Every market is read from April 21, 2021
- Gold's file starts in 2009. Under version 3 that made gold 47% of the screen sample for six-market ideas, and 13 of the main track's 16 test years were gold alone.
- From version 4 every track drops bars before April 21, 2021, for gold as for the rest. The main track then has three test years (the blocks starting April 2023, 2024 and 2025).
- Everything from April 21, 2026 on is one quarantine block, including later years.

### 3. Every screened idea runs on all fifteen markets
- Version 3 did this only for triggers registered after November 20, 2026. From version 4 it holds for the whole catalogue.
- "Profitable in at least half of the markets" counts the markets that traded in the window. A market that is closed whenever the idea fires is left out, as in the forward watch.

### 4. Checks repaired
- Position mode, "beats 95% of time-shifted copies": the old copies wrapped weights from the end of a year to its start, so they had already seen the days they were applied to. On no-edge prices trend ideas passed 0% to 3% of the time and contrarian ideas up to 97%. The copies now use weights from 20 or more days earlier, and the real run is scored the same way. Measured on 60 no-edge datasets: 3% to 15% pass, rising with the lookback, the same for trend and contrarian. It should be 5%. The check is now a little easy for slow ideas, which the other checks cover.
- Position mode Sharpe is annualised with the idea's own number of rows a year, not 365.
- Look-ahead checks (`check_trigger.py`, `check_idea.py`, `check_screen.py`): the old ones cut the data at two points and missed a one-bar peek most of the time (17 of 40 and 4 of 40 in the audit). They now also cut right after 20 to 40 bars on which the signal fires. Test files that peek one bar ahead, fire rarely, or use a centred window were caught on every market. All 60 registered triggers, the built-in parts and the eight ideas pass.
- Signals are reduced to -1, 0 or +1 before they are used.
- `lab.py --permtest NAME` works only for an idea that has already been tested, so it cannot give a free look.
- The quarantine block is read once per idea whatever the version: `quarantine_used` is now enforced.
- `screen.py --selftest` draws a sample of the whole catalogue and uses all fifteen markets.

### 5. What the code has always done, now written down
- A gap through the target fills at the target price, not at the better open.
- An opposite signal closes the trade at that bar's close and opens the other way at the next open.
- The six-bar cooldown counts from every signal, including one that was ignored because a trade was open.
- A trade is counted in the window in which it was entered, even if it exits later.
- The random-entry baseline has no cooldown and no opposite-signal exit. On no-edge prices the check passes 2% to 3% of the time, not 5%. It is slightly strict.
- The t-stat treats trades in different markets as independent. Markets that move together make it slightly lenient.

### 6. The bar does not change
- Screen and confirm thresholds are as before. The survivor bar carries on from the 155 ideas sent to confirm under versions 1 to 3, so the first version 4 survivor needs a t-stat of 3.41 and the bar only rises.
- The main track's attempt counter stays at 104. A re-run of an idea tested under version 3 is judged at the bar for attempt 104 and is not a new attempt.
- What the audit found about power still holds: with about 300 trades in the two confirm years, a true profit factor near 1.25 is not caught, and one near 1.45 is caught about half the time. Two unseen years cannot show a small edge. The fixes are more history or a longer forward watch, not a lower bar.

### 7. The re-run
- Main track: the eight ideas tested under version 3 are run once more. The journal marks each "version 4 re-run".
- Screen track: all 17,200 catalogue ideas are screened again into a new log, `lab/screen/log.csv`. A survivor gets its one confirm run.
- 155 ideas had their confirm years read under version 3. If one of them survives the version 4 screen, its confirm run is not a first look. The journal and its confirm file say so.
- The screen years were seen under version 3 by every idea. That is what a screen is for: it only picks who goes to confirm.
- Forward watch: candidates and near misses from version 4 are added. The 20 ideas already watched stay. No forward trade had been counted before this version, so all forward results use the version 4 costs.
- The new-market test and the intraday studies ran once under their own rules and are not re-run.

### What a version 4 result means
- A CANDIDATE is worth watching on new data and nothing more, as before.
- A REJECT now says "not shown to work at roughly real costs", which is a stronger statement than under version 3.
- The cost table is an estimate. A result that depends on it being exactly right is not a result.

## Study 9: the pull to the midnight open (written November 23, 2026, before this rule was run on any lab data)
One claim from one outside source, tested as a claim first and as a trade second. Code: `lab/intraday/midnight_open.py`. Data: `lab/data_1m/*_1m_full.csv.gz` and the 1-hour files. Costs from `costs.py` (rules version 4).

### Where the claim comes from
- A post by @RHerman on X, x.com/rherman/status/2124971266839076991, November 23, 2026, sent by Jeff the same day.
- The claim: on Nasdaq futures, when regular hours open below the midnight open but above the previous day's close, price gets back to the midnight open in 82.5% of sessions. "Almost 300 sessions", 2015 to 2025, the author's own study, not published.
- The post says this is a filter and not an entry signal. It gives no stop, no target and no distances. Its profile sells TradingView indicators.
- The post says "one specific configuration", so other configurations were looked at and this one was picked.

### Why a touch rate is not enough
- How often price reaches a level depends mostly on how near the level is. A market with no pull at all reaches a level 82.5% of the time when it sits about 0.22 of a typical session move away.
- So the study asks a second question the post does not: is the midnight open reached sooner than a made-up level the same distance on the other side of the open? With no pull that is a coin flip.

### What has been seen
- The 1-minute files were used by intraday studies 1 to 8. None of them computed this.
- Before these rules were written, the session counted bars only: of 1,444 days in each index file, about 1,393 have at least 370 of the 390 regular-hours minutes, 1,440 have a 9:30 bar and 1,443 have a midnight hourly bar. No setup was counted and no price was compared.
- The code ran on made-up prices only: 400 days matched a plain second calculation with 0 mismatches. Across 24 made-up markets with no pull, the setup came up on 11% of days, the level was touched on 64% of them, and it was reached before the phantom level on 50.2% of decided days.
- A draft counted a minute that reached both levels as a loss for the claim. That is right for a trade and unfair to the claim, so such a minute now decides nothing in the first-touch count. Changed on made-up prices, before any lab data was read.

### Definitions (New York time)
- Midnight open: the open of the 1-hour bar that starts at 00:00.
- Previous close: the close of the last 1-minute bar from 15:45 to 15:59 on the previous day that has bars.
- Open: the open of the 9:30 one-minute bar.
- The post's setup: previous close below the open, and the open below the midnight open.
- Distance: the midnight open minus the open. The phantom level is the open minus the same distance.
- A day needs a 9:30 bar, at least 370 of the 390 minutes from 9:30 to 15:59, a midnight bar and a previous close. Days run from April 22, 2021 to November 19, 2026.
- There is no screen and confirm split. About 150 setup days are expected and that is too few to cut in two.

### What is measured, on Nasdaq 100
1. Touch rate: the share of setup days on which a bar from 9:30 to 15:59 reaches the midnight open. Set beside the post's 82.5%.
2. First touch: on each setup day, which is reached first, the midnight open or the phantom level. A minute that reaches both, and a day that reaches neither, decide nothing.
3. The trade: buy at the 9:30 open, target the midnight open, stop at the phantom level, so risk and reward are equal. Taken only when the distance is at least 0.04% of price, so that costs are at most a quarter of the risk. A bar that reaches both counts as a stop. A bar that opens beyond the stop or target is closed at its open. Anything still open is closed at the open of the 15:55 bar. Costs: 0.005% of price per side, and once more on a stopped exit. Results in R.

### Verdict (all must hold for SUPPORTED)
1. At least 100 setup days.
2. The midnight open is reached first on more than half of the decided days, with a one-sided binomial p of 0.05 or less.
3. The trade's average is above zero after costs, with a t-stat of 1.65 or more.
4. The trade's average is above zero at double cost.

### Also reported, without changing the verdict
- The same three measures on three other groups of days: open below the midnight open with no gap up; the mirror setup (previous close above the open, open above the midnight open, with everything turned upside down); and open above the midnight open with no gap down. If the setup does no better than "open below the midnight open" alone, the gap adds nothing.
- The setup days split into thirds by distance.
- S&P 500 and Dow. The post is about the Nasdaq, and the three move together, so these are not extra evidence.

### What a result means
- SUPPORTED means the pull showed up in about 150 days of one market, with no unseen data behind it. It earns a forward watch on new 1-minute data. It is not a reason to trade.
- NOT SUPPORTED means the pull did not show on this data. With about 150 days the study can tell 50% from about 60%, not 50% from 55%.
- The lab's data starts in 2021 and is an index price, not the futures contract. The post covers 2015 to 2025. A different touch rate here does not show the post's count is wrong.
- This study runs once. No other distance floor, target or session is tried on these files afterwards.

## Study 10: thirteen claims from one account (written November 23, 2026, before this code was run on any lab data)
Jeff asked for a scan of the whole @RHerman account on X and a test of what can be tested. Code: `lab/intraday/herman_claims.py`. Data: the 1-hour files and `lab/data_1m/*_1m_full.csv.gz`. Costs from `costs.py` (rules version 4).

### What the scan found
- About 1,400 of the account's own posts were read as headlines, back to August 2025. 565 carry a percentage. 29 were opened in full.
- Roughly half the percentage posts are readings from the author's paid indicators ("74% SHORTS today"). The rule behind the number is not published, so they cannot be tested.
- Most of the rest are rates for a price level being reached or left alone, from the author's own unpublished studies of futures from 2015. Since October 2026 these posts add a "distance alone predicts" rate and say "a frequency, not a trade signal. No entries, stops or costs modelled".
- A few are strategy backtests of three weeks to one year. The author calls several of them overfitted or says they fail on a longer chart. One says a plain opening range breakout is break-even (profit factor 1.03 on 2,629 trades), which matches the lab's own opening range studies.
- The rest is arithmetic about win rates and losing streaks. It is correct and it is not a trading rule.
- Not tested, and why: indicator readings (rule not published); posts whose setup uses an unnamed "08:00 overnight filter"; volume profile and VWAP posts (no volume data); news-minute posts (no 8:30 minute data in summer); seasonal posts (5 years is too few); the Russell (no data); a Bollinger band rule on 3 weeks (needs minute bars before 9:00); the midnight open (study 9); the 11:00 candle (the lab's screen already holds inside-bar breakouts).

### What has been seen
- The minute and hourly files were used by studies 1 to 9 and the screen. None of them computed any of the thirteen claims.
- Before these rules were written, the session counted bars per hour of the day in four hourly files and the first and last minute of each day in one minute file. No setup was counted and no price was compared.
- The code ran on made-up prices only. A mixed path (hourly bars before the minute bars start) was compared with a pure minute path on 10,324 setups: 0 mismatches, 609 left undecided by an hourly bar. Over 12 to 24 made-up markets every claim came out near a coin flip (48% to 53% for the claim's side) with trade averages near zero.
- A draft counted an hourly bar that reaches both sides as a loss. On made-up prices that made a no-edge rule lose 0.03R to 0.18R. Such a bar now counts as no trade. For the two claims that only have hourly bars the trade has no target, so the order inside a bar does not matter. Changed on made-up prices, before any lab data was read.

### The one test used for every level claim
- At the check time the price is P and the claim names a level L. The phantom level is the same distance on the other side of P.
- Level reached: the share of setup events where a bar in the window reaches L. Set beside the post's rate.
- First touch: which is reached first, L or the phantom level. A claim that L is taken points to L. A claim that L survives points to the phantom level. A bar that reaches both, and a window that reaches neither, decide nothing. With no edge this is a coin flip.
- The trade: enter at P on the claim's side, target and stop at the two levels, so risk and reward are equal. A bar that opens beyond a level is closed at its open. Anything still open is closed at the last close of the window. Taken only when the distance is at least 0.04% of price. An hourly bar that reaches both sides counts as no trade.
- Claims 5 and 12 only have hourly bars. Their trade is: enter away from the level, stop at the level, no target, out at the last close of the window.
- Costs: the per-side cost in `costs.py`, twice, and once more on a stopped exit. Results in R (the distance to the level).
- Minute bars are used from the first minute bar of the day (8:00 in winter, 9:00 in summer) to 15:59. Hourly bars are used before that and for the 16:00 hour.

### Definitions (New York time)
- Trading day: 18:00 the evening before to 17:00. A day needs at least 20 hourly bars, 5 of the 6 London bars and 6 of the 8 Asia bars. Claims that use minute bars need a 9:30 bar and at least 370 of the 390 minutes from 9:30 to 15:59. Days run from May 3, 2021 to November 19, 2026.
- Asia: 18:00 to 01:59. London: 02:00 to 07:59. Overnight: both. New York session: 08:00 to 15:59. The posts do not give the Asia hours; these are the lab's.
- Yesterday's high, low, open and range: from the previous trading day. Daily open: the 18:00 open. Midnight open: the open of the 00:00 hourly bar. 9:30 open: the open of the 9:30 minute bar.
- "Sweeps": trades beyond. "Hour N" is the hourly candle that starts at N:00.

### The thirteen claims
1. `c01_sweep_reclaim_0800`, Nasdaq. The 8:00 candle trades below the 7:00 low, not above the 7:00 high, and closes above the 7:00 low. Level: the 8:00 high. Check time 9:00, window to 9:59. Claim: taken (post: 85.9%).
2. `c02_hour_sweep_reclaim`, Nasdaq. An hourly candle from 9:00 to 14:00 trades below the prior candle's low (not above its high) and closes back above that low. Level: the candle's high. Window: the next hour. Claim: taken. The same upside down for a swept high (post: 62.2% and 58.6%).
3. `c03_hour_sweep_continue`, Nasdaq. Same candles, but the close is beyond the swept level. Level: the candle's own low (high). Claim: taken again in the next hour (post: 65.5% and 69.5%).
4. `c04_wide_breakout_holds`, Nasdaq. An hourly candle from 9:00 to 14:00 trades above the prior high and closes above it, and its range is more than 1.3 times the median range of that hour on the previous 20 days. Level: the candle's low. Window: the next hour. Claim: survives. The same upside down (post: taken 12.2% and 14.2%).
5. `c05_friday_last_hour`, Nasdaq, Fridays. Level: the 15:00 candle's high. Window: the 16:00 hourly candle. Left out when the 16:00 open is within 0.10 of the median range of the last 24 hourly candles of the level, or beyond it. Claim: survives (post: 84.9%).
6. `c06_red_morning`, Nasdaq. The 11:59 close is below the 9:30 open. Level: the high from 9:30 to 11:59. Check time 13:30, window to 15:59. Claim: survives (post: 85.5%).
7. `c07_asia_low_taken_below_opens`, Nasdaq. London traded below the Asia low, and the 9:30 open is below the midnight open and below the 18:00 open. Level: the Asia high. Check time 9:30, window to 15:59. Claim: survives (post: 74.4%).
8. `c08_dow_expansion_below_pdl`, Dow. London took an Asia side and its last close is beyond that side, and the 9:30 open is below yesterday's low. Level: the overnight high. Check time 9:30. Claim: survives (post: 83.3%).
9. `c09_quiet_london_above_pdh`, Nasdaq. London's range is under 0.7 times the median of the previous 20 London ranges, and the 9:30 open is above yesterday's high. Level: yesterday's New York session low. Check time 9:30. Claim: survives (post: 96.8%).
10. `c10_prior_low_only_bearish_london`, Nasdaq. Yesterday traded below the low of the day before and not above its high, and London closed below its open. Level: the overnight low. Check time 8:00, window to 15:59. Claim: taken (post: 88.8%).
11. `c11_wide_day_untouched`, Nasdaq. Yesterday's range is more than 1.3 times the median range of the 24 days before it, and the overnight session stayed inside yesterday's high and low. Level: the overnight high. Check time 8:00. Claim: taken (post: 86.6%).
12. `c12_gold_below_two_opens`, gold. The 8:00 open is below yesterday's open and below the midnight open, each by more than 0.25 of the median range of the previous 24 days. Level: the overnight high. Window 8:00 to 16:59. Claim: survives (post: 86.8%).
13. `c13_weekday_direction`, Nasdaq. Buy the 9:30 open on Monday, Tuesday and Friday, sell it on Wednesday and Thursday, out at the 15:59 close. The post gives a 1-year backtest and no stop, so none is used. Measured in percent of price after two cost sides.
- Events that share the claim's level but not its setup are reported next to each claim as "other days".

### Verdict, per claim
- First touch supports the claim: the claim's side comes first on more than half of decided events, with a one-sided binomial p of 0.05 / 13 = 0.0038 or less.
- The trade passes: at least 50 trades, average above zero after costs, t-stat of 2.67 or more (5% shared over 13 tests), and average above zero at double cost.
- There is no screen and confirm split. Most claims have 60 to 200 events.

### What a result means
- A trade that passes showed up once on data the claim's author may also have seen (2021 to 2026 is inside the posts' 2015 to 2026). It earns a forward watch on new data. It is not a reason to trade.
- No pass means the lab's translation of the claim made no money here. The posts themselves say they are not trade signals.
- The lab's prices are index and spot prices from 2021, not futures from 2015, and the Asia hours and the "recent median" windows are the lab's guesses. A different rate here does not show a post's count is wrong.
- This study runs once. No other target, stop, window or session definition is tried on these files afterwards.

## Study 11: the 1-hour and 15-minute "CC" setups, on 1-minute bars (written November 24, 2026, before this rule was run on any lab data)
One post, two written checklists, 8 fixed scenarios. Code: `lab/intraday/strat_cc.py`. Data: `lab/data_1m/*_1m_full.csv.gz`, and the 7:00 and 8:00 candles from the 1-hour files. Costs from `costs.py` (rules version 4).

### Where the rule comes from
- A post by @tradermike1234 on X, x.com/tradermike1234/status/2125172071374237862, November 24, 2026, sent by Jeff the same day. The rules are in two images.
- The post calls it "hands down the highest win rate setup in the trading industry". It gives no win rate, trade log or backtest. The author's profile says "1:1 risk reward is king".
- 1-hour model, short side (the post says to flip it for longs): (1) a 1-hour candle closes below the prior candle's low, and its own low is the target as long as the next candle does not take it at once; (2) a 15-minute candle takes out the prior candle's high and closes lower; (3) on the 1-minute chart, a fair value gap and a close below a swing low; (4) enter on that close, target the 1-hour low, stop above the entry "with ample room, set for a true 1:1".
- 15-minute model: (1) a 15-minute candle closes below the prior low, or takes the prior high first and then closes below the prior low; its low is the target; (2) a 5-minute candle takes out the prior candle's high and closes lower; (3) best when that comes with 10 minutes left in the 15-minute candle (for the 1-hour model: within 30 minutes); (4) if the trade is 1 to 1 right now with the stop at or above the 5-minute high, enter at market; if not, wait for a pullback up that makes it 1 to 1; if the low goes first, skip it.
- The post does not say which hours to trade, how long an order waits, how small a gap can be, what "strong close" or "ample room" mean beyond the lines above, or what to do at the end of the day.

### Why this is run although sweep and gap rules are a dead class on these files
- Study 8 (sweep of a day-level high or low, a gap, a return to the gap, targets of 2R or more) rejected all 96 scenarios on these files and closed that class.
- This rule shares two pieces with it: a candle that pokes above a high and closes back, and a 1-minute gap. The trade is different. The direction comes from a larger candle that just closed beyond the prior low, the target is that candle's low, and the stop is the same distance away. Nothing in studies 6 to 8 tested a continuation trade at 1 to 1.
- Jeff approved the study on November 24, 2026, before any of it was computed. This is the last study of this family on these files whatever it shows.

### What has been seen
- The minute and hourly files were used by studies 1 to 10 and the screen. None of them computed this rule.
- Study 10, claim 3, is this rule's first step on the Nasdaq with no entry rule: a 1-hour candle closes beyond the prior low (high), and the next hour is said to take that low (high). 3,535 events. The level was reached on 73.8% of them. Against a phantom level the same distance the other way it came first on 50.6% of decided events (p 0.256), and the equal-risk trade from the close made +0.022R before costs and -0.098R after. So the first step alone is a coin flip here. What is new in study 11 is the entry: waiting for a small candle to poke up and fail before selling.
- Before these rules were written, the session counted bars in the three minute files and the three hourly files. On June 1, 2021 to November 19, 2026, 1,359 to 1,361 days per market have at least 27 of the 30 minutes from 9:00 to 9:29 and at least 370 of the 385 minutes from 9:30 to 15:54. On those days 99.8% to 99.9% of 5-minute candles, 99.6% to 99.8% of 15-minute candles and 98.4% to 99.3% of 1-hour candles have every minute. The 7:00 and 8:00 hourly bars are there on 99.9% or more of those days. No price was read or compared.
- The code ran on made-up prices only:
  - Six hand-built days with answers worked out on paper: all right. One paper answer was a minute off and was corrected; the code did not change.
  - Against a plain minute-by-minute version of the same rule: 0 mismatches in 1,543 trades (400 days, both sides, 8 scenarios).
  - Look-ahead: 221 trades were re-run with every price after the fill minute changed. No fill moved.
  - A draft applied the small-trade floor on the short side only, because the long side runs on prices turned upside down. Found reading the code, fixed before any run.
- With no edge in the prices and no cost, each scenario won 48% to 50% of its trades and averaged between -0.004R and -0.040R (three made-up markets, 775 to 4,608 trades each). The small minus comes from the fill rules, which count unclear minutes against the trade.
- No result of any kind was computed on lab data.

### Candle words (New York time)
- Candles are built from the minute bars, counted from 9:00: 1-hour candles start at 9:00, 10:00 and so on; 15-minute and 5-minute candles the same way. A candle with a missing minute is not used for anything. The 7:00 and 8:00 candles come from the 1-hour files.
- "Takes out the high" means trades above it by any amount. Equal is not above.
- The short side is described. The long side is the mirror in every part.

### The 8 scenarios
1-hour model, four scenarios `h1.<timing>.<stop>`:
- Setup candle: a 1-hour candle whose low is below the prior candle's low, whose high is not above the prior candle's high, and whose close is below the prior candle's low. Setup candles run from 8:00 to 13:00. The target is the setup candle's low.
- The hour after the setup candle is the trading hour (9:00 to 14:00).
- Confirmation: the first 15-minute candle inside the trading hour that trades above the prior 15-minute candle's high, does not trade below its low, and closes below its own open and below that prior high. `early`: only the first two 15-minute candles count (the confirmation comes within 30 minutes). `any`: all four count. In the 9:00 hour the 9:00 candle cannot confirm, because the minute files do not have the candle before it all year.
- Entry signal: the first 1-minute bar after the confirmation candle, inside the trading hour, that closes below the latest 1-minute swing low, with a down gap already complete. Both are looked for from the first minute of the confirmation candle.
  - Swing low: a minute whose low is below the lows of the minute before and the minute after. The latest one that was complete before the signal bar is used.
  - Down gap: three minutes in a row where the low of the first is above the high of the third, by at least 0.25 times the average range of the up to 24 minute bars before it (at least 6). This is the lab's `fair_value_gap` floor.
- Sell at the open of the next minute. `plain`: the stop is as far above the entry as the target is below, wherever that falls. `minstop`: the stop must also be at or above the highest price since the confirmation candle began; see "Entry and stop" below.

15-minute model, four scenarios `m15.<setup>.<timing>`:
- Setup candle: a 15-minute candle whose low and close are below the prior candle's low. `two`: its high is not above the prior candle's high. `twothree`: its high may be above it too. Setup candles run from 9:15 to 14:30. The target is the setup candle's low.
- The 15 minutes after the setup candle are the trading window (9:30 to 14:45 starts).
- Confirmation: a 5-minute candle inside the window that trades above the prior 5-minute candle's high, does not trade below its low, and closes below its own open and below that prior high. `early`: only the first 5-minute candle counts (10 minutes left). `any`: all three count; the first one is used.
- Sell at the open of the minute after the confirmation candle, with the stop rule below. The minimum stop is the confirmation candle's high.

Entry and stop (15-minute model, and `minstop` in the 1-hour model):
- Call the target T and the minimum stop S. The halfway price is (S + T) / 2.
- If the open is at or above halfway: sell at the open. The stop goes as far above the entry as T is below, which is at or above S.
- If the open is below halfway: a sell order rests at halfway, with the stop at S. It fills in the first minute whose high reaches it. If a minute opens above it, the fill is at that open and the stop is again as far above as T is below.
- The order is cancelled when T trades, including in a minute that reaches both the order and T. It is also cancelled at 15:55.

For every scenario:
- The setup is over as soon as the target trades before the entry.
- No trade if the risk is under 4 round-trip costs (0.04% of price: about 10 Nasdaq points). The post does not say this. Without it, entries a few points from the target would pay more than 0.25R in costs. Skipped trades are counted.

### Fills and exits, the same for every scenario
- A sale at a minute's open: that minute counts in full. If its high reaches the stop it is a loss of 1R, even if its low also reaches the target.
- A resting order filled inside a minute: if that minute's high reaches the stop, the trade is stopped for a loss of 1R. A target cannot be hit in that minute.
- After that, minute by minute: a bar that opens beyond the stop or the target is closed at its open. A bar that reaches both counts as a stop. Anything still open is closed at the open of the 15:55 bar, or at the last price before it if that bar is missing.
- One trade at a time per market. Trades are taken in the order they fill; one that would fill while another is open is dropped.
- Cost: the per-side cost in `costs.py` twice, and once more on a stopped exit. In R that is the cost divided by the risk.
- A day is skipped for a market if it has fewer than 27 of the 30 minutes from 9:00 to 9:29 or fewer than 370 of the 385 minutes from 9:30 to 15:54.

### Markets and counting
- Nasdaq 100, S&P 500 and Dow, tested together.
- Results are in R: profit or loss divided by the distance from entry to target, after costs.
- The three markets move together, so a day counts once: the day's result is the average of all trades taken that day. All statistics are on those daily averages unless stated.

### Data split
- Screen years: June 1, 2021 to December 31, 2023.
- Confirm years: January 1, 2024 to November 19, 2026. A scenario sees these only if it passes the screen.

### Screen (all must hold)
1. At least 150 traded days.
2. Average above zero, with a t-stat of 1.65 or more.
3. Profit factor of 1.10 or more.
4. Average above zero on at least two of the three markets taken alone.
5. Average above zero at double cost.

### Confirm (one run per survivor; all must hold)
1. At least 150 traded days.
2. Average above zero, with a t-stat at or above the normal quantile at 1 - 0.05 / survivors, where survivors is counted as 5 if fewer than 5 pass the screen. So the bar is 2.33 or higher.
3. Profit factor of 1.15 or more.
4. Average above zero on at least two of the three markets taken alone.
5. Average above zero at double cost.
6. A positive total in at least two of the calendar years 2024, 2025 and 2026.
7. Long trades alone and short trades alone each have an average above zero, counting every trade equally.

### Also reported, without changing the verdict
- The win rate before costs for each scenario. Every trade risks what it aims to make, so 50% is what no edge looks like, and the post's claim is about win rate.
- The average before costs, the average cost in R, results by market and year, longs and shorts, how trades ended, and the number of small trades skipped.
- The dry run on made-up prices with no cost.

### What a result means
- CONFIRMED: a forward watch on new 1-minute data, then the prop-rules calculator before any challenge. It is not a reason to trade or to buy a challenge.
- Everything else is rejected. No scenario is re-run with other numbers on these files, and no scenario is added after the data has been seen.
- Fewer than 150 traded days is a reject marked "too few trades".
- The files cannot show what happened inside a minute, and the fill rules count the unclear minutes against the trade. A reject is a reject on 1-minute data.
- The study covers three index markets from 9:00 to 15:55 New York time. It says nothing about futures tick charts, forex or other hours.
- All 8 results are logged, including the ones that fail. This study runs once.

## Book forward watch: three legs in one account (added November 25, 2026, before any price bar after that day existed)
A fourth kind of watch. One paper account runs three rules at fixed sizes on new prices, against 1-step challenge rules. No money is involved. Code: `lab/book/forward_book.py`.

- The registration is `lab/book/REGISTRATION.md`: the legs, their sizes, the costs, what counts and the verdict. It is part of these rules and is never edited.
- Legs: Cutler RSI dip-buy on NAS100, copy v3 on gold, RTH open ATR breakout (version A) on NAS100. They were chosen in studies run in the Trading Lab project on April 2021 to April 2026. That choice is hindsight, which is why the book is watched before anything else is done with it.
- Only trades entered from November 26, 2026 count.
- Verdict, once per firm: PAPER PASS, PAPER FAIL or TOO SLOW, as the registration defines them. Before that the state is WATCHING.
- A PAPER PASS is one start date on one stretch of prices. It is a reason to consider a demo account. It is not a guarantee.
- This watch reads 1-minute bars (NAS100, gold) as well as 1-hour bars. It does not use the screen's engine, and it puts nothing on the screen's forward watch.

## Study 12: pullback to VWAP and two 200-bar averages on Nasdaq futures (written November 29, 2026, before this rule was run on any lab data)
One post, one fixed rule, three reported variants. Code: `lab/intraday/vwap_pullback.py`. Data: `lab/data_fut/NAS100_fut_1m.csv.gz` (1-minute bars of the Nasdaq future with exchange volume). Costs from `costs.py`.

### Where the rule comes from
- A post by @1MINUTETIP on X, November 28 or 29, 2026: "ZTFO bot last 30 days. 18 trades. 13W 5L. 72% win rate. 2.3 profit factor", with an equity curve of +8,715 USD and a largest drawdown of 7,255 USD. Jeff sent screenshots on November 29, 2026.
- The rule itself is not in that post. It is Grok's answer to "what strategy is he using?" under it: VWAP, the 200 EMA on 1-minute bars and the 200 EMA on 5-minute bars on Nasdaq futures; after about 10:00 New York time the bias is set by price against all three lines; longs only on pullbacks to the lines when above them, shorts when below; stops of 15 to 20 points; let winners run; the bot only alerts the setups.
- So this tests the lab's reading of a chatbot's summary of someone else's method. The author's own rules were not read. A person chooses which alerts to take, and that choice cannot be tested.
- The post does not say what a pullback is, where a trade ends, how many trades a day, or where the VWAP starts. Each of those is fixed below and is the lab's choice. Jeff approved these rules on November 29, 2026, before anything was computed.
- 18 trades cannot tell skill from luck: a coin-flip rule at 1 to 1 wins 13 or more of 18 about 5% of the time.

### What has been seen
- The futures file arrived on November 29, 2026. It was compared with the lab's CFD bars (price gap, return correlation) and its volume was summed by hour. Bars per day were counted. No signal, line or trade of this rule was computed.
- Moving-average pullbacks are an indicator class the lab has found nothing in. This is run because it is the first rule here with a true VWAP, and because Jeff asked for it.
- The code ran on made-up prices only before the real run; the checks are listed in the journal entry.

### The three lines (all from the future's own 1-minute bars)
- VWAP: sum of typical price times volume over sum of volume, typical price being (high + low + close) / 3, from the first bar at or after 18:00 New York time, when the CME day starts (`tools/vwap.py`, anchor "session").
- EMA 1: the 200-bar exponential average of 1-minute closes, alpha 2 / 201, run over every bar in the file. A minute with no trade has no bar.
- EMA 5: the 200-bar exponential average of 5-minute closes. 5-minute bars start on the clock (:00, :05, ...) and close with their last minute bar. At any minute the value used is the one from the last 5-minute bar that had fully closed.
- At the close of minute t, U(t) is the highest of the three lines and D(t) the lowest.

### The rule (New York time)
- A signal bar is a 1-minute bar that opens from 10:00 to 15:29.
- Long: the bar before closed above U of that bar (price above all three lines); the signal bar's low is at or below that same U (it comes back to the nearest line); and the signal bar closes above it. Buy at the open of the next minute.
- Short: the mirror with D: the bar before closed below D, the signal bar's high is at or above D, and it closes below D. Sell at the next open.
- The level used for a signal bar is always the one known when the bar before it closed.
- Only the first signal of the day is traded, whichever side it is. One trade a day at most.
- Stop 20 points from the entry price. Target 40 points. Points are the future's own.
- Minute by minute from the entry bar on: a bar that opens beyond the stop or the target is closed at its open; a bar that reaches the stop is stopped at the stop price, even if it also reaches the target; a bar that reaches only the target is closed at the target. Anything still open is closed at the open of the 15:55 bar, or at the last close before it if that bar is missing.
- Cost: the per-side cost of NAS100 in `costs.py` on the entry price and on the exit price, and once more on a stopped exit. Results are in R: points won or lost after costs, divided by 20.

### Days
- First day: May 3, 2021, so that both averages have more than a week of bars behind them. Last day: the last full day in the file.
- A day is skipped if it has fewer than 370 of the 385 minute bars from 9:30 to 15:54 (short sessions and holidays).
- A day is skipped if it is the first trading day of a new front contract. Prices jump at a roll and the 5-minute average needs a day to catch up.

### Data split
- First part: May 3, 2021 to December 31, 2023.
- Second part: January 1, 2024 to the end of the file. It is computed only if the first part passes.

### Pass on the first part (all must hold)
1. At least 150 trades.
2. Average above zero, with a t-stat of 1.65 or more.
3. Profit factor of 1.10 or more.
4. Average above zero with costs doubled.

### Pass on the second part (all must hold)
1. At least 100 trades.
2. Profit factor of 1.15 or more.
3. t-stat of 2.33 or more (one rule is judged, so the 1% one-sided level).
4. Average above zero with costs doubled.
5. Average above zero in at least two of the three calendar years 2024, 2025 and 2026.

### Also reported on the first part, without changing the verdict
- Variant A: the VWAP starts at 9:30 instead of 18:00.
- Variant B: no target; the trade runs to the stop or to 15:55 ("let winners run").
- Variant C: the stop is 15 points and the target 30.
- Longs and shorts apart, each calendar year, the average before costs, and how the trades ended.
- The variants are never judged and never go to the second part. If the main rule fails and a variant looks good, that is a look, not a result: it would need new data and its own rules.

### What a result means
- A pass makes the rule a candidate for watching on new prices, not a strategy to trade. A fail says this reading of the post showed nothing on 1-minute futures bars at the lab's costs. It does not test the author's own method or his discretion.
- A 20-point stop was about 0.15% of price in 2021 and about 0.08% in 2026, so the same rule is tighter now than at the start of the file.
- Stops are filled at the stop price. A real stop in a fast minute fills worse.
- This study runs once.

## Long-history test: the watched ideas on futures from 2010 to 2021 (written November 29, 2026, before any idea was run on these bars)
A one-time check, like the new-market test. It asks one question: did the rule work in the eleven years before the lab's own data begins? Code: `lab/longhistory.py`. Jeff approved these rules on November 29, 2026.

- Who: the 44 ideas on the forward watch on November 29, 2026. Their parts are frozen.
- Data: hourly bars of ten CME futures from Databento, front contract chosen on the day before's volume: NQ (NAS100), ES (SPX500), YM (USA30), GC (XAUUSD), CL (USOIL), 6E (EURUSD), 6B (GBPUSD), 6A (AUDUSD), 6J (USDJPY), 6C (USDCAD). Trades entered from June 7, 2010 to April 20, 2021.
- Rolls: at each change of contract every earlier price is multiplied by the ratio of the new contract's close to the old contract's close in the last hour both traded before the change. A trade held through a roll then earns the real move, not the jump between contracts. Volume is not adjusted.
- The yen and Canadian dollar futures are quoted the other way round. Their prices are turned over (1 / price, high and low swapped) so they read as USDJPY and USDCAD.
- Engine: the screen's own code, unchanged. Fills, exits, the six-bar cooldown, the regime and session filters (UTC hours) are as everywhere else in the lab.
- Costs: the table in `costs.py`, per lab market. One run per idea. No second run, no changed parts, no dropped markets.
- All must hold:
  1. At least 150 trades.
  2. Profit factor of 1.15 or more.
  3. Profit factor above 1.0 with costs doubled.
  4. Profitable in at least 5 of the 10 markets.
  5. Beats 95% of 1,000 random-entry runs with the same trade count, sides and exits.
  6. t-stat of 3.05 or more (the normal quantile at 1 - 0.05 / 44, for 44 ideas tested).
- An idea that passes is a CANDIDATE. It stays on the forward watch, which is still the last gate before the account-fit check. An idea that fails stays on the forward watch too, marked as failed here. Nothing is removed.
- Also reported for every idea, without changing a verdict: the result per market and per year (years start April 21, as in the rest of the lab).

### What has been seen
- The futures file was imported and checked on November 29, 2026: price ranges, the largest hourly moves, the roll dates, and gold's future against the lab's own gold bars (hourly-return correlation 0.989). No trigger, idea or trade was computed on it.
- The 44 ideas were found on the lab's bars from April 2021 on. None has seen a bar from before April 21, 2021. The 12 oldest also failed the new-market test.

### What this test cannot say
- Costs are today's. Spreads were wider in 2010 to 2021, so the table is generous to the ideas.
- Eight ideas use volume in their trigger (`a158_corr`, `a158_vsumd`, `alpha007`, `alpha052`, `cmf_extreme`, `gtja118_open_reach`). They were found on CFD quote volume and run here on exchange volume, so for them this is a slightly different rule. They are judged as registered and marked in the results.
- Bitcoin, ether, the DAX and the two yen crosses are not in the test. An idea that earned its screen result there has less to show here.
- A future is not the CFD the ideas were found on: it sits a little away in price and its quiet hours are quieter. The roll adjustment is exact only at the roll hour.
- A pass is eleven unseen years on ten markets, which is far more than the two confirm years. It is still not proof: 44 ideas are tried, and the bar of 3.05 allows about one false pass in twenty such tests.
- A fail means the rule did not work on these markets before 2021. The forward watch goes on either way.

## Study 13: clock rules from five write-ups, entered and left at set times (written November 29, 2026, before any of these rules was run on lab data)
Rules that the lab wrote up but could not run, because its engines have no exit at a set time. Five rules, each run once as its source states it, each judged only on bars from after its source was published. Code: `lab/intraday/clock_rules.py`. Data: the lab's 1-hour bars. Costs from `costs.py`. Jeff asked for this on November 29, 2026.

### The five rules
A bar is stamped with the time it opens. "The price at hour h" is the open of the bar stamped h. A trade whose entry or exit bar is missing is skipped.
1. `btc_2123`: buy bitcoin at 21:00 UTC and sell at 23:00 UTC, every day. Source: `quantpedia_btc_intraday_anomalies` (18 February 2022). Judged from 19 February 2022.
2. `btc_2123_highvol`: the same trade, taken only on days flagged high-volatility at 00:00 UTC: the standard deviation of the 720 hourly returns before 00:00 is above the median of that same figure over the 365 days before. Source: `quantpedia_btc_seasonality_2023` (13 September 2023). Judged from 14 September 2023.
3. `spx_lunch`: on the S&P 500, sell short at 11:00 New York time and cover at 12:00; buy at 12:00 and sell at 14:00. Two trades a day. Source: `quantpedia_lunch_effect` (21 August 2024). Judged from 22 August 2024.
4. `btc_sessions`: bitcoin in 12-hour sessions starting 08:00 and 20:00 UTC. For each session the position is long if the same session a day earlier fell and short if it rose (flat if it was unchanged or missing). Source: `jrfm_19_9_692`, the paper's full-sample pick for bitcoin (Reversal/Reversal, start hour 8). Its sample ends December 31, 2025. Judged from January 1, 2026.
5. `eth_sessions`: ether in 12-hour sessions starting 05:00 and 17:00 UTC. Long every 17:00 to 05:00 session; in the 05:00 to 17:00 session long if yesterday's 05:00 to 17:00 session fell, short if it rose. Same paper (Long/Reversal, start hour 5). Judged from January 1, 2026.

### Left out, and why
- `mql5_gold_night_hold`: its sample runs to October 2026 and the lab's bars end in November 2026, so there is nothing after it to judge on.
- `mql5_london_first_hour_gold`: the author's own count shows no edge.
- `mql5_london_breakout_gold`: the entry buffer and the server's time zone are withheld.

### Results and costs
- A trade's result is its return on price: side times (exit price / entry price - 1), minus the market's per-side cost twice.
- Rules 4 and 5 hold a position that may carry from one session to the next. Each session's result is position times the session's return, minus the per-side cost times the change in position at the session's start (the paper's own way of charging costs). A flip from long to short pays two sides.
- No stop anywhere, so no stop slippage.

### Pass, on the bars after publication (all must hold, each rule on its own)
1. At least 100 trades (sessions for rules 4 and 5).
2. Average above zero, with a t-stat of 2.33 or more. Five rules are tried; this is the bar for 5 tests at 5%.
3. Profit factor of 1.15 or more.
4. Average above zero with costs doubled.

### Also reported, without changing a verdict
- The same figures before costs, and each calendar year.
- The same rule on the lab's bars from before the judging date. Those bars lie inside the source's own sample, so they show whether the lab's data reproduces the source, not whether the rule works.

### What has been seen
- Bars per market and per hour were counted. No price was read for these rules.
- The built-in clock trigger has screened "bitcoin at hour h" and "S&P at hour h" with ATR stops and targets, and `lagged_session_sign` screened the session signal the same way. None was confirmed. This study is the first with the sources' own exits.
- Before the run it is already known that a daily round trip in bitcoin costs 0.13% at the lab's table, more than the 0.09% a day the first source reports before costs.

### What a result means
- A pass makes the rule a candidate for the forward watch, not a strategy. A fail is a fail at the lab's costs on the lab's bars. The before-cost figure says whether there is anything there for a cheaper way of trading it.
- The judging windows are short for rules 4 and 5 (under a year) and for rule 3 (a little over two years).
- This study runs once.

## Study 14: two public index rules in ZenomTrader's style, on futures from 2010 to 2021 (written November 29, 2026, before either rule was run on these bars)
Jeff asked on November 29, 2026 for public versions of ZenomTrader's kinds of rules to be replicated. Two can be run on bars the lab already holds and has never used for them: the hourly index futures from June 2010 to April 2021. Code: `lab/intraday/zenom_style.py`. Data: `lab/data_fut/*_fut_1h_long_adj.csv.gz` (ratio-adjusted at rolls). Costs from `costs.py`. A future's price already carries the cost of financing, so no nightly charge is added.

### Prices used (New York time)
- "The price at 16:00" is the close of the hourly bar stamped 15:00. "The price at 09:00" is the close of the bar stamped 08:00, and "the price at 10:00" the close of the bar stamped 09:00. A day is used only if it has all the bars a rule needs.
- Hourly bars cannot give the 09:30 open. Where a source says "the open", the lab uses 10:00 for an entry or exit in the cash session and 09:00 for the end of the night. That is the lab's change and it is the same for every rule here.

### Rule 1, `nq_dip_buy`: buy the Nasdaq after a sharp short-term dip
- Source: the Cutler RSI dip-buy that is leg 1 of the registered book (`book/REGISTRATION.md`, rule D of its study), the same family as the RSI2 rule ZenomTrader lists in his paid set. On the book's own years (2021 to 2026) it was chosen with hindsight; it has never seen a bar from before April 2021.
- Daily closes are the 16:00 prices. Cutler RSI over 3 days = 100 x (sum of up moves) / (sum of up moves + sum of down moves) of the last 3 daily changes.
- When the RSI at a day's close is below 10, buy at 10:00 the next trading day. Sell at 10:00 on the trading day after the first close that is above the close before it. One position at a time. Long only. No stop.
- Market: the Nasdaq future. Cost: the per-side cost of NAS100 twice a trade.

### Rule 2, `overnight`: hold the index only while the cash market is closed
- Source: ZenomTrader's post of November 25, 2026 (holding the Nasdaq only while the market was closed made far more since 2010 than holding it only while open; he says the same of the S&P 500). The effect is also in published work the lab has noted but not read (Cooper, Cliff and Gulen 2008; Lou, Polk and Skouras 2019).
- Buy at 16:00 and sell at 09:00 on the next trading day, every trading day, Friday to Monday included. Long only. No stop.
- Markets: the Nasdaq, S&P 500 and Dow futures. They move together, so a night counts once: its result is the average of the markets that traded it. Cost: the market's per-side cost twice a night.

### Judged on June 7, 2010 to April 20, 2021 (all must hold, each rule on its own)
1. At least 100 trades (nights for rule 2).
2. Average above zero after costs, with a t-stat of 1.96 or more (two rules are tried).
3. Profit factor of 1.15 or more.
4. Average above zero with costs doubled.
5. It is not just the index going up. Rule 1: its total return beats 95% of 1,000 copies that keep the same number of trades and holding lengths but start on random days. Rule 2: the night pays more per unit of risk than the day part that follows it (09:00 to 16:00): mean over variance is higher for the nights in at least 95% of 1,000 resamples of days. (Amended the same day, before the run: the first wording compared the night's return with the day session's. On made-up prices that only drift up, a 17-hour night beat a 6-hour day every time, so that check could not tell an overnight effect from a rising market. Mean over variance does not depend on how long each part is.)

### Also reported, without changing a verdict
- Each year, the figures before costs, the largest fall in the running total, and the worst single trade or night.
- Rule 2 with the exit at 10:00, and each market alone.
- Rule 2 on the Nasdaq future from April 21, 2021 on (`NAS100_fut_1h.csv.gz`, not adjusted at rolls, nights across a roll left out).

### What has been seen
- The futures files were checked for prices and bar counts, and the 44 watched ideas were run on them (long-history test). Neither of these rules, nor any overnight or daily-bar rule, has been computed on them.
- From general knowledge, not from these bars: US indices rose steeply over 2010 to 2021, dip-buying in that decade is widely reported to have worked, and the overnight effect is widely reported. Check 5 is there so that a rising market alone cannot pass either rule.

### What a result means
- A pass makes the rule a candidate on years it had not seen. The next step would be sizing it against a challenge's loss limits on its own day-by-day results, not trading it.
- Both rules are long only and have no stop: a single bad night or a dip that keeps falling is not capped. The worst trade is reported for that reason.
- A CFD pays financing every night it is held; a future does not, but its price carries it. A pass on futures does not show the rule clears a CFD's swap charge.
- This study runs once.

## Study 15: the overnight hold on gold, futures from 2010 to 2021 (written November 29, 2026, before this rule was run on any bars)
The second half of the claim behind study 14's overnight rule. Code: `lab/intraday/gold_overnight.py`, which uses study 14's functions unchanged. Data: `lab/data_fut/XAUUSD_fut_1h_long_adj.csv.gz`. Costs from `costs.py`.

- Source: posts by @ZenomTrader on X, noted in `STATE.md` on November 22, 2026: holding US indices and gold only from the close to the next open is said to have earned most of their gains since 2010, measured on funds. The gold fund trades in New York stock hours, so "closed" means 16:00 to 09:30 New York time.
- Rule: buy the gold future at 16:00 New York time and sell at 09:00 on the next trading day, every trading day, Friday to Monday included. Long only. No stop. Prices by the clock as in study 14 (the close of the hourly bar stamped an hour earlier). Cost: gold's per-side cost twice a night.
- Judged on June 7, 2010 to April 20, 2021. All must hold, exactly as for study 14's overnight rule: at least 100 nights; average above zero after costs with a t-stat of 1.96 or more; profit factor of 1.15 or more; average above zero at double cost; and the night pays more per unit of risk than the day part that follows it (09:00 to 16:00) in at least 95% of 1,000 resamples of days.
- Also reported, without changing the verdict: each year, the figures before costs, the worst night, the largest fall, and the exit at 10:00.
- What has been seen: the gold futures file was checked for prices and against the lab's own gold bars, and the 44 watched ideas ran on it. No overnight rule has been computed on gold. Study 14's result on the indices is known. Gold fell from 2011 to 2015 and rose after 2018, so over this period it is not a one-way market.
- Gold trades nearly round the clock and its busiest hours are London and New York mornings, so "the cash market is closed" means less for gold than for a stock index. A pass or a fail says whether the fund-hours pattern is in the future's prices.
- A pass makes it a candidate leg for an ensemble with study 14's overnight rule. This study runs once.

## Study 16: the overnight hold with a hard stop, Nasdaq future from 2021 (written November 29, 2026, before any stopped version was run on any bars)
Study 14's overnight hold passed on 2010 to 2021 but has no stop, and replayed against a challenge its bad nights met the daily loss limit long before its edge added up. This study asks whether the edge survives a stop that caps each night's loss. Code: `lab/intraday/overnight_stop.py`. Jeff approved it on November 29, 2026.

### The rule
- Market: the Nasdaq future, 1-minute bars (`lab/data_fut/NAS100_fut_1m.csv.gz`), New York time.
- Buy at the open of the 16:00 minute bar. Sell at the open of the 09:00 minute bar on the next trading day. Every trading day, Friday to Monday included. A night across a change of contract is left out.
- Night range: the highest high minus the lowest low between those two times, as a share of the entry price. The stop distance is the average night range of the 20 nights before this one (nights that could be measured), times 1.0.
- The stop sits that far under the entry price. A minute bar that opens at or below it is sold at its open. A bar whose low reaches it is sold at the stop price. The entry bar counts in full.
- One unit of risk (R) is the stop distance. A night's result in R is (exit / entry - 1) divided by the stop distance, minus costs: NAS100's per-side cost twice, and once more on a stopped exit, each divided by the stop distance.

### Judged on April 21, 2021 to the end of the file (all must hold)
1. At least 100 nights.
2. Average above zero after costs, with a t-stat of 1.645 or more (one rule, one side).
3. Profit factor of 1.15 or more.
4. Average above zero with costs doubled.

### Also reported, without changing the verdict
- Stop multiples of 0.5 and 2.0, and no stop, on the same nights. How many nights were stopped. Each calendar year.
- The same rule on the three index futures for June 2010 to April 2021, from hourly bars (a bar whose low reaches the stop is stopped at the stop, or at its open if it opens beyond it). Those years chose the overnight rule, so this part is in-sample.
- A replay against the challenge rules at fixed risk per night, as in `tools/rank_legs.py`.

### What has been seen
- The unstopped rule on the Nasdaq future from 2021 on was reported in study 14: 1,375 nights, +0.015% a night after costs, t-stat 0.63, 2022 down 25%. So it is already known that these years were weak for the rule without a stop. No stopped version has been computed on any years.
- The stop multiple of 1.0 and the 20 nights were chosen before any run, as the plainest choice. They were not picked by looking at results.

### What a result means
- A pass says the capped version kept an edge on years the rule was not chosen on. It would then be replayed against the challenge rules and, if Jeff wants, registered for the forward watch.
- A fail says that on these years the cap did not leave an edge. Since the uncapped rule was itself weak here, a fail does not show the stop is what hurt; the reported no-stop line on the same nights is there to tell the two apart.
- Stops are filled at the stop price unless the bar opens beyond it. A real stop in a fast market fills worse.
- This study runs once.

## Volrix study: the 105 open strategies on app.volrix.ai (written December 3, 2026, before any statistic was computed from their trades and before any of these rules was run on lab data)
Jeff asked on December 3, 2026 for every strategy, trade and rule on app.volrix.ai/strategies to be looked through with an open mind and tested with the lab. Volrix publishes 105 strategies, mostly Indian index options (NIFTY, BANKNIFTY, SENSEX and others), some MCX commodities and four on Binance crypto, each with its rules in words and its full trade list. Code: `lab/volrix/volrix_study.py`. Three parts, each run once.

### What has been seen
- The library page and each strategy's headline numbers (return, CAGR, drawdown, profit factor, win rate, Sharpe, trade count) and its rules in words. Volrix's own risk notes say several results rest on gold's rise or on a few large overnight moves.
- All 105 trade lists and day lists were downloaded on December 3, 2026 (95,690 trades, 45,070 trade days, checked by a hash after the copy). No statistic has been computed from them.
- On lab data: none of these rules. Related lab results: `ts_momentum` made money in position mode but no more than the same positions held late (rules version 4); the 44 watched ideas on 2010 to 2021 futures (long-history test); the plain overnight hold PASSED on 2010 to 2021 index futures (Study 14).
- From general knowledge, not from these files: US indices and gold rose a lot over 2010 to 2026 (gold fell from 2013 to 2015). India changed its index options on November 20, 2024 (weekly expiries kept only for NIFTY and SENSEX, bigger lots) and moved expiry days on September 1, 2025.

### Part V1: Volrix's own trades (all 105)
The lab cannot replay Indian options: it has no option prices. So this part takes Volrix's fills as given and asks whether each published result holds up.
- Unit: the P&L of each day with an exit, in Volrix's currency, divided by Volrix's stated capital. Positional strategies book P&L only at exit, so their drawdowns are understated.
- Checks (all must hold for HOLDS UP):
  1. Day t-stat of 3.30 or more (the normal quantile at 1 - 0.05 / 105).
  2. Profitable in both halves of its own dates (split at the middle date).
  3. Profitable from November 20, 2024 on.
  4. Profitable in at least 60% of calendar years that have 20 or more trade days.
  5. Profit factor above 1.0 (by trade) after extra costs: Rs40 a trade for brokerage on Indian strategies (Volrix leaves brokerage out; two Rs20 orders a round trip), then Volrix's own slippage and charges counted a second time (its totals spread evenly over its trades). Crypto: Volrix's costs counted a second time only.
- PARTLY: checks 3 and 5 hold but another fails. DOES NOT HOLD: check 3 or 5 fails.
- Also reported, without changing a label: the share of profit from the best 5% of days, the largest closed-P&L drawdown and the worst day as a share of capital, the last 12 months, and the profit per year.
- What it cannot say: whether Volrix's fills are right, how many versions Volrix tried before publishing, or whether Jeff could trade the contract.

### Part V2: Volrix's price rules on the lab's markets (position mode)
Fourteen rules that need only prices, run on markets and years Volrix never tested.
- Data: daily bars built from hourly bars, the day rolling at 22:00 UTC as in position mode. Ten markets have futures from June 2010 (`data_fut/*_fut_1h_long_adj.csv.gz`, ratio-adjusted at rolls) joined to the lab's CFD bars from April 21, 2021: on April 21, 2021 the futures segment is multiplied by the ratio of the CFD close to the futures close, and the CFD is used from April 22, 2021 on. Bitcoin, ether, the DAX and the two yen crosses start April 21, 2021.
- Markets: long-only rules run on the eight "rising" markets Volrix applied them to in kind: NAS100, SPX500, USA30, DEU30, XAUUSD, USOIL, BTCUSD, ETHUSD. Two-sided rules (R1, R5, R13) run on all fifteen.
- A rule's position in each market is +1, 0 or -1 (R1v: the volatility-target size), divided by the number of the rule's markets that trade that day. A weight set at a day's close earns the next day's return. Costs: `costs.py` per side times `POSITION_MULT` on every change, as in position mode.
- The rules, as Volrix states them (Volrix strategy number in brackets):
  - R1 EWMAC 16/64 (#7, #39): long when the 16-day EMA of closes is above the 64-day EMA, short when below.
  - R1v EWMAC 16/64 with volatility target (#7), bitcoin and ether only: size min(1, 0.20 / 25-day annualised volatility), set at each flip and not resized between flips.
  - R2 52-week-high proximity (#47, #79): when flat, buy if the close is within 5% of the highest close of the last 252 days; when long, exit when the close is more than 10% below that high. Long only.
  - R3 250-day average (#48): long while the close is above its 250-day simple average. Long only.
  - R4 golden cross (#50): when flat, buy if the 50-day average is above the 200-day average and the close is above the 50-day average; exit when the 50-day average falls below the 200-day average. Long only.
  - R5 Turtle 55/20 (#56): long on a close above the highest high of the 55 days before; short on a close below the lowest low of the 55 days before; a long exits on a close below the lowest low of the 20 days before, a short on a close above the highest high of the 20 days before.
  - R6 volatility-managed month (#62, #64, #78): at the last close of each month, long for the next month if the 21-day realised volatility is below its average over the 252 days before; else flat.
  - R7 Faber 10-month (#71): at the last close of each month, long for the next month if the close is above the 210-day simple average; else flat.
  - R8 daily Supertrend (10, 3) (#73): long while the Supertrend is up. Long only.
  - R9 large down day (#75): after a close-to-close fall of 2% or more, long from that close for five days; new falls are ignored for ten days after an event.
  - R10 turn of the month (#76): long from the close of the second-last trading day of a month to the close of the third trading day of the next.
  - R11 20-day maximum (#15): long while the close is the highest close of the last 20 days. Long only.
  - R12 z65 with a hold zone (#17): z = (close - 65-day EMA) / 65-day standard deviation of closes; when flat, buy when z is above 1.0; when long, exit when z is below 0. Long only.
  - R13 Donchian 20 stop-and-reverse on 1-hour bars (#4): always in; long when an hourly close is above the highest high of the 20 hours before, short when below the lowest low. The position at each day's 22:00 UTC close is the day's weight.
  - R14 1-hour Supertrend (10, 3) (#77): long while the hourly Supertrend is up, read at each day's 22:00 UTC close. Long only.
- Years: 12-month blocks from April 21, as everywhere in the lab. Every block before April 21, 2026 is a test block (there is no parameter choice, so there is no training block). The block from April 21, 2026 is held back.
- Checks (position mode, all must hold): Sharpe of 0.8 or more; at least 500 days in the market; profitable in at least 60% of test years; at least half of its markets contribute a profit; still profitable with costs doubled; beats 95% of 1,000 copies of itself with its weights applied 20 or more days late (position mode's timing baseline, per block); t-stat at or above the rising bar. The fourteen rules are attempts 105 to 118 and are all judged at the bar for 118 (3.34).
- A rule that passes all seven gets the permutation test (200 joint shuffles, p of 0.01 or less) and then one quarantine run (100 or more days in the market and a positive total).
- Also reported, without changing a verdict: each market alone; buy and hold of the same markets; 2010 to 2021 and 2021 to 2026 apart; time in the market.
- What it cannot say: CFD financing is not charged (a future's price carries it; a CFD's nightly swap would come on top for the 2021 to 2026 part and for any CFD account). Long-only rules on rising markets will show profits; check 6 is what separates timing from exposure.

### Part V3: the two "buy today, sell tomorrow" families on index futures, June 2010 to April 2021
Volrix's best-returning strategies (#1, #3, #24, #28 and #26) buy an index option late in the day and sell it the next morning. The lab cannot replay the options, but it can test the index moves they bet on, on the same futures and years as Study 14, which none of these rules has seen.
- Data, prices and costs as in Study 14: `data_fut/*_fut_1h_long_adj.csv.gz` for NAS100, SPX500, USA30; New York time; "the price at 10:00" is the close of the bar stamped 09:00, "16:00" the close of the bar stamped 15:00. A day is used only if it has every bar the rule needs. A night counts once: its result is the average over the markets that traded it. Cost: each market's per-side cost twice a trade.
- ATR: the average of the last 14 daily true ranges, days ending at 16:00.
- V3a, momentum carried overnight (#1, #3, #24, #28): mark the price at 10:00. At each hourly close from 11:00 to 16:00, the first close at least 0.5 ATR above the mark buys, the first at least 0.5 ATR below sells short; one trade a day. Exit at 10:00 the next trading day. Stop 0.5 ATR from the entry, checked on hourly highs and lows after the entry bar; if a bar opens past the stop it fills at the open.
- V3b, green day with volume (#26): at 16:00, if the price is above the 10:00 price and the day's volume from 10:00 to 16:00 is above the average of that day and the two days before, buy at 16:00 and sell at 10:00 the next trading day. Long only. No stop.
- Judged on June 7, 2010 to April 20, 2021 (all must hold, each rule on its own):
  1. At least 100 trades.
  2. Average above zero after costs, t-stat of 1.96 or more (two rules are tried, as in Study 14).
  3. Profit factor of 1.15 or more.
  4. Average above zero with costs doubled.
  5. Not just the market drifting. V3a: its total beats 95% of 1,000 copies with the same number of trades, the same sides and the same exit rule, each entered at a random hourly close from 11:00 to 16:00 on a random day. V3b: its nights pay more per unit of risk than the plain overnight hold from 16:00 to 10:00 on every night (mean over variance higher in at least 95% of 1,000 resamples of days).
- Also reported, without changing a verdict: each year; each market; 0.3 and 0.7 ATR for V3a and V3a with no stop; V3b without the volume part; both on the Nasdaq future from April 21, 2021 on (`NAS100_fut_1h.csv.gz`, not adjusted, nights across a roll left out).
- What a result means: a pass is a candidate on years it had not seen, like Study 14's overnight hold. A future is not the option Volrix bought: the option adds leverage and convexity and pays time decay, and none of that is tested here.

## Study 17: Volrix's two best expiry-day sellers on S&P 500 same-day options (written December 3, 2026, before this code was run on any option prices)
Jeff asked on December 3, 2026 to test whether the strongest Volrix group (Indian index options sold on expiry day) makes money on the S&P 500, where options expire every day and he can trade them. Code: `lab/volrix/spx0dte_qc.py`, run in QuantConnect's cloud on Jeff's free account (the lab has no option prices).

### Where the rules come from
- Volrix "NIFTY Expiry-Day 14:00 Strangle (50-Point OTM, Combined Stop at 2x Premium, 15:25 Exit)", day t-stat 6.29 on Volrix's own trades (Volrix study, part V1).
- Volrix "SENSEX Expiry-Day Late-Entry Straddle (12:00)", 80% stop per leg, the survivor's stop moved to cost, 15:20 exit, day t-stat 4.02.

### Translation to the US session (New York time)
- India trades 09:15 to 15:30, the US cash market 09:30 to 16:00. Times keep their distance from the close: 14:00 becomes 14:30, 12:00 becomes 12:30, 15:25 becomes 15:55, 15:20 becomes 15:50.
- "50 points out of the money" on NIFTY was 0.2% to 0.5% of the index over 2019 to 2026. Registered as 0.25%: the call at the first strike at or above the index times 1.0025, the put at the first strike at or below the index times 0.9975.
- The options are SPXW contracts that expire the same day (one contract per leg, multiplier 100).

### The two rules
- Rule A, late strangle: at 14:30 sell the call and the put above. When the pair's mid price reaches twice the credit received, buy both back. Otherwise buy both back at 15:55.
- Rule B, midday straddle: at 12:30 sell the call and the put at the strike nearest the index. Each leg's stop is 1.8 times its own sale price (mid). When one leg stops, the other leg's stop moves to its own sale price. Anything left is bought back at 15:50.

### Data and fills
- QuantConnect's SPX index minute bars and SPXW option minute bars, May 16, 2022 (the first week with a contract expiring every trading day) to December 1, 2026 or the last day QuantConnect has. Days that close early, and days with no SPXW contract expiring that day, are skipped.
- A rule decides at a minute's close and its order fills at the next minute: market orders, filled at the ask when buying and the bid when selling. Stops are read on the minute's mid (average of bid and ask). Fees: QuantConnect's Interactive Brokers model.
- Unit: the dollar P&L of each traded day for one set of contracts, after spreads and fees.

### Pass (each rule on its own, all must hold)
1. At least 100 days traded.
2. Average day above zero, t-stat of 1.96 or more (two rules).
3. Profit factor of 1.15 or more (by day).
4. Average above zero with costs doubled (the fee and the distance from mid paid at every fill, counted twice).
5. Profitable in both halves of the period (split at the middle date) and in at least 3 of the 5 calendar years 2022 to 2026.

### Also reported, without changing a verdict
- Each year, the worst day, the average credit, the share of days stopped.
- Defined-risk versions, which futures prop firms that allow options usually require: A with a long call and put 0.50% further out; B with long wings 0.75% from the strike (an iron butterfly). Same times, stops on the short legs as above, the wings bought and sold with them.

### What has been seen
- Volrix's results on Indian options (Volrix study). No SPX option price has been read by the lab.
- The code is checked once on the first five trading days of the period before the full run, to see that it trades as written. Those five days are part of the judged period.
- From general knowledge: same-day S&P 500 options grew to about half of all S&P 500 option volume by 2024; whether selling them pays after costs is disputed.

### What a result means
- A pass says the idea earned money on years and a market Volrix never tested, at real bid and ask prices. It is not proof: the bar allows about one false pass in twenty, and the period is four and a half years.
- Naked short S&P 500 options need a large margin account. FTMO and The5ers offer no options; some futures prop firms allow options on index futures, usually only with defined risk.
- This study runs once.

## Study 18: the "EMA 8-13-21 + JMA 55" crossover indicator on 4-hour bars (written December 4, 2026, before this rule was run on any lab data)
One rule from one outside source, at its default settings, on the lab's fifteen markets. Code: `lab/intraday/ema_jma.py`. Data: the lab's 1-hour files, built into 4-hour bars.

### Where the rule comes from
- An X post by @barbaros1543 ("Osman_16") on December 4, 2026, linking a free open-source TradingView indicator, "EMA 8-13-21 + JMA 55 KESİŞİM AL/SAT" by osmnbayram (Osman Bayram), published the same day (tradingview.com/script/MbJmnHQ9). It is tagged for Turkish stocks (#BIST). Jeff asked for it to be screened on December 4, 2026.
- The post and the script page give no backtest, win rate or profit figure. Both say it is not investment advice. The page's sample chart is a Turkish stock on 4-hour bars.
- The script is 125 lines of Pine Script v6 and was read in full. The lab's code is written from the rules below, not copied.

### What has been seen
- The script's code and description, and the sample chart on its page.
- On lab data: nothing for this rule. Before these rules were written, the session read only the first and last rows of four 1-hour files (each ends on November 20, 2026 at 05:00 UTC).
- Related lab results: every moving-average trend rule tested so far has failed. Volrix study part V2: EWMAC 16/64, the golden cross, the 250-day average, daily Supertrend and others, all REJECT on the timing baseline. The MA slope + ATR trail study (Trading Lab, November 25, 2026): FAIL on its timing guard (it beat 63% of slid copies), and its mirror sell side lost. The EMA13 touch study (November 25, 2026): FAIL, costs larger than the edge. Main track: `valeyre_ema_trend` REJECT. The prior is that this rule fails too.

### The rule (the script's defaults)
Every decision is made at the close of a 4-hour bar.
- Lines: the EMA of the close over 8, 13 and 21 bars (TradingView's `ta.ema`: weight 2 / (N + 1), seeded with the simple average of the first N closes), and the script's Jurik-style average of the close over 55 bars, phase 50, power 1:
  - beta = 0.45 x 54 / (0.45 x 54 + 2), alpha = beta (power 1), phase ratio = 50 / 100 + 1.5 = 2.0. Four running values start at 0 on the first bar.
  - On each bar: j0 = (1 - alpha) close + alpha j0; j1 = (close - j0)(1 - beta) + beta j1; j2 = (j0 + 2.0 j1 - JMA)(1 - alpha)^2 + alpha^2 j2; JMA = JMA + j2.
- Buy condition ("AL"): EMA8 above EMA13, EMA13 above EMA21, and EMA8 above the JMA. The buy edge is the first bar on which all three hold after a bar on which they did not.
- Sell condition ("SAT"): EMA8, EMA13 or EMA21 crosses below the JMA on this bar (below it now, at or above it on the bar before).
- State, as the script keeps it, starting at none: if the buy edge fires and the state is not "bought", a buy signal, and the state becomes "bought". Otherwise, if the sell condition holds and the state is not "sold", a sell signal, and the state becomes "sold". So signals alternate.
- Trade: long from the open of the bar after a buy signal to the open of the bar after the next sell signal. No stop, no target, no cooldown: the script has none.
- Long only. The script is made for Turkish stocks and its sell label means sell. The mirror short is reported only.

### Where the lab's version differs from the script on a TradingView chart
Fixed before any result was computed.
- Markets: the lab's fifteen. The lab holds no Turkish stocks.
- 4-hour bars are built from the 1-hour files in New York time, starting at 17:00, 21:00, 1:00, 5:00, 9:00 and 13:00, as in study 6. A block with at least one hourly bar is a bar. TradingView's own 4-hour bars can start at other hours (crypto at midnight UTC).
- The averages start on the first bar from April 21, 2021. On TradingView they start at the first bar of the chart's history. A market's signals count after its first 300 bars. Tested on made-up prices, a JMA started late is then within 0.00002% of price of one started 2,500 bars earlier.
- Fills at the next bar's open, as everywhere in the lab. The script's labels show the signal bar's close.
- Costs from `costs.py` (rules version 4): the per-side cost on entry and on exit. There is no stop, so no stop slippage. The double-cost check doubles it.
- A trade still open on the last bar before April 21, 2026 is closed at that bar's close and counted. The number of such trades is reported.

### Counting
- Each trade's result is in R after costs. 1R is the 14-bar average true range (TradingView's `ta.atr`, Wilder's) of the 4-hour bars at the signal bar.
- One number per day: the average R of the trades entered that day (New York date of the entry), across markets. Statistics are on those daily numbers unless stated.
- Period: signals after each market's first 300 bars from April 21, 2021, to the last bar before April 21, 2026. Bars from April 21, 2026 on are the quarantine and are not read.

### Pass (all must hold)
1. At least 150 entry days.
2. Average above zero, with a t-stat of 2.58 or more.
3. Profit factor of 1.15 or more (by trade).
4. Average above zero at double cost.
5. Average trade above zero on at least 8 of the 15 markets.
6. A positive total in at least 4 of the 6 calendar years 2021 to 2026.
7. Timing guard. For each market, take the 4-hour bars on which the rule was long and the market's open-to-open move over each, in units of that market's own standard deviation of 4-hour moves over the period. Slide every market's holding pattern forward by the same share of its own bar count, at least 120 bars (20 days of six bars) and wrapping at the end, 1,000 times. The real total must beat 95% of the slid copies. Costs are the same for every copy and are left out. This asks whether the rule's timing adds anything beyond being long markets that rose.

If all seven hold: one run on the quarantine bars, from April 21, 2026 to the end of the files. It needs 20 or more trades and a profit factor above 1.0. Then the forward watch.

### Also reported, without changing the verdict
- The mirror short (short at a sell signal, cover at the open after the next buy signal) and both sides together, with the same checks.
- The same long rule on 1-hour bars and on daily bars (days from 17:00 New York with at least six hourly bars), with the same counting and checks (the slide is at least 20 days of bars). Daily signals then count from about mid-2022.
- Each market alone: trades, average R, the rule's total in % of price and the market's own change over the period.
- Each year, win rate, bars held, time in the market, and the average after an assumed 0.02% of price a night in financing.

### Checks before the run
- Hand-built bars: the buy edge fires once, on the bar the condition completes; a sell from any of the three averages; the state machine as the script writes it, including a bar with both a buy edge and a sell condition; fills at the next open; a trade closed at the end; the cost and R arithmetic.
- The fast averages against bar-by-bar copies of the script's formulas; the 4-hour blocks across daylight-saving changes; the fast slide against a direct one.
- A look-ahead check: trades from a cut-off copy of made-up data must match the full run up to the cut.
- Made-up prices with no edge: the average should be near zero and the guard should rarely pass. Made-up prices that only drift up: the long rule should make money and the guard should still rarely pass. Made-up prices with planted trends: the guard should pass.

### What a result means
- PASS: one quarantine run, then the forward watch. A pass is not proof. A challenge test would be a separate study.
- FAIL: the rule is rejected on these bars. It is not re-run with other lengths, timeframes, markets, a short side or filters.
- This study runs once.
- Markets move together and trades overlap. Both make the t-stat a little lenient.
- Not modelled in the verdict: overnight financing and weekend gaps in the spread.

## Study 19: the quantleak.zip formula list, 78 entries (written December 5, 2026, before any new rule was run on lab data)
Jeff sent an X post by @Maidaboii (December 4, 2026, "no more paying for trading strategies") that links quantleak.zip/strategies, "Every free trading strategy formula on the internet (78)". He asked for every entry to be reviewed, compared with the lab and executed one by one, following each entry's "Ask Claude to ..." line exactly. The entry-by-entry plan is in `lab/quantleak/entries.md`. Code and results go in `lab/quantleak/`.

### Where the rules come from
- The page lists 78 textbook formulas (14 trend, 13 mean reversion, 16 factor, 14 options, 12 portfolio, 4 execution, 2 crypto, 3 calendar), each with a public source (mostly Wikipedia, some papers) and one "Ask Claude to ..." line. It says: "No backtest results are claimed here" and "A formula is a definition, not a forecast."
- The page was read in full on December 5, 2026 in Jeff's Chrome (the details are hidden from plain page fetches).

### What has been seen
- The page. The lab's earlier results for the classes listed in `entries.md`.
- On lab data, for the new rules below: only a code check. Each new trigger was run on 20,000 gold 1-hour bars from April 21, 2021 and its events compared with the `ta` Python library's version of the same indicator (event counts and agreement only; no return, trade or profit figure was computed). Parabolic SAR agreed on 69% of events because `ta` checks the flip before applying Wilder's rule that the SAR may not enter the two previous bars' range; the lab's code applies the rule first, as Wilder wrote it. Renko agreed 100% once both used the same ATR start.
- No statistic of the three studies below (C1 to C3) has been computed. General knowledge only: US stocks rose a great deal over 2010 to 2026, the dollar rose in 2014 and 2015, the yen fell from 2021 to 2024.

### Part A: the "Ask Claude" lines (all 78)
- Each line is done as written, in entry order, with the lab's own prices where the line allows ("a series", "one futures series", "a table you provide"). Where the lab has no data (options, single stocks, bonds), the inputs are made up and labelled as such, or read from a public page and cited.
- Where a line says to refuse something (to pick k, a cutoff or z-score weights, or to invent a spread formula), the refusal is kept.
- These are calculations. They get no verdict and add no attempt.

### Part B: fourteen new screen triggers
- Files `triggers/ql_*.py`: `ql_ichimoku` (01), `ql_williams_r` (02 and 32, the same number), `ql_mfi` (04), `ql_heikin_ashi` (07), `ql_renko` (08, two box sizes), `ql_sma_cross` (21, 50 and 200 bars), `ql_ema_cross` (22), `ql_macd` (23), `ql_psar` (26), `ql_adx_donchian` (24 with 27's gate), `ql_keltner` (28), `ql_rsi14` (30), `ql_bollinger` (31), `ql_cci` (33). Each file states its formula, source and our choices.
- Judged by "Screen and confirm" unchanged: screen years April 21, 2021 to April 20, 2024; one confirm run per survivor on April 21, 2024 to April 20, 2026 against the rising survivor bar. Nothing new is added to those rules.
- Left out as repeats of registered triggers or ideas: 03 (`obv_divergence`), 06 (`pivot_support_resistance`), 24 alone (built-in `breakout`), 25 (`supertrend_flip`). Left out with no trigger: 05 Fibonacci (the page itself says the swing choice changes every level; no single definition, as on November 24, 2026).
- These triggers belong to a class the lab's notes call dead. They are added because Jeff asked for every entry to be run.

### Part C: three one-time studies
Daily close for every market below: the close of the 1-hour bar that starts at 15:00 New York time (ends 16:00). A day without that bar is skipped. Costs: each change in position weight pays twice the per-side cost in `costs.py` (the position-mode rule).

C1, Sell in May (entry 70).
- S&P 500: ratio-adjusted futures (`data_fut/SPX500_fut_1h_long_adj.csv.gz`) to March 2021, then the CFD (`data_new/SPX500_1h.csv.gz`) from May 2021. April 2021 (the join) and November 2026 (incomplete) are dropped. Monthly return: last daily close of the month to the last daily close of the next month. Months July 2010 to October 2026.
- In season: November to April. Out of season: May to October (the page's switch dates).
- Pass (all must hold): mean in-season month minus mean out-of-season month above zero, Welch t-stat 2.58 or more; the difference above zero in both data parts (futures months and CFD months).
- Also reported: the same for Nasdaq 100 and Dow (futures, then CFD) and the DAX (CFD only, May 2021 on); the switch rule (index in season, cash out of season) against buy and hold, net of two trades a year.

C2, volatility targeting (entry 51, Moreira and Muir).
- S&P 500 ratio-adjusted futures, daily returns June 2010 to April 20, 2021. Futures returns are excess returns, so no financing is added.
- Weight for the next day, set at the close: w = min(2, 0.15 / s), where s is the standard deviation of the last 21 daily returns times the square root of 252. Target 15% a year and cap 2 are our choices, fixed now. The unmanaged book holds w = 1.
- Test (theirs): regress the managed daily return on the unmanaged one; alpha with a Newey-West t-stat (10 lags).
- Pass (all must hold): alpha above zero with t 2.58 or more after costs; managed Sharpe ratio above unmanaged; alpha above zero at double cost; alpha above zero in 2010 to 2015 and in 2016 to 2021.
- Also reported: the same on Nasdaq 100 futures June 2010 to November 2026 (the Databento file from April 2021, returns across a contract change dropped); average weight, largest drawdown and Sharpe of both books.

C3, currency carry (entry 47, Koijen, Moskowitz, Pedersen and Vrugt).
- Five CME currency futures, all quoted in dollars per unit of foreign currency: euro, pound, Australian dollar, yen, Canadian dollar (`data_fut/<M>_fut_1h_long.csv.gz` and `_long_adj.csv.gz`), June 2010 to April 20, 2021.
- Carry, the paper's C = (S - F) / F with the expiring contract standing in for S: at each roll, C = (old contract / new contract) - 1, both closes from the last hour both traded (the import tool's own roll factor, recovered as the change in adjusted / as-traded price). Positive C pays a holder of the foreign currency. It is known at the roll and used from the next daily close until that currency's next roll.
- Rule (the page's: rank by carry, long high, short low): each day, rank the five by their latest carry; long the two highest, short the two lowest, the middle one flat. Leg size 1 / (standard deviation of its last 60 daily returns), scaled so the absolute weights add to 1; sizes are reset on the first daily close of each month and whenever the longs or shorts change.
- Daily P&L from ratio-adjusted futures returns. Costs on weight changes only, at the FX rate in `costs.py` (as for a CFD, which has no roll).
- Pass (all must hold): monthly book return above zero with a t-stat of 2.58 or more (months July 2010 to March 2021); above zero in July 2010 to December 2015 and in January 2016 to March 2021; above zero at double cost.
- Also reported: each currency's average carry; a time-series version (each currency long if its carry is above zero, short if below, same sizing).

### Part D: not registered
- 76, COT extreme: needs CFTC positioning data the lab does not hold, and the entry's own line says Claude must not pick the cutoff percentile. It runs only after Jeff writes a cutoff down, as a new registration.

### What a result means
- Part B: as for any trigger. Part C: PASS means one more look on bars not yet read for that rule (C1 and C2: none left for the S&P before 2010 in the lab, so a pass goes to Jeff as a finding, not to the book; C3: the lab's FX CFD bars from April 2021, with rates read from central banks, as a new registration). FAIL: not re-run with other settings.
- Each part runs once. The 2010 to 2021 futures stay unseen for every other rule.
