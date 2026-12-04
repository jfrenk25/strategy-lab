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

## Study 17 (SPX same-day options)
Rules: `lab/LAB_RULES.md`, section "Study 17". Code: `spx0dte_qc.py`, which runs only in QuantConnect's cloud (the lab has no option prices).
QuantConnect printed the results to its terminal and log; they were copied by hand into `results/study17_spx0dte.json`.
`study17_judge.py` applies the five registered checks to that file and checks that the numbers add up.
