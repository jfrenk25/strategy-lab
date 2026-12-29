# Prediction lab journal

Append-only. Every rule tested is logged here with its verdict.

### 2026-11-20 · Study 1 registered
- "Back the favourite" rule written in `RULES.md` before any Kalshi data was downloaded.

### 2026-12-01 · Study 2 registered (attempts 2, 3 and 4)
- Weather forecast vs price, written in `RULES.md` before any weather prices or outcomes were downloaded.
- Rule 2a takes the price (bar 2.58). Rule 2b rests an order at the forecast's price (bar 2.71). Rule 2c sells dead brackets (bar 2.81).
- Study 1 is still waiting on its data, so it keeps attempt 1.

### 2026-12-01 · Study 2 amendment, before any prices or outcomes
- **Station rule:** the station now also comes from the series when a market's rules name the place but not the CLI code. See RULES.md.
- **Reason:** the first market-list download kept only markets from about August 2026 onward (684 per series), because older rules name the place, not the code.
- **Only seen:** market counts by series and two rules texts. No price, trade or outcome was looked at.
- **Next:** the hand check of place names against stations will be added here once the new market list is downloaded.

### 2026-12-01 · Study 2 data checks, before the run
- **Download:** GitHub job 46669628707. Every job passed, with no fetch errors.
  - 55,528 markets in 25 series (24 stations), January 1, 2025 to November 29, 2026.
  - 3.7 million trades in the 10:00 to 12:00 windows.
  - Forecast runs and official highs for every station from January 2024.
- **Station hand check (all 25 series kept):**
  - **Coded in the rules from August 2026:** every series names its CLI code, and each code is the station used.
  - **Older place names:**
    - "Austin Bergstrom" = KAUS.
    - "Chicago Midway, IL" = KMDW.
    - "Denver, CO" = KDEN (Denver's climate report is the airport's).
    - "Los Angeles Airport, CA" = KLAX.
    - "Miami, FL" and "Miami International Airport" = KMIA.
    - "Central Park, New York" = KNYC.
    - "Philadelphia, PA" and "Philadelphia International Airport" = KPHL.
    - "Houston Hobby" = KHOU. This is KXHIGHHOU, January 2025 only, with the station taken from the series' NWS link.
  - **City names only (T-series, January to August 2026):** Atlanta = KATL, Boston = KBOS, Dallas = KDFW, Washington DC = KDCA, Houston = KHOU, Las Vegas = KLAS, Minneapolis = KMSP, New Orleans = KMSY, Oklahoma City = KOKC, Phoenix = KPHX, San Antonio = KSAT, Seattle = KSEA, San Francisco = KSFO. Each takes the station its own series names by code from August 2026.
  - Dallas, Houston and Washington each have a second airport, so a city name alone doesn't prove the station. The settlement check below settles it.
- **Settlement check (uses outcomes, no prices):** does Kalshi's result match the bracket that the station's official high falls in?
  - NWS-settled events: 6,694 of 6,695 agree.
  - Weather Company events: 2,546 of 2,547 agree.
  - Every city-name group agrees on every event, so each maps to the right station.
  - The two misses are single events: Houston Hobby on one January 2025 day, and Miami on August 29, 2026, where Kalshi settled 90° to 91° and the official high is 85°.
- **Blank strike fields on 188 markets:**
  - Kalshi's archive returned 188 markets with blank strike fields, all from January 16 to February 9, 2025. Every one settled YES, so dropping them would drop only winners.
  - The ticker states the strike (B70.5 is 70° to 71°). On the other 55,340 markets the ticker matches the strike fields every time.
  - `study2.py` now fills the 188 from their tickers. `study2_verify.py` reads every strike from the ticker.
  - A synthetic rerun with blank winners still gives the same bets in both programs (MATCH).
- **Forecast run, a clarification:**
  - Before May 5, 2026, NBM's 13Z run gives no max for its own day; its first max is for the next day. On 15,699 station-days that 13Z run was the latest run before the cutoff.
  - Both programs were written before the data. Both take the latest run that does give the event day's max: in practice the 7Z run before May 5, 2026 (about 8 hours before the snapshot) and the 12Z run after it.
  - A literal reading ("the latest run", then "that run's max") would leave out most days before May 2026.
- **Look-ahead checks, all passed:**
  - No run issued after the cutoff. The closest is exactly 2 hours before the snapshot.
  - Error windows rebuilt from scratch for 300 random station-days match exactly.
  - No candle ends after the snapshot.
  - No trade falls outside 10:00 to 12:00 local.
- **Coverage:**
  - Every event's station-day has a forecast and at least 120 error days.
  - 53,998 of 55,528 markets have a candle ending at 10:00 local.
- **Next:** the one run of `study2.py`, then `study2_verify.py`.

### 2026-12-01 · Study 2 result: 2a, 2b and 2c all FAIL
- **The run:** one run of `study2.py`. `study2_verify.py` rebuilt every bet and fill: MATCH.
- **Funnel:** 55,528 markets → 53,998 with a 10:00 candle → 37,088 with a usable quote (bid above 0, ask below 1, spread at most 10¢). All 37,088 had a forecast and at least 120 error days. They cover 24 stations and 698 event days.
- **2a, take the price (attempt 2): FAIL.**
  - 24,447 bets on 698 days: −3.2¢ per contract, t = −10.9 (bar 2.58).
  - It lost in both halves, in every city, and with costs 1¢ worse (−4.2¢).
- **2b, rest an order (attempt 3): FAIL.**
  - 11,387 fills on 697 days: +0.66¢ per fill, t = 1.48 (bar 2.71).
  - It was above zero in both halves and without the best city (Los Angeles).
  - It was −0.34¢ with costs 1¢ worse, and +0.39¢ with Kalshi's standard maker fee.
- **2c, sell dead brackets (attempt 4): FAIL.**
  - 547 bets on 312 days: −2.9¢ per contract, t = −2.28 (bar 2.81).
  - It won 93.6% of bets but still lost money. Brackets the forecast gave 2% or less came true 6.4% of the time.
- **Why (reported alongside, not part of the verdict):**
  - When the forecast and the price disagreed, the price was right.
    - 2a's YES bets: the forecast said 22%, the price was 8¢, and they came true 6% of the time.
    - 2a's NO bets: the forecast said 76%, the price was 55¢, and they came true 52% of the time.
  - The market's mid price was better calibrated than the forecast. Brier score 0.128 for the market and 0.163 for the forecast (lower is better).
  - Cheap brackets were only slightly overpriced. The 0–10¢ band priced 4.2% on average and came true 3.3%.
  - The forecast was old by the snapshot. Before May 5, 2026 the run used was 7Z, about 8 hours before 10:00 local.
- **Against the expected result written beforehand:**
  - 2a failing after fees: as expected.
  - 2b near zero and failing: as expected.
  - 2c was expected to make money on most days and give much of it back on a few. It lost overall.
- **Count:** 4 attempts used. The next rule's bar is 2.88.

### 2026-12-01 · Study 3 registered (attempts 5 and 6)
- Afternoon airport readings vs price, written in `RULES.md` before any afternoon price or airport reading was downloaded.
- Rule 3a compares the 15:00 price with a chance built from the readings so far (bar 2.88).
- Rule 3b takes the winning side of brackets the readings have already decided (bar 2.94).
- **Only seen:** everything from Study 2, and the market list's open and close times.

### 2026-12-01 · Study 3 data checks, before the run
- **Download:** GitHub job 46712171829. Every job passed, with no fetch errors.
  - 52,593 of 55,528 markets have a candle ending at 15:00 local.
  - 721,226 METAR reports at 24 stations, January 2024 to November 2026. 710,395 of them (98.5%) have a T-group.
  - The format was checked on June 1, 2023, a day the study doesn't use.
- **Readings:**
  - T-group vs Iowa State's own temperature: 710,338 of 710,348 agree within half a degree. The 10 that don't are kept, as the rules say. The worst reads 201°F at New Orleans on January 19, 2024, which is a training day only.
  - 21 report times carry two different temperatures. Both programs keep the higher one.
  - 25,467 of 25,492 station-days have a reading within 90 minutes of the cutoff.
- **Outcome checks (no prices):**
  - The official high is below the high so far on 11 of 25,438 station-days. Most are a single reading out of line with the rest of the day, and a few fall just after midnight. They're kept, because the rules use the readings as reported.
  - Of 16,380 brackets the readings had decided by 15:00, Kalshi settled 2 the other way: Boston on April 20, 2026 and Louisville on November 23, 2026.
- **Look-ahead checks, all passed:**
  - No reading after 14:55 local or before the start of the climate day is used. M rebuilt from scratch matches on every station-day.
  - Every forecast run was issued at least 7 hours before 15:00 local.
  - The 365-day tables rebuilt from scratch for 40 random event days match exactly.
  - No candle ends after 15:00 local.
- **Next:** the one run of `study3.py`, then `study3_verify.py`.

### 2026-12-01 · Study 3 result: 3a and 3b both FAIL
- **The run:** one run of `study3.py`. `study3_verify.py` rebuilt every bet: MATCH.
- **Funnel:**
  - 55,528 markets → 52,593 with a 15:00 candle → 52,545 with fresh readings.
  - 3a: 17,939 with a usable quote, all with a forecast and a group of at least 50 days.
  - 3b: 14,393 brackets already decided by 15:00.
- **3a, price vs the readings (attempt 5): FAIL.**
  - 11,099 bets on 695 days: −2.8¢ per contract, t = −6.69 (bar 2.88).
  - It lost in both halves, with costs 1¢ worse (−3.9¢), and without the best city (Houston).
- **3b, decided brackets (attempt 6): FAIL.**
  - 5 bets on 4 days, all won (+19.4¢ each). It needed 300 bets on 60 days.
  - Of the 14,159 brackets the readings had ruled out, 14,144 had no YES bid at all at 15:00. Only 4 had a bid of 3¢ or more.
  - Of the 234 brackets that had already won, 232 had no YES offer below $1.
  - Two of the five bets came from one Houston day, January 26, 2025. That day a single 77° reading at 9:53 a.m. stood well above the rest of the day. Kalshi's settlement went with that reading; Iowa State's copy of the official report says 70°.
- **Why (reported alongside, not part of the verdict):**
  - When the readings model and the price disagreed, the price was right.
    - 3a's NO bets: the model said 58%, the price was 32¢, and they came true 30% of the time.
    - 3a's YES bets: the model said 40%, the price was 18¢, and they came true 16% of the time.
  - The 15:00 mid price was far better calibrated than the model: Brier score 0.103 for the market and 0.159 for the model.
  - Brackets the readings have settled are repriced to 0¢ or $1 before the top of the hour.
- **Against the expected result written beforehand:**
  - 3a failing: as expected.
  - 3b failing for lack of bets: as expected.
- **Count:** 6 attempts used. The next rule's bar is 2.98.

### 2026-12-01 · Study 4 registered (attempts 7 and 8)
- Options-implied price vs Kalshi's daily 5 p.m. ET bitcoin and ether markets, written in `RULES.md` before any Kalshi crypto price or outcome was downloaded.
- Rule 4a takes the price when the chance differs by 5¢ or more after the fee (bar 2.98).
- Rule 4b sells far-away strikes at 90–98¢ NO (bar 3.02).
- **Only seen:** two format probes (series structure, event times, how far back the 5 p.m. events go) and DVOL and Coinbase formats for June 1, 2023. The "hit $X this month" markets that traders talk about have only about 50 settled markets on Kalshi, too few to test.

### 2026-12-01 · Study 4 data checks, before the run
- **Download:** GitHub job 46774011084. Every job passed, with no fetch errors.
  - 66,376 markets in 1,397 events (BTC 37,986, ETH 28,390). One event wasn't found: ether on December 26, 2025.
  - 54,708 markets have a candle ending at 12:00 ET.
  - Coinbase hourly prices are complete for January 2024 to November 2026. DVOL is complete except one 2-hour gap per coin.
- **Blank strike fields on 48 markets:**
  - This is the same archive problem as the weather study. The 48 are from January 17 to February 9, 2025, one per event, and every one settled YES. Dropping them would drop only winners.
  - The ticker states the strike ("-T96499.99" is above 96,499.99). On the other 66,328 markets the ticker matches the strike field to within a millionth of a dollar.
  - `study4.py` fills the 48 from their tickers. `study4_verify.py` reads every strike from the ticker. Two hand checks were added (26 → 28).
- **Settlement check (uses outcomes, no prices):** does Kalshi's result agree with Coinbase's 17:00 ET price against the strike?
  - It agrees on 66,316 of 66,376 markets.
  - All 60 misses are strikes within 0.2% of the price. Kalshi settles on CF Benchmarks' 60-second average, so small gaps are expected there.
- **Look-ahead checks, all passed:**
  - No candle ends after 12:00 ET.
  - The Coinbase and DVOL bars used are the ones that end at 12:00 ET.
  - The 365-day windows rebuilt from scratch for 40 random event days match exactly.
- **Next:** the one run of `study4.py`, then `study4_verify.py`.

### 2026-12-01 · Study 4 result: 4a and 4b both FAIL
- **The run:** one run of `study4.py`. `study4_verify.py` rebuilt every bet: MATCH.
- **Funnel:** 66,376 markets → 54,708 with a 12:00 candle, all of them with a price, DVOL and at least 300 past days → 12,719 with a usable quote for 4a.
- **4a, take the price (attempt 7): FAIL.**
  - 2,025 bets on 421 days: +1.3¢ per contract, t = 0.71 (bar 2.98).
  - First half −0.6¢, second half +3.0¢.
- **4b, sell far-away strikes (attempt 8): FAIL, narrowly.**
  - 932 bets on 359 days: +1.9¢ per contract, t = 2.85 (bar 3.02).
  - It passed the other four checks: both halves (+1.0¢ and +2.6¢), costs 1¢ worse (+1.0¢), and without bitcoin (+1.3¢).
  - 923 of the 932 bets won, and the worst drop was 3.4 contracts.
  - Most of the profit came in 2026: +2.5¢ a bet, against +0.2¢ in 2025.
  - Three quarters of the bets sold YES at 2–3¢. Kalshi rounds each order's fee up to the cent. On one-contract orders that would cut the average to +1.1¢.
- **Reported alongside, not part of the verdict:**
  - The options-based chance was well calibrated. Kalshi's 12:00 mid price sat too close to 50%:
    - Strikes priced 0–10¢ (4.1% on average) came true 1.5% of the time.
    - Strikes priced 10–20¢ (14.2%) came true 8.8% of the time.
    - Strikes priced 90–100¢ (95.9%) came true 97.8% of the time.
  - Brier score: 0.0808 for the options-based chance and 0.0804 for the market, about equal.
- **Against the expected result written beforehand:**
  - 4a failing: as expected.
  - 4b was expected to fail for lack of bets, or because prices already allowed for fat tails. Instead it found 932 bets and fell just short of the bar.
- **Count:** 8 attempts used. The next rule's bar is 3.06.
- **The longshot pattern is a description only.** A rule built from it is a new attempt, and it needs events after November 30, 2026.

### 2026-12-01 · Study 5 registered (attempts 9 and 10)
- Rule 4b, unchanged, on new markets and new days, written in `RULES.md` before any range-market price or later event was downloaded.
- **5a (bar 3.06):** the range markets (KXBTC, KXETH), 5 p.m. ET events, January 2025 to November 2026. These are the same period but markets the lab hasn't looked at.
- **5b (bar 3.09):** both market types from December 2, 2026 on. It runs once, at the first month-end with 300 bets on 60 days. That is likely about 2 months.
- **Why two tests:** Jeff asked for a faster answer than a 5-month watch. 5a gives an answer tonight on unseen markets. 5b, on new days, is still the real test.

### 2026-12-02 · Study 5a data checks, before the run
- **Download:** GitHub job 46788586934. Every job passed, with no fetch errors.
  - 65,500 range markets in 1,394 events (BTC 37,150, ETH 28,350), with one YES per event.
  - 4 events weren't found: December 26 and 31, 2025, for both coins.
  - 45,089 markets have a candle ending at 12:00 ET.
- **Blank strikes:** 48 brackets from January 17 to February 9, 2025, every one a YES winner. This is the same archive problem as before.
  - They are read from the ticker, using the event's own bracket width.
  - On every other market the ticker matches the strike fields: 62,664 of 62,664 bracket centres and 2,788 of 2,788 tails.
  - Bracket widths are $250 or $500 for bitcoin and $40 for ether.
- **Settlement check (uses outcomes, no prices):** Kalshi's result agrees with Coinbase's 17:00 ET price on 65,380 of 65,500 markets. All 120 misses are within 0.2% of a bracket edge.
- **Look-ahead:** no candle ends after 12:00 ET. The 365-day window counts rebuilt for 30 random days match.
- **Next:** the one run of `study5.py`, then `study5_verify.py`.

### 2026-12-02 · Study 5a result: FAIL
- **The run:** one run of `study5.py`. `study5_verify.py` rebuilt every bet: MATCH.
- **Funnel:** 65,500 markets → 45,089 with a 12:00 candle, all of them with a price, DVOL and at least 300 past days.
- **5a (attempt 9): FAIL.**
  - 920 bets on 392 days: +0.04¢ per contract, t = 1.05 (bar 3.06).
  - It failed four of the five checks: the t-stat, the first half (−0.7¢), costs 1¢ worse (−0.9¢) and without bitcoin (−0.9¢).
  - 897 of the 920 bets won. The brackets it sold were priced at 2.7¢ on average. The options-based chance gave them 1.3%, and they came true 2.5% of the time.
- **Reported alongside, not part of the verdict:** the range markets' 12:00 mid was also a little high on cheap brackets. The 0–10¢ band was priced at 5.0% on average and came true 3.1% of the time. Selling at the bid used up that gap.
- **What this means:**
  - The far-strike result from 4b didn't carry over to the range markets on the same days.
  - 5b (new days, both market types) is still registered. It runs once it has 300 bets on 60 days.
- **Count:** 9 attempts used. 5b is attempt 10 (bar 3.09). A rule after that needs 3.12.

### 2026-12-04 · Study 6 registered (attempts 11 and 12)
- **What:** the Weather Edge Finder scanner, rebuilt from its user guide (version 3) and its builder's Discord posts, written in `RULES.md` before any HRRR forecast, NBM 3-hourly temperature, or 09:00 or 12:00 price from the study period was downloaded.
- **Why:** Jeff is deciding whether to pay $99.99 a month for it. Its builder's public Polymarket record (June 16 to July 15, 2026) was −$336 on $5,481 staked.
- **6a (bar 3.12):** every bet the rebuilt scanner flags at 09:00, 12:00 and 15:00 local.
- **6b (bar 3.14):** the builder's stated way: 12:00 and 15:00 only, bets costing 20 to 50 cents.
- **Format probe first** (GitHub job 47415479538), June 1, 2023 only:
  - HRRR's 2 m temperature is one 1.2 MB field per hour, and the nearest grid points to Midway and LAX are 1.6 km away.
  - Iowa State's NBM bulletins come 4 times a day (01, 07, 13 and 19 UTC), with temperatures every 3 hours starting 5 hours after the run. So the NBM leg can be up to about 9 hours old at some snapshots.

### 2026-12-04 · Study 6 amendment, before any run
- **NBM run rule:** the run must also list a max temperature for the event day. See RULES.md.
- **Reason:** the data checks showed that NBM runs made at 13 and 19 UTC list no max for the same day; their first max is the next day's. Read literally, the rule picked those runs at most 15:00 snapshots and at 12:00 in the West, leaving the NBM leg missing on 6,076 of 18,960 station-days at 12:00 and 13,920 at 15:00.
- **Effect:** the afternoon snapshots now use the 07 UTC run (or 01 UTC), so the NBM leg is 12 to 16 hours old at 15:00. HRRR, the fresh leg, is unchanged.
- **Only seen:** input counts, NBM run ages, which runs list a max for which day, and each forecast's temperature at the snapshot against the reading at the snapshot. No price was compared with any outcome, and no forecast with any outcome.

### 2026-12-04 · Study 6 data checks, before the run
- **Download:** GitHub job 47415999369. Every job passed.
  - HRRR: 2,643,840 values from 7,900 runs (October 1, 2024 to November 29, 2026), 24 stations, forecast hours 2 to 18. No field was missing, so no older run was needed.
  - NBM: 1,821,945 rows from 79,191 runs (September 2024 to November 2026).
  - Kalshi: 107,646 candles for 54,807 markets; 54,112 have a 09:00 candle and 53,534 a 12:00 candle. No fetch errors, and no candle ends anywhere but a snapshot.
- **Inputs (18,960 station-days per snapshot):** a fresh reading and both forecasts on 18,924 at 09:00, 18,929 at 12:00 and 18,935 at 15:00.
- **Look-ahead checks, all passed:**
  - Every HRRR run was made 2 hours before its snapshot, and every NBM run issued at least 2 hours before (most are 6 to 16 hours old).
  - M rebuilt from scratch on 300 random station-day-snapshots: 0 mismatches.
  - On 40 random event days, the 90-day window ends the day before and starts no earlier than 90 days before.
- **Sanity (inputs only):** at the snapshot, HRRR runs 0.1 to 0.3°F off the airport reading on average (1.7 to 2.0°F typical miss), and NBM about the same. Some stations have steady offsets, for example Las Vegas +4.5°F and San Francisco −4.1°F at noon. The per-city bias is meant to take these out.
- **Made-up data:** 250 checks pass, including the two amendment cases.
- **Next:** the one run of `study6.py`, then `study6_verify.py`.

### 2026-12-04 · Study 6 result: 6a and 6b both FAIL
- **The run:** one run of `study6.py`. `study6_verify.py` rebuilt every bet: MATCH (47,255 and 9,361 bets, totals equal; the largest chance gap was 2e-14).
- **Funnel:** 55,528 markets × 3 snapshots = 166,584 → 160,239 with a candle → 87,537 with a usable quote → 87,412 with fresh readings, both forecasts and a 60-day window.
- **6a, every flagged bet (attempt 11): FAIL.**
  - 47,255 bets on 698 days: −1.39¢ per contract, t = −2.94 (bar 3.12). Average cost 33¢; −$658 on $16,249 staked, one contract each (−4.0%).
  - It lost in both halves (−0.6¢ and −1.6¢), with costs 1¢ worse (−2.4¢), and without the best city (Atlanta, −1.5¢).
  - It lost at every snapshot (9:00 −2.0¢, 12:00 −0.7¢, 15:00 −1.3¢), on both sides (NO −2.0¢, YES −0.8¢), and in every edge band, including edges of 20¢ or more (−0.4¢).
- **6b, the builder's way (attempt 12): FAIL.**
  - 9,361 bets on 694 days: −0.70¢ per contract, t = −0.53 (bar 3.14). −$65 on $3,308 staked (−2.0%).
  - It lost in both halves, with costs 1¢ worse (−1.7¢), and without the best city (Chicago Midway, −0.9¢).
- **Why (reported alongside, not part of the verdict):**
  - The rebuilt forecast is good. Its average miss on the official high was 1.5°F at 9:00, 1.2°F at 12:00 and 0.8°F at 15:00, better than HRRR alone (2.2, 1.9, 1.2) or NBM alone (1.7, 1.6, 1.4).
  - The prices were better still. Brier score, model vs mid price: 0.148 vs 0.128 at 9:00, 0.150 vs 0.129 at 12:00, 0.153 vs 0.103 at 15:00.
  - The model was too sure on long shots. Brackets it put under 10% came true 5% of the time; the mid price's under-10% brackets came true 2.4 to 3.4%.
  - Fitted pace sensitivity was mostly 0.25 to 0.75. HRRR's average weight was 0.54, and the average spread 1.5°F.
- **Against the expected result written beforehand:** both failures as expected.
- **Files:** `study6_markets.csv` and `study6_inputs.csv` are committed gzipped.
- **Count:** 12 attempts used. The next rule's bar is 3.17.

### 2026-12-16 · Study 7 registered (attempts 13 and 14)
- **What:** resting orders on the favourite in Kalshi's 15-minute bitcoin markets, written in `RULES.md` before any study-period price, trade or outcome was downloaded.
- **Why:** Jeff sent an X post about a Polymarket bot that rests small orders in short crypto rounds and asked whether it could be tested. Polymarket's main site is closed to US traders, so the test uses Kalshi.
- **7a (bar 3.17):** all resting buyers at 60 cents or more, as a group.
- **7b (bar 3.19):** one contract at the best bid, filled only as if last in the queue.
- **Format probe first** (GitHub job 49853048974): KXBTC15M charges makers nothing, and has 34,721 settled markets since December 2025. A masking slip printed one minute's quotes in two markets, from two days the study leaves out.

### 2026-12-16 · Study 7 data checks, before the run
- **Download:** GitHub job 49854058714. Every job passed, with no fetch errors.
  - 16,516 markets on 347 days, January 1 to December 15, 2026.
  - 315,215,793 trades, reduced market by market. No trade fell outside its market's window, and there were no block trades.
  - Traded contracts: 24,263,514,648, against 24,263,514,639 in Kalshi's own volume. One market is off by more than 1%.
  - 16,465 markets have all 15 one-minute quotes. 39 markets had no trades.
- **Raw check:** on 30 markets (459,362 trades), separately written code rebuilt the reduced data from the raw trades: MATCH.
- **Made-up data:** 38 checks pass. In the fair-price world 7b loses 3.7¢, more than a real market would cost it, because that world moves in 15-second jumps.
- **Next:** the one run of `study7.py`, then `verify7.py`.

### 2026-12-16 · Study 7 result: 7a and 7b both FAIL
- **The run:** one run of `study7.py`. `verify7.py` rebuilt every 7b fill and both t-stats: MATCH.
- **7a, all resting buyers at 60¢ or more (attempt 13): FAIL.**
  - 16,477 markets on 347 days: +0.14¢ per contract on the daily average, t = 0.86 (bar 3.17).
  - Weighted by contracts instead of days, it was −0.04¢.
  - It failed three of the five checks: the t-stat, the second half (−0.05¢; first half +0.33¢) and prices 1¢ worse (−0.86¢).
- **7b, a newcomer at the back of the queue (attempt 14): FAIL.**
  - 16,402 fills from 20,458 orders on 347 days: −1.59¢ per contract, t = −4.48 (bar 3.19).
  - It paid 68.8¢ on average and won 67.3% of the time.
  - It lost in both halves (−1.5¢ and −1.6¢) and in 11 of 12 months. Only January made money (+0.3¢).
  - Worst drop: 278 contracts.
- **Reported alongside, not part of the verdict:**
  - With the kindest fill, as if first in the queue, 7b still lost 0.37¢ a contract (t = −1.04).
  - Group profit at 60¢ and up, by part of the window: +0.23¢ in the first five minutes, +0.11¢ in the middle five, −0.22¢ in the last five.
  - Resting buyers of the cheaper side did a little better: +0.8 to +1.0¢ a contract in each 5-cent band from 10 to 40¢. No t-stat was computed for these bands.
- **Against the expected result written beforehand:** both as expected.
- **What this means:** the rule's closing condition is met, so the idea is closed. The cheaper-side pattern is a description only. A rule built from it is a new attempt and needs markets closing after December 15, 2026.
- **Count:** 14 attempts used. The next rule's bar is 3.21.

### 2026-12-17 · Study 8 registered (attempts 15 to 86)
- **What:** 14 speed ideas from Jeff's X bookmarks, each at four reaction times (0.05, 0.25, 1 and 5 seconds), on Kalshi 15-minute bitcoin markets that Study 7 left out. Written in `RULES.md` before any data from those markets was downloaded.
- **Why:** Jeff asked whether speed would change the results, and to test it across all his bookmarks.
- **Bar:** 3.68 for all 72 tests.
- **Reserve:** a quarter of the year's markets stays untouched to confirm anything that passes.

### 2026-12-17 · Study 8 data checks, before the run
- **Download:** GitHub job 50111838445. Every job passed, with no errors.
  - 8,086 markets on 347 days, January 1 to December 15, 2026. 24 had no trades.
  - 155,356,453 trades, none outside its market's window. Contracts match Kalshi's own volume exactly (11,896,993,889).
  - Binance BTCUSDT trades in 0.1-second steps for every market.
- **Made-up data:** 572 checks pass. The simulator and the separately written program agree on 12 made-up markets. A fair market passes no taking idea, and a planted 2-second lag is found at 0.05 to 1 second and lost at 5 seconds.
- **Trial:** GitHub job 50111246418, 12 markets on the two excluded days, counts only.
- **Next:** the one run of `study8.py`, then `verify8.py`.

### 2026-12-17 · Study 8 result: all 72 tests FAIL
- **The run:** one run of `study8.py`. The first try stopped while saving the result file (a number type the JSON writer rejects), before printing any result. Only that line was changed, then it ran. `verify8.py` rebuilt 221,027 fills on 24 raw markets and all 72 t-stats: MATCH.
- **Bar:** 3.68. Profits are daily averages in cents per contract, after fees.
- **Closest (first in line only):**
  - M3, favourite only, 0.05 s: +1.30¢, t = 3.57. It met every check except the t-stat. At 0.25 s: +1.27¢, t = 3.47. Last in line: −0.05¢ and −0.10¢.
  - M1, both sides, 0.05 s: +0.22¢, t = 4.14. It cleared the t-stat but failed prices 1¢ worse. Last in line: −1.35¢.
- **Resting orders by speed (0.05 / 0.25 / 1 / 5 s):**
  - M1 first: +0.22, +0.15, −0.17, −1.77. Last: −1.35, −1.42, −1.71, −3.06.
  - M2 first: −0.18, −0.28, −0.54, −1.61. Last: −1.46, −1.54, −1.74, −2.51.
  - M3 first: +1.30, +1.27, +1.02, −0.43. Last: −0.05, −0.10, −0.38, −1.79.
  - M4 first: −0.09, −0.12, −0.19, −0.72. Last: −0.36, −0.44, −0.62, −1.27.
- **Taking ideas by speed:**
  - T1 bitcoin first: +1.61, +0.91, −0.70, −1.87. At 0.05 s it made +3.9¢ in the first half of the year and −0.7¢ in the second (best t = 1.53). 54% of orders filled at 0.05 s and 36% at 5 s.
  - T2 fair value: +0.23, +0.03, −0.02, −0.36 (best t = 0.62).
  - T3 near close: −0.18, −0.04, −0.07, −0.84. Fewer than 310 signals filled.
  - T4 krajekis: −1.69, −1.73, −1.59, −1.29.
  - T5 vijn: −3.21, −3.19, −3.00, −2.80.
  - T6 4-minute rule: −3.63, −4.22, −4.13, −2.74.
  - T7 10-second flow: −0.55, −0.36, −0.74, −0.69.
  - T8 60-second flow: −2.91, −3.15, −3.28, −4.24.
  - T9 first-minute breakout: −0.54, −0.72, −1.14, −1.66.
  - T10 1-cent sniper: −0.16, −0.17, −0.29, −0.25.
- **Where speed matters (0.05 s better than 5 s by over two standard errors):** all eight resting tests, T1 (+2.9¢) and T2 (+0.6¢). It doesn't for T3 to T10.
- **Against the expected result written beforehand:** resting orders improved a lot with speed, and last in line lost at every speed, as expected. T1 and T2 gained among taking ideas, as expected. M3 first in line came out better than expected.
- **Caution on M3:** in Study 7, on the other half of the markets, resting buyers at 60¢ or more about broke even (+0.14¢ a contract, t = 0.86), and the cheaper side did better. Study 7 weighted by contracts, and M3 counts one contract per fill, at most once a second.
- **Reserve:** untouched. Nothing passed, so nothing is confirmed on it.
- **Count:** 86 attempts used. The next rule's bar is 3.68.

### 2026-12-17 · Study 9 registered (attempts 87 to 94)
- **What:** Study 8's M3 (rest on the favourite) at 0.25 seconds, unchanged, on the bitcoin reserve and on the ETH, SOL and XRP 15-minute markets. Written in `RULES.md` before any data from those markets was downloaded.
- **Why:** Jeff wants to know what it would take to make $1,000 a month on Kalshi. The answer turns on whether the edge is real and whether it exists on more than one coin.
- **The bitcoin reserve was set aside to confirm a pass.** Nothing passed in Study 8, so this is a new attempt that uses it, not a confirmation.
- **Bar:** 3.70. A separate go or no-go line for a live measurement is set in the rules.

### 2026-12-17 · Study 9 data checks, before the run
- **Download:** GitHub job 50124152013. Output of the counts check:
  - markets 55413 with data 55413 errors 0 [] outside 0 duplicates 0
  - BTC 8301 markets 347 days 2026-01-01 2026-12-15 trades 159021535 median 11846.0 none 9 | contracts 12268017849 kalshi 12268017849 off>1% 0
  - ETH 16565 markets 347 days 2026-01-01 2026-12-15 trades 41364076 median 1488.0 none 51 | contracts 1424780677 kalshi 1424780677 off>1% 0
  - SOL 16072 markets 339 days 2026-01-09 2026-12-15 trades 22600686 median 661.0 none 66 | contracts 616530491 kalshi 616530491 off>1% 0
  - XRP 14475 markets 306 days 2026-02-11 2026-12-15 trades 25214143 median 828.0 none 10 | contracts 706872487 kalshi 706872487 off>1% 0
- **Code:** M3 is Study 8's, unchanged. On a made-up tape the simulator and the separate program agree.
- **Next:** the one run of `study9.py`, then `verify9.py`.

### 2026-12-17 · Study 9 result: bitcoin first in line PASSES, the other seven tests FAIL
- **The run:** one run of `study9.py`. `verify9.py` rebuilt 13,277 fills on 24 raw markets and every t-stat: MATCH.
- **Bar:** 3.70. Daily averages in cents per contract at 0.25 seconds, no fee.
  - **BTC first in line (attempt 87): PASS.** +1.43¢, t = 4.13, 2,341,344 fills on 347 days. Halves +1.08¢ and +1.78¢. 1¢ worse: +0.43¢. Without the best month: +1.25¢. 10 of 12 months positive.
  - BTC last in line: FAIL. −0.15¢, t = −0.47.
  - ETH: first −0.27¢ (t = −0.60), last −1.47¢ (t = −3.22). Both FAIL.
  - SOL: first −0.17¢ (t = −0.41), last −1.68¢ (t = −3.67). Both FAIL.
  - XRP: first +0.09¢ (t = 0.30), last −1.21¢ (t = −3.82). Both FAIL.
- **Other speeds, BTC first in line:** +1.46¢ at 0.05 s, +1.22¢ at 1 s (t = 3.45), −0.15¢ at 5 s.
- **Go or no-go for measuring place in line:** go for BTC, no-go for ETH, SOL and XRP.
- **Against Study 8:** the same rule made +1.27¢ first in line and −0.10¢ last in line there. The two samples agree.
- **Against the expected result written beforehand:** bitcoin stayed positive but was not smaller, and the other coins did not earn more first in line. Both guesses were wrong.
- **What this means:** the first pass in the prediction lab, and it is for whoever is first in line. By the rules it is not a trade. It supports one next step: a live measurement of place in line on KXBTC15M.
- **Caution:** Study 7 found resting buyers at 60¢ or more about broke even when every contract counts. The edge here belongs to the first contract filled in each second, not to large orders.
- **Data left:** the year's bitcoin markets are used up. Half of the ETH, SOL and XRP markets are untouched.
- **Count:** 94 attempts used.

### 2026-12-17 · Measurement 10 registered (no attempt used)
- **What:** one week of Kalshi's live KXBTC15M order book and trades, to measure how near the front of the line a newcomer's single contract would get. Written in `RULES.md` before any recording.
- **Key:** Jeff made a read-only Kalshi key and stored it in the repo's GitHub secrets. A test confirmed its only permission is "read". The feed ran 9 ms behind with no missed messages in 45 seconds.
- **Counted period:** December 18 to 25, 2026 (UTC).
- **Trial recording (21:45 to 22:00 UTC, not counted):** 685,119 book changes and 48,924 trades. Every trade on Kalshi's own list was there, with no missed message. Counts only; no fill or score was looked at.
- **Fixed before the counted week, using the trial's counts:** every trade and the book change it causes share one millisecond, so trades and cancellations are now separated exactly (before: anything within 100 ms). Orders also now rest from second 60, as the rules say. Two programs agree on every fill in 8 made-up markets, and 23 hand-built cases pass.
- **Guard added to the reading (22:05 UTC, before the counted week):** if first in line doesn't clearly beat last in line that week, or the score lands above 1, the reading is UNCLEAR.
- **Recorder started 22:02 UTC.** It reruns itself through December 25, 00:16 UTC.
- **Restart fixed (23:53 UTC, before the counted week):** GitHub's hourly timer had not fired once since the recorder was added, so each run now queues the next one itself. The same step starts the one reading after the week ends. A small test workflow proved a run can start another; it has been removed. Recording and scoring code unchanged.

### 2026-12-18 · A look at the practice markets (no attempt used, not evidence)
- Jeff asked how the pretend orders are doing. The counted week stays closed. Only the 8 markets recorded before it are scored, and the script refuses any counted market.
- **Written before the look:** nothing seen here changes Measurement 10's rules, code or reading. Eight markets are two hours of trading, far too few to judge profit.
- **Practice look, 8 markets at 0.25 s (not evidence):** worst 1,581 fills, +$66.10 at settlement, place in line 0.32. Even 1,934 fills, +$85.97, place 0.46. Best 2,519 fills, +$113.46, place 0.59. About 4,300 contracts were ahead on arrival. Settlement profit swings about $32 a market, so two hours of it says almost nothing.
- **Noise in the score:** resampling the 8 markets gives a standard error of 0.035 on the worst version's place. One full day would bring the sampling noise in the estimated edge to about 0.02 cents. More days guard against days being different, not against noise. The gap between worst and best does not shrink with more recording; only real orders can close it.
- **The two programs** matched on 99.9% of fills in two overnight checks. On the practice markets the differences are the same fill at the same price, 1 to 159 milliseconds apart: ties decided by rounding on part-contract trades. Left as is.
- The counted week is still unopened.

### 2026-12-18 · Measurement 11 registered and the bot built (no attempt used)
- **What:** a real-money test of one-contract orders on KXBTC15M with a $25 stop, written in `RULES.md` before any real order. Jeff asked for small trades to see whether his $75 holds up. He switches it on himself.
- **Tests:** a fake exchange with real price-time lines that loses answers, drops fill messages, refuses requests and disconnects. Two runs, about 2,800 orders in the rough markets. Never more than 3 contracts a market, never two orders at once, never past the stop, nothing left resting, and the bot's profit matched the exchange's every time.
- A first test was weak because the fake market was crashing quietly. Crashes there now fail the test.
- **Practice on the real feed (15:15 UTC market, pretend orders, read-only key):** 19 orders, 3 bought, +$0.79. Not evidence.
- **Found before any real order:** Kalshi keeps cash separately on each exchange shard. KXBTC15M trades on shard 2 and the cash is on shard 0, so every order would have been refused. The bot checks this first and will not start until shard 2 has at least $3. Jeff moves the money himself.
- The tests covered about 640 fake markets and 3,900 orders in the two full runs.
- **First switch-on (15:40 UTC) stopped itself before trading.** The key and cash checks passed. The bot then took one "too many requests" answer at start-up for a refusal and quit. No order was placed. Start-up reads now wait and retry, and the check also tests the live feed with the fill channel.

### 2026-12-18 · Measurement 11 switched on by Jeff (15:44 UTC); Look 12 registered (no attempt used)
- **Live so far, 17:18 UTC:** 5 settled markets, 15 contracts, 10 won, -$1.20. 36 orders, no taker fills, never more than 3 a market.
- **Noticed:** the bot's 180-second gap and 3-contract cap mean it buys at about minutes 1, 4 and 7 only. Look 12 checks on used data whether that matters. It was written after seeing the five live markets above, but before any split of past data by time.
- The slow second version matched on 10,176 made-up fills.

### 2026-12-18 · Look 12 result: the edge is early, not late (used data, no attempt, not proof)
- 16,354 bitcoin markets on 347 days. Every market's totals equal what Studies 8 and 9 saved.
- **Early (minutes 1 to 8) against late (8 to 14), cents a contract:** first in line +1.81 against +0.53 (difference -1.28, t -4.23). Last in line +0.26 against -0.89 (difference -1.15, t -3.71). Past the line of 2 set beforehand, both ways.
- **The live bot's pattern** (3 buys, 180 seconds apart): first +1.33 (se 0.26), last -0.07 (se 0.26). All fills: +1.31 and -0.30. So the bot's early buys are not a handicap.
- **Description only:** buys on the first side again +2.05 first, +0.76 last. Buys after a switch -0.22 first, -1.65 last. One of many cuts, so it needs its own test on markets where the favourite rule has never been run.
- Nothing in Measurement 11 changes.

### 2026-12-18 · Study 13 registered (attempts 95 to 98)
- **What:** the bot's pattern as it is, and a tighter version (first 8 minutes, one side only), on Study 7's 16,516 markets. Written before any download. Two versions of the code agree on 3,937 made-up buys.
- **Live bot, 19:03 UTC:** 12 settled markets, 35 contracts, 28 won, +$2.55. 93 orders, no taker fills.

### 2026-12-18 · Study 13 result: all 4 FAIL (attempts 95 to 98)
- 16,516 markets, 39 with no trades, no errors. The second program matched on 96 of 96. Bar 3.71.
- **One side:** first +0.16 (t 0.44), last -1.32 (t -3.63). **As is (the live bot's pattern):** first +0.25 (t 0.92), last -1.24 (t -4.65). Daily averages in cents.
- **"One side" is not adopted.** It is no better than "as is": -0.07 first (t -0.43), -0.06 last (t -0.32), in cents a contract.
- **My expected result was wrong.** I expected "one side" to pass and "as is" near +1.3.
- **The bot's pattern, cents a contract:** the half used in Studies 8 and 9 gave +1.33 first and -0.07 last. This half gave +0.28 and -1.19, about 3 standard errors lower both ways. The two programs agree on 1,200 made-up cases and the yes share is the same in both halves (49.4% and 49.7%), so no mistake was found. The likeliest reading (a theory) is that the first half flattered the rule.
- **Both halves together:** first +0.80 (se 0.18), last -0.63 (se 0.18). At the practice places in line of 0.32, 0.46 and 0.59 that is about -0.17, +0.03 and +0.22 cents. The earlier month-by-month dollar projections used the flattering half only and are withdrawn.
- **Count:** 98 attempts used.
- **Live bot, 21:31 UTC:** 21 settled markets, 62 contracts, 45 won, +$0.62. 166 orders, no taker fills. The first session ended on time and the next one started by itself.

### 2026-12-21 · Measurements 10 and 11 to be read (written before either is computed)
- **Live bot:** stopped itself at 07:37 UTC December 20 when Kalshi stopped answering order reads. No resting order was left. Kalshi's records: 152 settled markets, 447 contracts, 315 won, +$2.44, 964 orders, no taker fills.
- **Measurement 10's end moved to 00:00 UTC December 21,** as Jeff was told on December 18. That change never reached the repo until now. No counted fill or score has been seen.
- Jeff asked for Measurement 11's reading now. How it is scored is written in `RULES.md` first.

### 2026-12-21 · Measurement 11 reading: STOP
- 152 markets with real fills; 145 recorded whole (7 fell in recorder handoffs). 427 contracts scored.
- **10-second move, cents a contract:** real fills -0.74. Study 8 first in line +0.25, last in line -0.82 on the same markets (gap 1.07, 90% range 1.00 to 1.14, so the ruler works).
- **Place in line 0.08** (90% range -0.28 to 0.42). Estimated edge -0.18 cents with the registered figures, -0.52 with Study 13's whole-year figures. Reading: **stop**.
- The real orders landed behind even Measurement 10's worst pretend order (0.33). Kalshi's own count: median about 9,300 contracts ahead when placed, about 7,800 half a second later.
- Settlement profit +$2.44 over the run is luck: the standard error over 152 markets is about $12.
- Fill times came from Kalshi's `ts` field in whole seconds, so each 10-second mark may start up to one second early. Not enough to change the reading.
- **Ended at Jeff's request (02:06 UTC December 21):** no bot run active, no resting orders, nothing open. The `predict-live-bot` and `predict-queue-record` workflows are switched off on GitHub.

### 2026-12-29 · Study 14 registered (attempts 99 and 100)
- **What:** the 15-minute bitcoin market against the hourly strikes that close at the same second. Part A counts how often their quotes leave a gap after both fees. Part B asks whether a small trader could have bought it at 0.25 and 1 second. Written in `RULES.md` before any price, trade or result was downloaded.
- **Probe (GitHub job 52430163163, prices and results hidden):** both markets settle on the same 60-second BRTI average, both carry the standard fee, and the strikes near the target trade most minutes.
- **Checks on made-up data:** hand-built cases pass. A fair pair of markets fails both speeds. A planted lasting gap is found. A first version of the planted gap (one market 8 seconds late) did not pass, so the test was changed to a lasting gap. The rules were not touched. A second program agrees on 3,744 orders.
- **Next:** a pipeline trial on the two excluded days, counts only, then the one run.
- **Trial (job 52431098013):** 12 of 12 hours paired, 306,670 trades, 155 of 168 minutes with quotes, no errors. At least one side won in every pair.

### 2026-12-29 · Study 14 result: both speeds FAIL, the idea is closed (attempts 99 and 100)
- **The run (job 52431390267):** 8,293 hours used, 323 skipped because a market was missing (mostly 6 to 9 a.m. UTC, and January), no errors. In every hour at least one side of every pair won, so the pairing is right.
- **Part A, the count:** 108,849 minutes with quotes. A gap above zero after both fees in 0.50% of minutes, 1 cent or more in 0.16%. 23% of the 1-cent gaps were still there a minute later. None of 1 cent or more in November or December.
- **Part B, bar 3.72:** 4,856 orders. 0.25 seconds: +3.07 cents a contract, t 2.80. 1 second: +3.01 cents, t 2.57. Both fail on the t-stat only.
- **Both sides filled** on 865 orders (0.25 s) and 592 (1 s), +6.5 cents a pair, none lost. In dollars, one contract each: $56.24 and $38.95 for the year. Median size on offer about 5 contracts. Full pairs a month at 0.25 s: 172 in August, 25 in October, 7 in November, 5 in December.
- **One side filled** on about 3,000 orders. Those made $51 and $41, a bet on bitcoin's direction, about 2 standard errors above zero.
- **Checks:** the second program matched on 23 of 23 stored hours, but those held only 7 orders (3,744 matched on made-up data). The fixed rule picked 24 hours and one had been skipped. The t-stats were recomputed separately and agree.
- **Against the expected result:** gaps under 1% of minutes and both speeds failing were right. Single sides were expected to lose and did not.
- **Count:** 100 attempts used.

### 2026-12-29 · alphadesk's audit, second opinion (no attempt used)
- Jeff asked for github.com/helicerat/alphadesk (commit c3eb8f6) to be used. Its code was read, its self-test passed 13 of 13, and `alphadesk audit` was run on daily results. It says how often luck alone would look as good, given the number of tries.
- **Study 14:** luck explains it 25% (0.25 s) and 35% (1 s) of the time at 100 tries.
- **Bitcoin favourite, first in line (Study 9), 94 tries:** luck under 1%, deflated Sharpe 0.93 against its bar of 0.95. It still can't be traded: Measurement 11 landed near the back of the line.
