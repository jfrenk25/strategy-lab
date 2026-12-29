# Prediction lab rules

A second lab, kept apart from the trading lab in `lab/`. It asks whether prices on Kalshi's yes/no markets are fair, and whether any unfairness is large enough to trade after fees. Nothing here places trades.

Same habits as the trading lab: the rule is written before the data exists, each rule gets one run, every attempt is counted, and results are never tuned afterwards.

## Study 1: back the favourite (written November 20, 2026, before any Kalshi data was downloaded)

### Question
When a market is one day from closing and one side is priced between 80 and 95 cents, does buying that side make money after fees?

### Why it might
Research on betting markets often finds that favourites are slightly underpriced and long shots overpriced. If that holds on Kalshi, the favourite at 80 to 95 cents wins a little more often than its price says.

### Who would be losing
Buyers of cheap long-shot contracts, who pay too much for a small chance of a big payout.

### Sample
- Source: Kalshi's public API (`/markets` with status settled, and `/markets/candlesticks`).
- Markets settled in the most recent whole days that fit the download budget, at most 180 days back and not before Kalshi's historical cutoff.
- Yes/no markets only. Combination ("multivariate") markets are left out.
- The market was open for at least 48 hours and traded at least 500 contracts in total.
- It settled yes or no.

### The snapshot
- Taken from the last hourly candle that ends at or before 24 hours ahead of the market's close, and no earlier than 27 hours ahead.
- Uses that candle's closing bid and ask for YES. A market with no such candle, or with a missing bid or ask, is left out.

### The bet
- The favourite is the side whose mid price is 50 cents or more.
- Buying YES costs the YES ask. Buying NO costs one dollar minus the YES bid.
- A bet is placed only if the favourite's cost is between 0.80 and 0.95 and the bid-ask spread is 5 cents or less.
- One bet per event: the qualifying market with the highest total volume. This stops ten strike prices of one event counting as ten bets.
- The contract is held to settlement. It pays 1 dollar if the favourite wins and 0 if not.
- Fee per contract: 0.07 x cost x (1 - cost), charged on every bet. Kalshi waives or lowers this on some markets, so this is the cautious figure.

### Pass (all must hold)
1. At least 300 bets, spread over at least 60 different closing days.
2. Average profit per contract above zero, with a t-stat of 2.33 or more. The t-stat is computed on daily averages, one number per closing day, so that bets settling together count once.
3. Average profit above zero in the first half of the days and in the second half.
4. Average profit still above zero when every cost is made 1 cent worse.
5. Average profit still above zero after removing the single most profitable series.

### What a result means
- PASS: the rule goes to a forward watch on markets that settle after the download date. It is not a reason to trade yet.
- FAIL: the rule is rejected. It is not re-run with a different price band, horizon or filter on this data.

### The calibration table
- Alongside the test, the lab reports ten price buckets (0 to 10 cents, 10 to 20, and so on) with how often YES won in each.
- The table is a description only. Any new rule suggested by it counts as a new attempt and needs data from after the download date.

## Study 2: weather forecast vs price (written December 1, 2026, before any weather prices or outcomes were downloaded)

### Question
Kalshi's daily high-temperature brackets settle on one weather station's reading. The National Weather Service publishes a forecast for that same station, and the forecast says how sure it is. If the forecast, corrected by that station's own recent errors, gives a bracket a different chance than its price, can you make money after fees by taking the price, by resting an order at the forecast's price, or by selling brackets the forecast calls dead?

### Why it might
- People who trade these markets say the edge is pricing, not forecasting. Everyone can see the forecast, but prices still drift from what it implies, especially at the cheap brackets (Abomination81, ColdMath and WeatherEdgeFind; all claims, none verified).
- Research on Kalshi found cheap contracts overpriced in the Climate and Weather category too (Burgi, Deng and Whelan, data to April 2025).

### Who would be losing
- Takers who pay for brackets near the forecast at prices above their chance.
- Buyers of cheap brackets the forecast says almost cannot happen.

### What has been seen before writing this
- Field names and formats only:
  - Kalshi's list of weather series and their stated settlement sources.
  - The six markets of one NYC event (Nov 30, 2026): the strike types and their wording.
  - One market's rules text, one hourly candle and one trade, used to learn the field names.
  - Kalshi's historical cutoff (October 2, 2026).
  - The columns of the National Blend of Models station forecast and of Iowa State's daily climate reports, for the latest run at two stations.
- No price was compared with any outcome. No forecast was compared with any outcome or any price.
- The idea comes from the December 1 research note (`claude/prediction-markets-research-2026-12-01.md` in the project), which quotes traders' claims about weather bots.

### Sample
- **Series:** every daily high-temperature series in Kalshi's Climate and Weather category whose market rules name a US National Weather Service climate station by its CLI code (for example CLINYC). This takes in the older NWS-settled series and the newer series that settle on The Weather Company's report of the same station. Left out: international cities, the national series (HIGHUS, KXHIGHUS) and Death Valley.
- **Station:** "K" plus the three letters after "CLI" in the market's rules (CLINYC is KNYC). A market whose rules name no CLI code is left out.
- **Amendment (December 1, 2026, before any prices or outcomes were downloaded).**
  - **Why:** the first download of the market list showed that Kalshi's rules carry a CLI code only from about August 2026. Older markets name the station by place, for example "Central Park, New York". Read literally, the rule above would drop everything before August 2026.
  - **New rule:** a market without a code takes the station that the same series names by code in its other markets. Failing that, it takes the station in the series' NWS settlement link (issuedby=XXX).
  - **Check:** every place name is checked by hand against its station, and the mapping is listed in the journal. A series whose place names don't match its station is left out.
  - **Only seen:** market counts by series and two rules texts.
- **Period:** events dated January 1, 2025 through November 29, 2026.
- **Markets:** binary markets that settled yes or no.

### The snapshot
- **Time:** 10:00 local clock time in the station's city on the event day.
- **Quote:** the hourly candle that ends at 10:00 local. It uses that candle's closing YES bid and YES ask.
- **Kept only if:** the bid is above 0, the ask is below 1, and the ask minus the bid is at most 10 cents.

### The forecast's chance (q)
- **Forecast run:** the latest National Blend of Models station run (NBS, from Iowa State's archive) issued at least 2 hours before the snapshot. That run was published before the snapshot.
- **Forecast high (f):** that run's max-temperature value for the event day. That is the TXN value valid at 00:00 UTC on the next day.
- **Correction:** for the same station, take the 365 event days before this one. Apply the same run rule to each of them, and compare each forecast with that day's official high from Iowa State's archive of NWS Daily Climate Reports.
  - Bias b = the average error (high minus forecast).
  - Spread s = the standard deviation of those errors.
  - At least 120 of those 365 days must have both numbers, or the market is left out.
  - Nothing from the event day or later is used.
- **The chance:** the high is treated as a normal curve with centre f + b and width max(s, 1.0°F), rounded to whole degrees.
  - "X° or below": q = Φ((X + 0.5 − centre) / width)
  - "X° to Y°": q = Φ((Y + 0.5 − centre) / width) − Φ((X − 0.5 − centre) / width)
  - "X° or above": q = 1 − Φ((X − 0.5 − centre) / width)

### Fees
- Taker fee per contract: 0.07 × price × (1 − price).
- Maker fee: 0. Kalshi's fee schedule of July 7, 2026 charges makers only on the series it lists, and no weather series is listed. That this held for all of 2025 is an assumption, which check 4 below tests.

### Rule 2a: take the price (attempt 2)
- Buy YES at the ask if q − ask − fee ≥ 0.05.
- Buy NO at (1 − bid) if (1 − q) − (1 − bid) − fee ≥ 0.05.
- At most one side per market. Hold to settlement.

### Rule 2b: rest an order at the forecast's price (attempt 3)
- **The orders:** at the snapshot, place a YES bid at q − 0.05 and a NO bid at (1 − q) − 0.05, both rounded down to the cent.
  - A YES bid is placed only if it is at least 1 cent and below the current ask, so it rests.
  - A NO bid is placed only if it is at least 1 cent and below (1 − bid).
  - Both orders are cancelled at 12:00 local.
- **Fills** (as if last in the queue): an order fills only if a trade goes through its price before 12:00 local.
  - The YES bid fills if a trade where the taker sold YES or bought NO prints at a YES price below the bid.
  - The NO bid fills if a trade where the taker bought YES or sold NO prints at a NO price below the bid.
  - One contract per fill. Hold to settlement.

### Rule 2c: sell dead brackets (attempt 4)
- Buy NO at (1 − bid) if q ≤ 0.02 and (1 − bid) is between 0.90 and 0.98.
- Fee as a taker. Hold to settlement.

### Profit per contract
- **Taker:** a win pays 1 − cost − fee. A loss costs cost + fee.
- **Maker:** a win pays 1 − order price. A loss costs the order price.

### Pass (each rule separately, all must hold)
1. **Enough bets:** at least 300 bets (fills for 2b) on at least 60 different event days.
2. **Average profit above zero, with a t-stat of at least:**
   - 2.58 for 2a (attempt 2)
   - 2.71 for 2b (attempt 3)
   - 2.81 for 2c (attempt 4)
   
   The t-stat is computed on daily averages, one number per event day across all cities.
3. **Both halves:** average profit above zero in the first half of the event days and in the second half.
4. **Worse costs:** average profit still above zero when every cost is 1 cent worse. For 2b, each fill costs 1 cent more.
5. **Without the best city:** average profit still above zero after removing the single most profitable city.

### What a result means
- **PASS:** the rule goes to a forward watch on events after November 29, 2026. It is not a reason to trade yet.
- **FAIL:** the rule is rejected. It is not re-run with another snapshot time, threshold, error window or order lifetime on this data.

### Reported alongside, not part of the verdict
- How often each band of q came true (calibration), the same for the market's mid price, and the Brier score of each. This shows whether the corrected forecast beats the market on accuracy.
- Bets by city.
- The longest losing run, and the worst drop in cumulative profit, in contracts.
- Rule 2b with Kalshi's standard maker fee (0.0175 × price × (1 − price)) charged anyway.

### Checks
- **Before the run, on made-up data:**
  - Hand-built cases for each strike type, the fee, the run choice and both fill rules.
  - A market whose prices equal the true chances. Takers should lose about the fee, and nothing should pass.
  - A market with a planted mispricing. Rule 2a should find it.
- **Look-ahead checks:**
  - The run used must be issued at or before the snapshot minus 2 hours.
  - The error window must end the day before the event.
  - The candle used must end at the snapshot.
- **After the run:** every bet and fill rebuilt by a separately written second program and compared.

### Expected result, stated up front (a theory)
- The market already prices the public forecast. Rule 2a fails after fees.
- Rule 2b looks better on average, but fills will come mostly when the price moves against the order (adverse selection), and it fails.
- Rule 2c makes money on most days, then gives a lot of it back on a few. It has the best chance of the three but probably falls short of 2.81.

### Not modelled
- How much size the quote could fill. It uses 1 contract.
- Queue position beyond "last in line".
- For the newer series, gaps between The Weather Company's reported high and the NWS climate report used to correct the forecast.
- Days when settlement was delayed or revised.

## Study 3: afternoon airport readings vs price (written December 1, 2026, before any afternoon prices or airport readings were downloaded)

### Question
By 3 p.m. local, the airport has reported its temperature every hour since midnight. Those readings already rule out some brackets and make others more or less likely. Does the 3 p.m. price lag what the readings say, by enough to make money after fees?

### Why it might
- Weather traders say the money is in reacting to live airport readings faster than other traders (Abomination81, ColdMath and WeatherEdgeFind; claims, not verified).
- In Study 2 the 10 a.m. price beat a forecast made about 8 hours earlier. The fair next test uses readings as fresh as the price.

### Who would be losing
- Traders whose orders still rest after the readings have moved.
- People who misjudge how much warmer the rest of the afternoon can get.

### What has been seen before writing this
- **All of Study 2:** its 10 a.m. prices, its 10:00 to 12:00 trades, the NBM runs and official highs from January 2024 to November 2026, the settlement check and Study 2's results.
- **Market times:** the open and close times in the market list. Every market is open at 15:00 local on its event day and closes 8 to 10 hours later.
- **Not seen:** no price after 12:00 local and no airport reading has been downloaded or looked at.
- **Where the idea comes from:** traders' claims about weather bots, and the theory at the end of Study 2's write-up.

### Sample
- The same markets as Study 2: 55,528 binary daily-high markets in 25 series at 24 stations, events January 1, 2025 through November 29, 2026.
- The same station mapping, and strikes read from the ticker where the archive left them blank, as logged in the journal on December 1, 2026.

### The snapshot
- **Time:** 15:00 local clock time on the event day.
- **Quote:** the hourly candle that ends at 15:00 local. It uses that candle's closing YES bid and YES ask.

### The readings
- **Source:** Iowa State's archive of the station's routine and special METAR reports.
- **Temperature:** from each report's T-group (tenths of a degree Celsius), converted to °F and rounded to the nearest whole degree. Reports without a T-group are skipped.
- **Day:** the official climate day starts at midnight local standard time. During daylight saving time that is 1:00 a.m. on the clock.
- **Cutoff:** reports valid at or before 14:55 local.
- **High so far (M):** the highest reading from the start of the climate day to the cutoff.
- **Latest (C):** the last reading at or before the cutoff. It must be valid within 90 minutes of the cutoff, or the market is left out.
- **Forecast (F):** Study 2's forecast high, with the run issued at least 2 hours before 15:00 local: the latest NBM run by 13:00 local that gives a max for the event day.

### Rule 3a: price vs the readings (attempt 5)
- **Remaining rise:** R = the official high minus M.
- **Groups:** each station-day falls in one of 12 groups, by:
  - how far the latest reading is below the high so far: M − C = 0, 1 to 2, or 3 or more;
  - how far the forecast is above it: F − M = 0 or less, 1 to 2, 3 to 4, or 5 or more.
- **Chance of each rise:** P(R = r) is the share of days in the event day's group that had R = r.
  - The days used are the 365 days before the event day, at all 24 stations, with the same 15:00 readings.
  - Only days with all four numbers (M, a fresh C, F and the official high) count.
  - At least 50 such days in the group, or the market is left out.
- **The chance (q):** the sum of P(R = r) over every r for which a high of M + r makes the bracket's YES win.
- **The bet:** as in 2a.
  - Buy YES at the ask if q − ask − fee ≥ 0.05.
  - Otherwise buy NO at (1 − bid) if (1 − q) − (1 − bid) − fee ≥ 0.05.
  - Only if the bid is above 0, the ask is below 1 and the spread is at most 10 cents. At most one side per market. Hold to settlement.

### Rule 3b: brackets the readings have already decided (attempt 6)
- **Decided:** the high so far settles the bracket by itself.
  - YES can't win: the bracket's top is below M. That is "X° or below" with X < M, or "X° to Y°" with Y < M.
  - YES has already won: "X° or above" with M ≥ X.
- **The bet:** take the side that has won (NO at 1 − bid, or YES at the ask) if it costs 97 cents or less.
  - There is no spread limit; the side taken just needs a price.
  - Taker fee. Hold to settlement.

### Fees and profit
- As in Study 2. Taker fee per contract: 0.07 × price × (1 − price). A win pays 1 − cost − fee, and a loss costs cost + fee.

### Pass (each rule separately, all must hold)
1. **Enough bets:** at least 300 bets on at least 60 different event days.
2. **Average profit above zero, with a t-stat of at least:**
   - 2.88 for 3a (attempt 5)
   - 2.94 for 3b (attempt 6)

   The t-stat is computed on daily averages, one number per event day across all cities.
3. **Both halves:** average profit above zero in the first half of the event days and in the second half.
4. **Worse costs:** average profit still above zero when every cost is 1 cent worse.
5. **Without the best city:** average profit still above zero after removing the single most profitable city.

### What a result means
- **PASS:** the rule goes to a forward watch on events after November 29, 2026. It is not a reason to trade yet.
- **FAIL:** the rule is rejected. It is not re-run with another snapshot time, grouping, threshold or cutoff on this data.

### Reported alongside, not part of the verdict
- How often each band of q came true, the same for the 15:00 mid price, and the Brier score of each.
- How many brackets were already decided at 15:00, and what they were priced at.
- Bets by city.
- The longest losing run, and the worst drop in cumulative profit, in contracts.

### Checks
- **Before the run, on made-up data:**
  - Hand-built cases for the T-group (including below freezing), the start of the climate day in winter and summer, the cutoff, the 90-minute freshness, the groups and their 365-day window, each strike type and the fee.
  - The chances across one event's brackets add up to 1.
  - A market whose prices equal the true chances: takers should lose about the fee, and nothing should pass.
  - A market with stale prices on decided brackets: rule 3b should find them.
- **Look-ahead checks on the real data:**
  - No reading after the cutoff.
  - No day on or after the event day in the 365-day window.
  - The candle used ends at 15:00 local.
  - The forecast run is issued by 13:00 local.
- **After the run:** every bet rebuilt by a separately written second program and compared.

### Expected result, stated up front (a theory)
- Rule 3a fails. Traders and bots watch the same readings, and the 3 p.m. price already reflects them.
- Rule 3b fails for lack of bets. Decided brackets get repriced to a cent or two within minutes of the reading.

### Not modelled
- How much size the quote could fill. It uses 1 contract.
- The 5-minute readings (HFMETAR) that some traders use. They arrive faster than the hourly reports.
- For the newer series, gaps between The Weather Company's reported high and the NWS climate report.

## Study 4: options-implied price vs Kalshi's daily crypto markets (written December 1, 2026, before any Kalshi crypto price or outcome was downloaded)

### Question
Kalshi's daily 5 p.m. ET markets ask whether bitcoin or ether will be above a strike. The options market publishes how big a move it expects (Deribit's volatility index, DVOL). If a price built from that expected move and from how big moves have really been gives a strike a different chance than Kalshi's price, can you make money after fees by taking the price, or by selling strikes that are far out of reach?

### Why it might
- Traders say crypto bots make money pricing Kalshi and Polymarket crypto targets from options, buying YES near the price and NO on far targets (helicerat0x; a claimed $3.1M crypto bot; claims, none verified).
- Research on Kalshi found cheap contracts overpriced across categories (Bürgi, Deng and Whelan).

### Who would be losing
- Buyers of far-away strikes at a few cents, if those strikes are priced above their chance.
- Takers who pay a price that ignores what the options market expects.

### What has been seen before writing this
- **Kalshi:** the list of crypto series and how their markets are built: strike types, strikes per event, open and close times, and how far back the 5 p.m. events go. No price or outcome.
- **Deribit and Coinbase:** the format of DVOL and of hourly candles, for June 1, 2023 only, a day this study doesn't use.
- **Where the idea comes from:** the December 1 research note (`claude/prediction-markets-research-2026-12-01.md` in the project).

### Sample
- **Series:** KXBTCD (bitcoin) and KXETHD (ether), "above $X" markets.
- **Events:** only the 5 p.m. ET event of each day. It opens at 5 p.m. ET the day before and settles on the 60-second average of CF Benchmarks' index before 5 p.m. ET.
- **Period:** events January 1, 2025 through November 30, 2026.
- **Markets:** binary markets that settled yes or no. The range series (KXBTC, KXETH) are left out: their brackets are built from the same strikes, so including them would count the same prices twice.

### The snapshot
- **Time:** 12:00 ET on the event day, 5 hours before settlement.
- **Quote:** the hourly candle that ends at 12:00 ET. It uses that candle's closing YES bid and YES ask.

### The chance (q)
- **Price now (S):** Coinbase's BTC-USD or ETH-USD hourly candle that ends at 12:00 ET, its close.
- **Expected move (v):** Deribit's DVOL for the coin, the hourly bar that ends at 12:00 ET, its close, divided by 100.
- **Past moves:** for each of the 365 days before the event day, with the same coin:
  - z = ln(Coinbase close at 17:00 ET ÷ Coinbase close at 12:00 ET) ÷ that day's v.
  - A day counts only if all three numbers exist. At least 300 such days, or the market is left out.
- **The chance:** for strike K, q = the share of those past days with z above ln(K ÷ S) ÷ v.
- So the size of today's expected move comes from the options market, and the shape of the moves (fat tails included) comes from the past year.

### Rule 4a: take the price (attempt 7)
- Buy YES at the ask if q − ask − fee ≥ 0.05.
- Otherwise buy NO at (1 − bid) if (1 − q) − (1 − bid) − fee ≥ 0.05.
- Only if the bid is above 0, the ask is below 1 and the spread is at most 10 cents. At most one side per market. Hold to settlement.

### Rule 4b: sell far-away strikes (attempt 8)
- Buy NO at (1 − bid) if q ≤ 0.02 and (1 − bid) is between 0.90 and 0.98.
- Taker fee. Hold to settlement.

### Fees and profit
- **Taker fee per contract:** 0.07 × price × (1 − price). This is the standard rate. Kalshi lowers it on some markets, so it's the cautious figure.
- **Profit:** a win pays 1 − cost − fee, and a loss costs cost + fee.

### Pass (each rule separately, all must hold)
1. **Enough bets:** at least 300 bets on at least 60 different event days.
2. **Average profit above zero, with a t-stat of at least:**
   - 2.98 for 4a (attempt 7)
   - 3.02 for 4b (attempt 8)

   The t-stat is computed on daily averages, one number per event day across both coins.
3. **Both halves:** average profit above zero in the first half of the event days and in the second half.
4. **Worse costs:** average profit still above zero when every cost is 1 cent worse.
5. **Without the best coin:** average profit still above zero after removing the more profitable of the two coins.

### What a result means
- **PASS:** the rule goes to a forward watch on events after November 30, 2026. It is not a reason to trade yet.
- **FAIL:** the rule is rejected. It is not re-run with another snapshot time, volatility measure, window or threshold on this data.

### Reported alongside, not part of the verdict
- How often each band of q came true, the same for the 12:00 mid price, and the Brier score of each.
- Bets by coin.
- The longest losing run, and the worst drop in cumulative profit, in contracts.

### Checks
- **Before the run, on made-up data:**
  - Hand-built cases for the snapshot and settlement hours in winter and summer, the candle times, z, the 365-day window and its 300-day minimum, q for a strike, the fee and both rules.
  - A market whose prices equal the true chances: takers should lose about the fee, and nothing should pass.
  - A market with planted mispricing: both rules should find it.
- **Look-ahead checks on the real data:**
  - The Kalshi candle, the Coinbase close and the DVOL bar all end at 12:00 ET.
  - No past day on or after the event day.
- **After the run:** every bet rebuilt by a separately written second program and compared.

### Expected result, stated up front (a theory)
- Rule 4a fails. Kalshi's crypto markets are quoted by bots that price off the options market already.
- Rule 4b fails. Far strikes sit at a cent or two, so few bets qualify. Where they do, the price already allows for crypto's fat tails.

### Not modelled
- How much size the quote could fill. It uses 1 contract.
- The gap between Coinbase's price and CF Benchmarks' index. It is small next to a 5-hour move.
- DVOL is a 30-day measure. Scaling the past moves by it allows for that on average, but not day by day.

## Study 5: the far-strike rule on new markets and new days (written December 1, 2026, before any range-market price or any later event was downloaded)

### Question
Rule 4b (buy NO at 90–98¢ when the options-based chance is 2% or less) made +1.9¢ a contract on Kalshi's "above $X" markets but fell just short of its bar (t = 2.85, bar 3.02). Does the same rule, unchanged, hold up on markets and days the lab hasn't looked at?

### Why it might
- In Study 4, Kalshi's noon prices sat too close to 50¢. Strikes priced 0–10¢ came true 1.5% of the time, at 4.1¢ on average.
- This is the favourite-longshot bias found across Kalshi (Bürgi, Deng and Whelan) and in prediction markets generally (Le 2026).

### What has been seen before writing this
- All of Study 4, including its calibration table, which is where this idea comes from.
- The structure of the range markets from the format probes (brackets plus a tail at each end, 40 to 80 markets per 5 p.m. event). No range-market price or outcome.

### Two tests
- **5a, same period, new markets (attempt 9):**
  - Kalshi's bitcoin and ether range markets (KXBTC, KXETH), the 5 p.m. ET event of each day, events January 1, 2025 through November 30, 2026.
  - Study 4 left these out, so none of their prices have been seen.
  - This tests whether the pattern holds beyond one market type. Being the same period, it can't show whether the pattern lasts.
- **5b, new days (attempt 10):**
  - Both the "above" markets (KXBTCD, KXETHD) and the range markets (KXBTC, KXETH), 5 p.m. ET events from December 2, 2026 on.
  - It runs once, at the first month-end where it has at least 300 bets on at least 60 event days. Counting bets uses prices and the chance only, never outcomes.

### The rule (exactly as 4b)
- **Snapshot:** 12:00 ET on the event day; the hourly candle that ends at 12:00 ET, its closing YES bid.
- **The chance (q):** as in Study 4, from Coinbase's noon price, DVOL at noon and the same coin's moves over the 365 days before (at least 300 days).
  - "Above X": q = share of past z above ln(X ÷ S) ÷ v.
  - "Below X": q = share of past z below ln(X ÷ S) ÷ v.
  - "Between L and H": q = share of past z from ln(L ÷ S) ÷ v to ln(H ÷ S) ÷ v.
- **The bet:** buy NO at (1 − bid) if q ≤ 0.02 and (1 − bid) is between 0.90 and 0.98. Taker fee 0.07 × price × (1 − price). Hold to settlement.
- **Strikes the archive left blank** are read from the ticker, as in Study 4 ("B52050" is the bracket centred on 52,050, with the event's bracket width; "T…" is a tail at that end).

### Pass (each test separately, all must hold)
1. At least 300 bets on at least 60 different event days.
2. Average profit above zero, with a t-stat of at least 3.06 for 5a (attempt 9) and 3.09 for 5b (attempt 10). The t-stat is computed on daily averages, one number per event day.
3. Average profit above zero in the first half of the event days and in the second half.
4. Average profit still above zero when every cost is 1 cent worse.
5. Average profit still above zero after removing the more profitable of the two coins.

### What a result means
- **5a PASS:** the pattern isn't limited to one market type. It doesn't replace 5b.
- **5b PASS:** the rule held up on events after it was written down. That is the lab's standard for considering real trades, at small size.
- **FAIL:** the test is rejected and not re-run with other settings on that data.

### Reported alongside, not part of the verdict
- How often each band of the noon mid price came true, for the range markets.
- Bets by coin and, for 5b, by market type.
- The longest losing run, and the worst drop in cumulative profit, in contracts.

### Checks
- **Before the run, on made-up data:** hand-built cases for bracket strikes read from tickers, q for a bracket and each tail, and the rule; a fair-price world where nothing passes; a planted world where the rule finds the overpricing.
- **On the real data:** strikes from tickers against the strike fields; Kalshi's result against Coinbase's 17:00 price; candles, prices and DVOL all ending at 12:00 ET; the 365-day window ending the day before.
- **After the run:** every bet rebuilt by a separately written second program.

### Expected result, stated up front (a theory)
- 5a: the longshot pattern shows in the range markets too, but +1 to 2¢ a contract is small next to the noise, so it falls short of 3.06.
- 5b: open.

### Not modelled
- As in Study 4: size at the bid, the Coinbase vs CF Benchmarks gap, and DVOL being a 30-day measure.
- Kalshi rounds each order's fee up to the cent, which matters for one-contract orders at 2–3¢.

## Study 6: the Weather Edge Finder scanner, rebuilt (written December 4, 2026, before any HRRR forecast, NBM temperature curve, or 09:00 or 12:00 price was downloaded)

### Question
Weather Edge Finder (weatheredgefinder.com, $99.99 a month) sells a scanner for Kalshi's temperature markets. Its user guide (version 3, April 2026) says it blends NWS and HRRR forecasts, weights them by each city's past accuracy, adjusts for "pace" (the live airport reading against the forecast's hourly curve, with a sensitivity set per city) and flags brackets where its chance differs from the price. Rebuilt from that description, would following its flags make money after fees?

### Why it might
- Weather Edge Finder claims "a 9 month track record of statistical edge in temperature markets" (a claim, not verified).
- It adds three things Studies 2 and 3 didn't have: HRRR, a forecast model rerun every hour; per-city weights, bias and pace sensitivity; and three looks a day.

### Who would be losing
- Traders who price brackets from a morning forecast or a phone app, and don't update for the latest HRRR run or the live readings.

### What has been seen before writing this
- **All of Studies 2 and 3:** the 10:00 and 15:00 prices, the 10:00 to 12:00 trades, the NBM max temperatures, the official highs, the METAR readings from January 2024 to November 2026, and their results.
- **Weather Edge Finder's own material:** its user guide, website, learning articles and Discord channels.
- **Its builder's Polymarket record:** 155 markets from June 16 to July 15, 2026, −$336 on $5,481 staked (−6.1%).
- **A format probe** (GitHub job 47415479538): station coordinates, one NBM bulletin and four HRRR fields, all from June 1, 2023, a day this study never uses.
- **Not seen:** no HRRR forecast, no NBM 3-hourly temperature, and no price at 09:00 or 12:00 local from the study period has been downloaded.

### Sample
- The same markets as Studies 2 and 3: 55,528 daily-high markets in 25 series at 24 stations, events January 1, 2025 through November 29, 2026.

### Snapshots
- **Times:** 09:00, 12:00 and 15:00 local clock time on the event day. The user guide names these as the three times the scanner records each day.
- **Quote:** the hourly candle that ends at the snapshot, its closing YES bid and YES ask. The 15:00 candles are Study 3's.

### Readings (as in Study 3, at each snapshot)
- **Cutoff:** reports valid at or before 5 minutes before the snapshot (08:55, 11:55, 14:55).
- **High so far (M)** and **latest reading (C)** in the climate day, as in Study 3. C must be within 90 minutes of the cutoff, or the market is left out at that snapshot.

### The two forecasts
- **HRRR:**
  - **Run:** the HRRR run made 2 hours before the snapshot. If it is missing an hour needed below, the run made 3 hours before, then 4, as long as it reaches the end of the climate day.
  - **Value:** its 2 m temperature at the grid point nearest the station, in °F, one value per hour.
  - **X:** its highest value from the snapshot time to the end of the climate day.
  - **E:** its value at the snapshot time.
- **NBM, standing in for the NWS forecast** (the NWS starts its forecast from NBM):
  - **Run:** the latest NBM short-range (NBS) run issued at least 2 hours before the snapshot that has 3-hourly temperatures both at or before the snapshot time and after it.
  - **X:** that run's max temperature for the event day (valid 00 UTC the next day, as in Studies 2 and 3).
  - **E:** that run's temperature at the snapshot time, in a straight line between the 3-hourly values on either side.
  - **Amendment (December 4, 2026, after the download, before any run).**
    - **Why:** the data checks showed that NBM runs made at 13 and 19 UTC don't list the same day's max temperature; their first max is the next day's. Read literally, the run rule above picks those runs at most 15:00 snapshots and at 12:00 in the West, so the NBM leg was missing on 6,076 of 18,960 station-days at 12:00 and 13,920 at 15:00.
    - **New rule:** the latest NBS run issued at least 2 hours before the snapshot that has 3-hourly temperatures on both sides of the snapshot time and a max temperature for the event day. At most afternoon snapshots that is the 07 UTC run.
    - **Only seen:** input counts by snapshot, the age of the NBM runs, which runs list a max for which day, and HRRR's and NBM's temperature at the snapshot against the reading at the snapshot. No price was compared with any outcome, and no forecast with any outcome.

### Pace, per-city weights and bias
- **Pace:** for each source, the source's high is F(k) = the larger of M and X + k × (C − E), where k is the pace sensitivity.
- **Fitting:** for each station, snapshot time and source, on the 90 days before the event day:
  - The days used are those with every input: M, a fresh C, both sources and the official high H.
  - At least 60 such days, or the market is left out at that snapshot.
  - For each k in {0, 0.25, 0.5, 0.75, 1}: bias b(k) = the average of F(k) − H, and error e(k) = the average of (F(k) − b(k) − H)².
  - k is the value with the smallest e(k), the smaller k on a tie. The source's forecast is F(k) − b(k).
- **Blend:** the two sources' forecasts, weighted by 1 ÷ e, give the centre μ.
- **Spread σ:** the root mean square of (blend − H) over the same 90 days, using the same k, b and weights, and at least 0.5°F.

### The chance (q)
- The official high H is a whole degree and can't be below M.
- P(H = h) is proportional to Φ((h + 0.5 − μ) ÷ σ) − Φ((h − 0.5 − μ) ÷ σ), for h from M up, scaled so the total is 1.
- q = the sum of P(H = h) over every h for which YES wins.

### Rule 6a: follow every flagged bet (attempt 11)
- At each snapshot, for each market with a usable quote (bid above 0, ask below 1, ask above bid, spread at most 10 cents):
  - Buy YES at the ask if q − ask − fee ≥ 0.05.
  - Otherwise buy NO at (1 − bid) if (1 − q) − (1 − bid) − fee ≥ 0.05.
- At most one side per market per snapshot. A market can be bet again at a later snapshot, as someone following the scanner would. Hold to settlement.

### Rule 6b: the builder's own way (attempt 12)
- As 6a, but only at 12:00 and 15:00, and only bets that cost 20 to 50 cents.
- From the builder's posts in the Discord: "I do slightly better after 11 am in a cities local time" and "20-50c range is my sweet spot."

### Fees and profit
- As in Studies 2 and 3. Taker fee per contract: 0.07 × price × (1 − price). A win pays 1 − cost − fee, and a loss costs cost + fee.

### Pass (each rule separately, all must hold)
1. **Enough bets:** at least 300 bets on at least 60 different event days.
2. **Average profit above zero, with a t-stat of at least:**
   - 3.12 for 6a (attempt 11)
   - 3.14 for 6b (attempt 12)

   The t-stat is computed on daily averages, one number per event day across all cities and snapshots.
3. **Both halves:** average profit above zero in the first half of the event days and in the second half.
4. **Worse costs:** average profit still above zero when every cost is 1 cent worse.
5. **Without the best city:** average profit still above zero after removing the single most profitable city.

### What a result means
- **PASS:** the rule goes to a forward watch on events after November 29, 2026. It is not a reason to trade yet, or to pay for the tool.
- **FAIL:** the rule is rejected. It is not re-run with other snapshot times, windows, k values, edges or price ranges on this data.

### Reported alongside, not part of the verdict
- How often each band of q came true, the same for the mid price, and the Brier score of each, at each snapshot.
- The average miss against the official high at each snapshot: HRRR alone (the larger of M and X), NBM alone (the larger of M and X), and the blend.
- Bets by snapshot, side, city, cost band, and edge band: 5–10, 10–20 and 20+ cents. The edge bands stand in for the scanner's S, A and B grades, whose cutoffs it doesn't publish.
- The longest losing run, and the worst drop in cumulative profit, in contracts.

### Checks
- **Before the run, on made-up data:**
  - Hand-built cases for the HRRR run and its fallbacks, the end of the climate day in winter and summer, the NBM run choice and its interpolation, the k search, bias, weights, the spread floor, each strike type and the fee.
  - The chances across one event's brackets add up to 1, with no weight below M.
  - A market priced at the model's own chances: takers should lose about the fee, and nothing should pass.
  - A market priced from a worse forecast: rule 6a should find the gap.
- **Look-ahead checks on the real data:**
  - Every HRRR run used was made at least 2 hours before its snapshot, and every NBM run issued at least 2 hours before.
  - No reading after the cutoff, and no window day on or after the event day.
  - Each candle ends at its snapshot.
- **After the run:** every bet rebuilt by a separately written second program and compared.

### Expected result, stated up front (a theory)
- Rule 6a fails. In Studies 2 and 3 the 10:00 and 15:00 prices beat NBM and a model built from the readings, and traders and bots watch HRRR too.
- Rule 6b fails. The builder's own Polymarket bets lost the most in this price range.

### Not modelled
- The scanner's exact formulas, its grade cutoffs, and any change made to it during 2026.
- The NWS point forecast itself (NBM stands in for it), and GFS and ECMWF, which the website mentions.
- Daily low markets, and Polymarket.
- How much size the quote could fill. It uses 1 contract.

## Study 7: resting orders on Kalshi's 15-minute bitcoin markets (written December 16, 2026, before any study-period price, trade or outcome was downloaded)

### Question
An X post (@0xKorens, December 16, 2026) describes a Polymarket bot that made about $14,000 in a month by resting small limit orders in 5- and 15-minute crypto rounds, with 70% of its money on sides priced 60 cents or more. Kalshi runs the same kind of market (KXBTC15M: will bitcoin's average over the last minute be at or above its average 15 minutes earlier) and charges resting orders nothing. Do resting buyers of the favourite make money there, as a group, and would a newcomer at the back of the queue?

### Why it might
- Takers pay a fee and cross the spread. Research on Kalshi found makers do better than takers (Burgi, Deng and Whelan, data to April 2025), though both lost on average.
- Favourites have tended to be slightly underpriced on Kalshi.

### Who would be losing
- Takers who sell the favourite, or buy the long shot, in a hurry.

### What has been seen before writing this
- **The post, and the wallet's public Polymarket page** (profit totals only). The post gives no entry rule. Its own diagram says "Exact signal: UNKNOWN".
- **A format probe** (GitHub job 49853048974):
  - The series' fee type is "quadratic", multiplier 1, with no fee changes on record, so makers pay nothing.
  - Market counts and average contracts per month, and the trade counts of eight markets.
  - Field names. Through a masking slip, one minute's quotes in two markets were also printed, from March 1 and October 1, 2026. Both days are left out of the study. No outcome was shown.
- No price was compared with any outcome.

### Sample
- **Series:** KXBTC15M only.
- **Period:** markets closing January 1 through December 15, 2026 (UTC dates), leaving out March 1 and October 1.
- **Half of the markets,** to keep the download reasonable: those where the first byte of SHA-256(ticker) is even.
- **Kept only if:** settled yes or no, and open for exactly 15 minutes.
- **Trades:** every trade from open to close, except block trades.

### Rule 7a: all resting buyers of the favourite (attempt 13)
- Each trade has a taker and a resting order. If the taker's side is YES, the resting order bought NO at the NO price. If the taker's side is NO, it bought YES at the YES price.
- Take every trade where the resting side's price is 60 cents or more.
- Profit per contract = 1 − price if that side won, or −price if it lost. No fee.
- Daily number: the day's total profit divided by the day's total contracts.
- This measures the group. It is not something one trader could do.

### Rule 7b: a newcomer at the back of the queue (attempt 14)
- **Decision times:** 1, 2, 3 ... 13 minutes after the open. The last order is cancelled 14 minutes in, before the final minute that sets the result.
- **Quote:** the one-minute candle that ends at that moment, its closing YES bid and YES ask. The NO bid is 1 − the YES ask.
- **Usable only if:** the YES bid is above 0, the YES ask is below 1, the ask is above the bid, and the spread is at most 5 cents.
- **Order:** if either side's bid is between 60 and 95 cents, rest 1 contract on that side at that bid.
- **Fill, as if last in the queue:** it fills only if a trade goes through its price, meaning a taker sells that side at a price below the order. Only trades from 1 second after the decision time until the next decision time count. Otherwise it is cancelled.
- **One fill per market.** After a fill, no more orders. Hold to settlement.
- **Profit:** 1 − price on a win, −price on a loss. No fee.

### Pass (each rule separately, all must hold)
1. At least 300 bets (markets with a qualifying trade for 7a, fills for 7b) on at least 60 different days.
2. Average profit above zero, with a t-stat of at least 3.17 for 7a (attempt 13) and 3.19 for 7b (attempt 14). The t-stat is computed on daily numbers, one per day.
3. Average profit above zero in the first half of the days and in the second half.
4. Average profit still above zero when every price is 1 cent worse.
5. Average profit still above zero after removing the most profitable calendar month.

### What a result means
- **7b PASS:** the rule goes to a forward watch on markets closing after December 15, 2026. It is not a reason to trade yet.
- **7a PASS, 7b FAIL:** resting orders make money for those near the front of the queue, but not for a newcomer. The idea closes unless there is a way to be fast.
- **Both FAIL:** the idea is closed.
- Neither rule is re-run with other prices, times, spreads or fill rules on this data.

### Reported alongside, not part of the verdict
- 7b with the kindest fill, as if first in the queue: a trade at the order's price or lower fills it.
- Group profit for resting orders in every 5-cent price band, and by first, middle and last five minutes.
- Both rules by month, and the share of 7b orders that fill.
- The worst drop in cumulative profit for 7b, in contracts.

### Checks
- **Before the run, on made-up data:** hand-built cases for who holds which side, each edge of the price band, the fill rules, the 1-second delay, the one-fill limit, and the final minute. A fair-price world where nothing passes, and a planted world where both rules find the edge.
- **On the real data:** candle and trade counts, no trade outside its market's window, every candle ending on a decision time, and traded contracts against Kalshi's own volume.
- **After the run:** every 7b fill and 7a daily number rebuilt by a separately written second program. On 30 random markets, the reduced data is rebuilt from the raw trades.

### Expected result, stated up front (a theory)
- 7a: small, between −1 and +1 cent a contract.
- 7b: fails. Back-of-queue orders fill mostly when the price is moving against them.

### Not modelled
- The bot's real signal, its selling and switching sides, and any Kalshi incentive payments.
- Orders improving on the best bid, orders larger than 1 contract, and a newcomer's own effect on the book.

## Study 8: does speed make the bookmarked 15-minute ideas work? (written December 17, 2026, before any data from these markets was downloaded)

### Question
Jeff's X bookmarks hold about 190 posts that mention speed, bots or short crypto markets. Grouped by rule, 14 distinct ideas can be tested on Kalshi's 15-minute bitcoin markets (KXBTC15M). Does any of them make money after fees, and does reacting faster change the answer?

### Speeds
- **d = 0.05, 0.25, 1 and 5 seconds.** d is the whole delay: seeing the price, deciding, and the order reaching Kalshi. An order sent on information at time s is live at s + d.

### What has been seen before writing this
- **Study 7 and later quick looks, all on the other half of the markets:** resting orders at one-minute speed, the 70 to 92 cent late favourite, the every-cent ladder, and a speed replay on 30 markets (December 17). In the replay, a two-sided maker went from a large loss at 60 seconds to about break-even when instant and first in line.
- **The posts' own claims.** Two of them report tests on Polymarket: no usable lag at 100 ms (polybacktests), and a working lag trade that needs a co-located server (the_smart_ape).
- Nothing from the markets used here.

### Sample
- **Markets:** KXBTC15M markets closing January 1 to December 15, 2026 (UTC), leaving out March 1 and October 1, that Study 7 left out (first byte of SHA-256(ticker) odd) and whose second byte is even. About 8,200 markets.
- **Reserve:** the markets whose first and second bytes are both odd stay untouched, to confirm anything that passes.
- **Trades:** every Kalshi trade, with its microsecond time.
- **Bitcoin:** Binance BTCUSDT trades, in 0.1-second steps: last price, and buy and sell volume by taker.

### Shared definitions
- **s** is seconds since the market opened. It closes at 900.
- **Last seen ask** of a side: the price of the latest trade where a taker bought that side, if it is at most 5 seconds old. **Last seen bid:** the same for a taker selling that side.
- **K:** Binance's average price over the 60 seconds before the open. **Gap** = the latest Binance price − K. The leading side is YES if the gap is above 0, NO if below.
- **Taking:** an order sent at s fills at the first trade from s + d on where a taker buys the same side, if that trade comes within 3 seconds and its price is at or under the order's limit. Otherwise there is no fill.
- **Taker fee:** 0.07 × price × (1 − price), also on early exits. Resting orders pay nothing. No fee at settlement.
- **Resting:** "first in line" fills when a taker sells that side at the order's price or lower. "Last in line" fills only on a lower price.
- One contract per fill. Held to settlement unless the rule says otherwise.

### Resting-order ideas (each at 4 speeds, first and last in line: 32 tests)
- **M1, both sides at the best price** (0xKorens, PolyDekos, FrankDa, recogard, EVPoly). From s = 60 to 840, rest at the last seen bid of each side as it stood d seconds ago. Both bids 10 to 90 cents, spread above 0 and at most 5 cents. At most one fill a second on each side.
- **M2, every cent on both sides** (mash3ry). As M1, but with an order at every whole cent from the best bid down to 1 cent, up to 99 cents. Each level can fill once every 5 seconds.
- **M3, the favourite only** (0xKorens). As M1, but only the side whose bid is 60 to 95 cents.
- **M4, the sweeper** (Abomination81, crptAtlas, maricolas). The first time from s = 840 that a taker buys a side at 99 cents or more, rest one bid at 99 cents on that side until the close.

### Taking ideas (each at 4 speeds: 40 tests)
- **T1, bitcoin moves first** (the_smart_ape, AdiiX, hanakoxbt, frostikk). When Binance moves 0.05% or more within 1 second, buy that direction if its last seen ask is 5 to 95 cents. Limit: last seen ask + 1 cent. From s = 60 to 885, at most one order a minute. The posts use smaller moves, which Kalshi's fee would swallow.
- **T2, fair value against price** (Dan1ro0, jasperbellx, EVPoly). Every second from s = 60 to 885, the chance of YES from a normal model: the gap, the time left, the 60-second averaging at the end, and volatility from the last 15 minutes of 5-second returns. Buy a side if chance − last seen ask − fee is 3 cents or more. Limit: last seen ask + 1 cent. At most one order a minute.
- **T3, buy near the close** (kbs-1 in FrankDa's list, EVPoly). At s = 884, buy the side whose last seen ask is 95 to 99 cents. Limit 99 cents.
- **T4, late favourite with a gap** (krajekis). At s = 720, 780 and 840, buy the leading side if its last seen ask is 70 to 92 cents, 1-minute ATR(14) is $20 to $60, and the gap is at least half the ATR. Limit 92 cents. One trade per market. Sell if the side's bid trades at 60% of the entry or less, at the next such trade after d.
- **T5, late with the trend, quick exit** (vijn_crypto). Every 10 seconds from s = 660 to 780, buy the leading side if bitcoin has moved that way over both the last 15 and 60 minutes and the last seen ask is 50 to 89 cents. Limit 89 cents. One trade per market. Sell once the side's bid trades 20 cents above entry, at the next such trade after d.
- **T6, the "4 minute rule"** (bobaaa, raychix). At s = 720, if the gap has had the same sign at every minute from 1 to 12, buy that side. Limit 95 cents.
- **T7, first 10 seconds of order flow** (polybacktests). At s = 10, if Binance taker buying and selling differ by half or more of their total since the open, buy that direction. Limit 95 cents.
- **T8, first 60 seconds of order flow** (polybacktests). As T7, at s = 60.
- **T9, first-minute breakout** (polybacktests). At s = 60, if the gap is $50 or more either way, buy that side. Limit 75 cents.
- **T10, the 1-cent sniper** (stacyonchain). The first time from s = 870 that a side's last seen ask is 1 cent or less, buy it. Limit 1 cent.

### Pass (each of the 72 tests separately, all must hold)
1. At least 300 fills on at least 60 different days.
2. Average profit above zero, with a t-stat of at least 3.68 on daily numbers (attempts 15 to 86, one bar for all). The daily number is the day's profit divided by the day's contracts.
3. Above zero in the first half of the days and in the second half.
4. Still above zero when every fill is 1 cent worse.
5. Still above zero without the best calendar month.

### What a result means
- **PASS:** the same test, unchanged, runs once on the reserve markets. Only if it holds there does it go to a forward watch.
- **PASS only when first in line:** it works for whoever is first. That isn't something a newcomer can count on.
- **FAIL:** rejected, and not re-run with other settings on these markets.
- **Speed matters** for an idea if its 0.05-second result beats its 5-second result by more than two standard errors of the daily difference. This is a description, not a pass.

### Left out, with the reason
- **Order-book signals** (polybacktests' depth at 5 seconds, 0xwhrrari's microprice): Kalshi publishes no past order books.
- **Orders before the open** (EVPoly premarket, yoyoyoyo): KXBTC15M does not trade before its open.
- **Buying both sides for under $1** (lorden, PolyArbiter): on Kalshi both sides share one order book, so the gap can't exist.
- **Copy trading, weather, sports, news:** not speed on this market, or already studied.
- **No rule given:** the many "Claude bot made $X" posts. One article (SolSt1ne) could not be read.

### Checks
- **Before the run:** hand-built cases for every rule on made-up trades, and a made-up fair market where nothing passes. A pipeline trial on March 1 and October 1, printing counts only.
- **On the real data:** trades against Kalshi's own volume, Binance seconds with no trade, and the share of markets won by the side leading at the close.
- **After the run:** a separately written program rebuilds every fill on 24 markets from raw trades, and every t-stat from the per-market totals.

### Expected result, stated up front (a theory)
- Resting orders improve a lot with speed and end near zero first in line. Last in line loses at every speed.
- Taking ideas lose about the fee at every speed. T1 and T2 gain the most from speed but still don't pass.

### Not modelled
- Kalshi's real queue, the effect of our own orders, orders larger than one contract, outages, and the gap between Binance and the CF Benchmarks index Kalshi settles on.

## Study 9: resting on the favourite, four coins (written December 17, 2026, before any data from these markets was downloaded)

### Question
In Study 8 the closest of 72 tests was M3: rest orders on the favourite only, in Kalshi's 15-minute bitcoin markets. At 0.25 seconds it made +1.27 cents a contract first in line (t = 3.47, bar 3.68) and −0.10 cents last in line. Does the same rule hold on bitcoin markets no study has used, and on the ether, solana and XRP versions?

### What has been seen before writing this
- Studies 7 and 8, and the quick looks after them, all on other bitcoin markets.
- A counts-only probe (GitHub job 50123665726): the four series charge makers nothing and have no past fee changes, plus market counts and average contracts by month. No price, trade or result from the ETH, SOL or XRP series has been seen, and none from the bitcoin reserve.
- M3 was picked because it was the best of many. Its Study 8 result is likely flattering.

### Sample
- **Period:** markets closing January 1 to December 15, 2026 (UTC), leaving out March 1 and October 1. SOL starts in January and XRP in February.
- **Bitcoin (KXBTC15M):** the reserve from Study 8: first and second bytes of SHA-256(ticker) both odd. About 8,300 markets. This uses up the year's bitcoin markets.
- **Ether, solana, XRP (KXETH15M, KXSOL15M, KXXRP15M):** markets whose first byte is even, about half. The other half stays untouched.
- Settled yes or no, open exactly 15 minutes, every trade except block trades.

### The rule
- M3 from Study 8, unchanged, with the same code (`predict/speed/sim8.py`): 60 to 840 seconds after the open, rest one contract at the last seen bid of a side as it stood d seconds ago, if that bid is 60 to 95 cents, both sides' last trades are at most 5 seconds old, and the spread is above 0 and at most 5 cents. At most one fill a second on each side. Held to settlement. No fee.
- **Verdict at d = 0.25 seconds only,** first in line and last in line: 8 tests, attempts 87 to 94.

### Pass (each test separately, all must hold)
1. At least 300 fills on at least 60 days.
2. Average daily profit per contract above zero with a t-stat of at least 3.70.
3. Above zero in both halves of the days.
4. Above zero with every fill 1 cent worse.
5. Above zero without the best calendar month.

### Go or no-go for measuring place in line (set now, not a pass)
- **Go** for a coin if first in line is above zero with a t-stat of 2 or more, and last in line is no worse than −0.5 cents.
- **No-go** for every coin: the idea is closed.

### What a result means
- **PASS last in line:** it works even from the back. It goes to a forward watch on markets closing after December 15, 2026.
- **PASS first in line only:** it works for whoever is first. Only a live measurement of place in line can say more.
- **FAIL:** rejected at this setting, and not re-run on these markets.

### Reported alongside
- The other three speeds, fills per market, results by month, profit per contract with every contract counted equally, and dollars a day if every fill were taken with one contract.

### Checks
- Counts: no trade outside its market's window, and contracts against Kalshi's own volume.
- After the run: a separately written program (`verify8.py`) rebuilds every fill on 24 raw markets, 6 a coin, and the t-stats are recomputed separately.

### Expected result, stated up front (a theory)
- Bitcoin first in line stays positive but smaller than in Study 8. The other coins have wider spreads, so first in line earns more per fill and last in line loses more.

### Not modelled
- Real place in line, the effect of our own orders, and that the four coins tend to move together.

## Measurement 10: place in line on bitcoin (written December 17, 2026, before any recording)

### Question
Study 9 passed only for whoever is first in line. If a small newcomer rests one contract on the favourite in KXBTC15M, how close to the front would it really be? This measures execution. It is not a new rule, so it uses no attempt.

### What has been seen before writing this
- Everything in Studies 7 to 9.
- Two short connection tests on December 17: message counts, feed delay, one sample message of each type, and 120 order-book reads without a key. No fill was simulated.

### Data
- Kalshi's live feed for KXBTC15M: every order-book change and every trade, from a GitHub server, with a key that can only read.
- **Counted period:** markets opening from 00:00 UTC December 18 to 00:00 UTC December 25, 2026. Anything recorded earlier is a trial.
- A market counts only if it was recorded from its open to its close with no missed message.

### The pretend order
- Study 8's M3 at d = 0.25 seconds. The side's best bid is 60 to 95 cents, the spread is above 0 and at most 5 cents, from 60 to 840 seconds after the open.
- One contract on a side at a time, at the best bid as it stood d seconds ago. When the best bid moves, the order is cancelled and placed again, and the change takes effect d later. After a fill, the next order goes live d later. If the price would cross the book on arrival, there is no order (post-only).
- **On arrival it joins the back:** everything already showing at that price is ahead of it.
- **Trades** at its price use up the contracts ahead. It fills once they are gone, or at once if a trade goes through its price.
- **Cancellations:** the feed does not say whose order was cancelled, so three versions run:
  - **Worst:** every cancellation comes from behind it, as long as that is possible.
  - **Even:** cancellations are spread in proportion.
  - **Best:** every cancellation comes from ahead of it.

### The score
- Each fill is marked against the mid price 10 seconds later. A week is far too short to judge profit at settlement.
- On the same markets, Study 8's own first-in-line and last-in-line fills are marked the same way.
- **Place in line** = (pretend order − last) ÷ (first − last). 0 is last in line and 1 is first.
- **Estimated edge** = −0.30 + 1.61 × place in line, in cents a contract. The −0.30 and the 1.61 come from the two bitcoin tests together (last −0.30, first +1.31). A straight line between them is an assumption.

### The reading, set now
- **GO** to tiny real orders: the worst version's estimated edge is +0.30 cents or more, on at least 300 fills.
- **STOP:** the best version's estimated edge is zero or less.
- **UNCLEAR:** anything else.
- **Guard, added December 17 at 22:05 UTC, before the counted period and before any fill or score on real data was seen:** the score is only a ruler if first in line really beats last in line. So the reading is UNCLEAR, whatever the lines above say, when either is true: (a) the 5% low end of first − last, from resampling the days, is zero or less; (b) the worst version's place in line is above 1. A test on made-up order books showed the score can go above 1 when the pretend order and Study 8's fills happen at different moments.
- One reading, after the week ends. Counts and recording health can be looked at during the week. Fills and scores cannot.

### Reported alongside
- Contracts ahead on arrival, fills per market, the share of orders that fill, the same at d = 0.05 and 1 second, settlement profit, and a range from resampling the days.

### Checks
- Hand-built order books with known answers, and a second program on a sample of markets.
- The recorded trades against Kalshi's own trade list.

### Expected result, stated up front (a theory)
- Place in line between 0.1 and 0.4, so most likely UNCLEAR or STOP.

### Not modelled
- The effect of our own order, rejected or slow orders, hidden size, and the feed's own delay (about 9 ms).

## Measurement 11: real orders with a hard stop (written December 18, 2026, before any real order)

### Question
Where does a real one-contract order land in line on KXBTC15M, and does $75 hold up? Measurement 10's pretend orders can only give a range. This is a measurement, so it uses no attempt.

### Who does what
- Jeff switches it on by typing LIVE in the workflow form. Claude writes and tests it, and never starts it in LIVE mode.

### The order
- Study 8's favourite rule: the side's best bid is 60 to 95 cents, the spread is above 0 and at most 5 cents, from 60 to 840 seconds after the open.
- One post-only order of 1 contract at a time, at the best bid. When the best bid moves, it is cancelled and placed again as fast as the bot can.
- After any fill, no new order for 180 seconds. At most 3 contracts a market. Hold to settlement.

### The limits
- **Stop:** no order is placed if losing it, along with everything still open, would take the test's total loss past $25.
- It ends 72 hours after it is switched on. Any unclear answer from Kalshi is counted as a purchase until Kalshi's own record says otherwise.
- Every order expires by itself one second after 840 seconds. If Kalshi pauses trading, resting orders are cancelled.
- Starting it again by hand gives it a fresh $25. One start is the test.

### The reading
- **Place in line**, scored as in Measurement 10: the 10-second price move after the real fills, between first and last in line on the same recorded markets. Estimated edge = −0.30 + 1.61 × place, in cents.
- At least 200 filled contracts. Estimated edge of +0.30 cents or more: **worth going on**. Zero or less: **stop**. Otherwise **unclear**.
- Kalshi's own count of contracts ahead of each order is compared with Measurement 10's worst, even and best versions, to see which one is true.
- Profit can be watched at any time, because it is Jeff's money. It does not decide the reading: luck moves the total far more than the edge does.

### Expected result, stated up front (a theory)
- Up to about 860 contracts in three days. Expected profit between about −$3 and +$6. Luck alone swings the total by about $19 either way, so roughly a 1 in 5 chance of hitting the stop.

### Differences from the pretend orders
- 3 contracts a market with 180 seconds between fills, not every fill. Real delay, not 0.25 seconds.

## Look 12: early against late in a market (written December 18, 2026, before the split was computed)

### Why
- The live bot buys at about minutes 1, 4 and 7, then stops. Study 9 measured the favourite rule from second 60 to second 840. If the edge sits late in the market, the live test is looking in the wrong place.

### What it is, and what it is not
- All 16,387 bitcoin markets of Studies 8 and 9. **This data has been used**, so nothing here can pass a test or count as proof. It uses no attempt. Any new rule drawn from it needs unseen markets and its own attempt.

### What is compared, fixed now
- The favourite rule (M3) at 0.25 seconds, first and last in line, in cents a contract. Errors treat each day as one piece.
- **Main question:** fills from minute 1 to 8 (early) against minute 8 to 14 (late). A difference is called real only if its t-stat is 2 or more either way, for both first and last in line.
- **The bot's pattern:** at most 3 buys a market, at least 180 seconds apart. Its average against the average of all fills.
- **Reported alongside, as description only:** each minute, the bot's 1st, 2nd and 3rd buy, and buys on the same side as the first against buys after a switch. These are many small cuts, so some will look good or bad by luck.
- Check: every market's totals must equal what Studies 8 and 9 saved.

### What it can change
- Nothing in Measurement 11 while it runs. It can shape the next live test.

## Study 13: early and on one side only (written December 18, 2026, before any download; attempts 95 to 98)

### Where it comes from
- Look 12, on used data: the favourite rule did better in minutes 1 to 8, and buys after the favourite switched lost money. This study checks that on other markets.

### Data
- The 16,516 bitcoin markets of 2026 that Study 7 used. None is in Study 8 or 9. The favourite rule has never been run on them.
- **Not fully fresh:** Study 7 measured resting buyers at 60 cents or more on these markets as a group (about +0.14 cents, t 0.86). That is already known.

### The rules, at 0.25 seconds, 1 contract a buy, held to settlement
- **As is:** the live bot's pattern. Study 8's favourite rule, at most 3 buys a market, at least 180 seconds apart, from second 60 to 840.
- **One side:** the same, but only before second 480, and after the first buy only that same side can be bought.
- Each is run first in line and last in line: 4 attempts. Nothing else is run.

### Verdicts
- **Each of the 4:** the usual five checks. 300+ fills on 60+ days, t-stat of 3.71 or more, both halves positive, positive at 1 cent worse, positive without the best month.
- **Adopt "one side" for the next live step** only if it beats "as is" in cents a contract with a t-stat of 2 or more, both first and last in line, and last in line is not negative.
- A second, separately written version must match on 96 markets picked by a fixed rule.

### What it can change
- Not the live test now running. Only what comes after it.

### Expected result, stated up front (a theory)
- "One side" first in line passes. Last in line stays near zero to +0.5 cents and fails the t-stat. "As is" first in line lands near +1.3 cents.

### Measurement 10 and 11 readings (added December 21, 2026 at 02:00 UTC, before any fill or score was computed)
- **Measurement 10's end, as told to Jeff on December 18:** markets opening before 00:00 UTC December 21. The change was started on December 18 but never reached the repo. It is applied now, unchanged, before any counted result has been seen.
- **Measurement 11 stopped itself** at 07:37 UTC December 20, when Kalshi stopped answering order reads. It left no resting order. Jeff asked for the reading with 447 contracts, more than the 200 required. It is read now, once.
- **How Measurement 11 is scored, filling in what its rules left open:** fill times and prices come from Kalshi's own fill list. Only fills in markets recorded whole by Measurement 10's recorder count. Each fill's 10-second move is set against Study 8's first- and last-in-line fills at 0.25 seconds on the same markets, weighted by contracts. The range comes from resampling markets, since there are only three days.
- **Reported alongside, not the reading:** the same place in line turned into an edge with Study 13's whole-year figures for the bot's pattern (last −0.63, first +0.80 cents), and Measurement 10's worst, even and best pretend orders on the same markets.

## Study 14: two bitcoin markets, one close (written December 28, 2026, before any price, trade or result was downloaded; attempts 99 and 100)

### Question
At the top of every hour Kalshi's 15-minute bitcoin market (KXBTC15M) and its hourly "above $X" markets (KXBTCD) close at the same second. How often do their prices disagree by more than both fees, and could a small trader have bought the gap?

### Where it comes from
- An article by 0xKorens (X, December 22, 2026) about Polymarket's 5- and 15-minute markets. He gives no results. Jeff approved the Kalshi version on December 28, 2026.

### Why at least one side always pays
- Both settle on the average of CF Benchmarks' BRTI over the same 60 seconds before the close (rules text read in the probe).
- K is the 15-minute market's target: YES if the average is at least K. H is an hourly strike: YES if the average is above H.
- **H at or above K:** buy 15-minute YES and hourly NO. **H below K:** buy 15-minute NO and hourly YES. At least one pays $1, and both pay if the average lands between them.
- So a pair bought for less than $1 after fees can't lose, if both sides fill.

### Who would be losing
- Whoever left an old price in one of the two markets.

### What has been seen before writing this
- A probe (GitHub job 52430163163) with prices and results hidden: rules text, strikes, fee fields, and trade counts for ten closes on March 1 and October 1, 2026.
- Studies 7, 8, 9 and 13 used these 15-minute markets for other rules. No study has used KXBTCD inside the last hour, or compared the two.

### Sample
- Every hour from January 1 to December 27, 2026 (UTC) where both markets closed at that second and settled yes or no, leaving out March 1 and October 1.
- In each hour, six pairs: the three hourly strikes nearest at or above K, and the three nearest below.
- Fee on every purchase: 0.07 x price x (1 - price), both markets.

### Part A: the count (a measurement, no attempt)
- At the end of minutes 1 to 14, from Kalshi's one-minute candles, take the closing quote of both markets. YES costs the YES ask. NO costs $1 minus the YES bid.
- **Gap** = $1 minus both prices minus both fees. The hour's best gap at each minute is the largest of the six pairs. A minute counts only if at least one pair has both quotes.
- Reported: the share of minutes and of hours with a gap above 0 and of 1 cent or more, the average size, by month and by minute, and how often it is still there one minute later.

### Part B: could it be bought? (2 attempts: 0.25 and 1 second)
- **Trigger:** from second 10 to 885, after any trade in either market: the price at which a taker last bought each side, both at most 1 second old, leaves 1 cent or more after both fees.
- **Order:** one contract of each side, sent together, limit at the last seen price, reaching Kalshi 0.25 or 1 second later. Each side fills at the first later trade within 3 seconds where a taker buys that side, if its price is at or under the limit. Otherwise that side does not fill.
- At most one order every 10 seconds in an hour. On a tie, the strike nearest K goes first.
- If only one side fills, it is held to settlement.

### Pass (each speed separately, all must hold)
1. At least 300 orders with a fill, on at least 60 days.
2. Average daily profit per contract above zero with a t-stat of at least 3.72.
3. Above zero in both halves of the days.
4. Above zero with every fill 1 cent worse.
5. Above zero without the best calendar month.

### What a result means
- **PASS at 1 second:** worth recording both live books to see the real size on offer. Not a reason to trade yet.
- **PASS at 0.25 seconds only:** it belongs to fast traders. No next step for a small account.
- **FAIL at both:** the idea is closed, whatever Part A shows. It is not re-run with another trigger or more strikes on these hours.

### Reported alongside
- Triggers per day, how often both, one or neither side filled, profit on full pairs and on single sides, the smaller of the two trade sizes behind each full pair, and profit by month.

### Checks
- Before the run: hand-built cases, a made-up fair pair of markets where nothing should pass, and one with a planted gap that must be found.
- On the real data: at least one side of every pair must have won, in every hour. Any miss is a mistake in the pairing and stops the study.
- After the run: a separately written program rebuilds both parts on 24 hours picked by a fixed rule.

### Expected result, stated up front (a theory)
- Gaps after fees show up in under 1% of minutes. Part B fails at both speeds, mostly because one side fills and the other is gone.

### Not modelled
- Real size on offer, fee rounding on small orders, the two markets' order queues, and outages. A side only fills if someone else really traded there, so quiet strikes can miss fills that were possible.

## Counting
- Attempts in the prediction lab start at 1 with Study 1. Every later rule raises the bar: required t-stat = the normal quantile at 1 - 0.01 / attempts.
- Every run is logged in `predict/JOURNAL.md`. Entries are never edited or deleted.
