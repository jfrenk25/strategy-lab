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
