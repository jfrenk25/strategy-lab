# Volrix study

Rules: `lab/LAB_RULES.md`, section "Volrix study". Code: `volrix_study.py`. Results: `results/`.

## Where the Volrix data comes from
Volrix (app.volrix.ai/strategies) publishes 105 strategies with their rules in words and their full trade lists. The page reads them from
`api.volrix.ai/strategy-library/strategies` (the list) and `.../strategies/<slug>/report` (trades and days). On December 3, 2026 they were
read in Jeff's Chrome (no sign-in needed), packed into two files and copied into the session:

- `meta.json`: one record per strategy (rules, source, capital, costs, Volrix's headline numbers).
- `trades_days.txt`: every trade (exit time, P&L) and every trade day (date, P&L), delta-encoded. The first line holds a scale per strategy.

They are Volrix's published data, so they are not committed here. Part V1 needs them (`--raw DIR`); parts V2 and V3 use only lab data.
The strategy code itself sits behind a free Volrix sign-in and was not read.
