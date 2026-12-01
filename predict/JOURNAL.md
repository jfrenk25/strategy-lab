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
