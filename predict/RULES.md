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

## Counting
- Attempts in the prediction lab start at 1 with Study 1. Every later rule raises the bar: required t-stat = the normal quantile at 1 - 0.01 / attempts.
- Every run is logged in `predict/JOURNAL.md`. Entries are never edited or deleted.
