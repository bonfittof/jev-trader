# Research 10–11 — Cross-market search (Forex)

Offline research. Source FXCM public indicative bid/ask M1 candles https://github.com/fxcm/MarketData/blob/master/CandleData/README.md. 2026 direct FXCM week 20 EURUSD unavailable (404); direct Dukascopy tick download unavailable (503). FXCM 2024 week 35 downloads missing for all 3 symbols; 4 further files failed data checks (crossed bid/ask opening or closing). 65 accepted symbol-week files, 464,978 minute rows; fixed 2024/2025 weeks, 24 rules per market, 72 configurations (base and stress separately). Additional 24 GBPUSD weeks, 171,259 minute rows; 2025 weeks 1 and 29 unavailable. No FXCM data claimed to be IC Markets data. No order execution.

Rules: EMA9/21 crossing, 1h breakout, 2-sigma reversion, momentum first crossing 2 ATR; M5 signals from closed candles and 1min latency, maximum holding 15/60/240 minutes, fixed UTC session 07–20 or 13–16, no overnight (21 UTC exit). 3000 normalized EUR-equivalent units, reset independently per week; dynamic size 0.25% equity risk cap, 1x nominal exposure, 1% daily realized brake, 40-unit daily entry profit brake, 5% drawdown halt at completed trades, 1.5 ATR stop. Real bid/ask opens with assumed extra 0.7bp round-trip cost; stress 1.5bp. Stops modeled at stop or worse opening; intrabar fills unknown, no exact tick latency/liquidity; conservative minute extrema approximate drawdown, week resets preclude continuous equity/portfolio DD estimates. There is no exact currency conversion or broker lot/commission verification. Fixed UTC overlap hours not DST-adjusted.

No candidate met development gate (>=100 trades, PF>=1.15, positive in >=2/3 development weeks, positive base and stress). GBPUSD reversion/240/overlap was strongest diagnostic positive in 2024 and first 2025 sample; additional disjoint weeks invalidate robustness. Not a statistical proof of edge. 2023 extra backward check negative. 2025 secondary base positive only when combined, negative combined stress. Bootstrap intervals on additional weeks exploratory (independent week resampling approximation, not adjusted for search).

## Best development-ranked strategies (diagnostics)

|Asset|Policy|2024 trades/P&L/PF|2025 trades/P&L/PF|2025 stress P&L|
|---|---|---|---|---:|
|EURUSD|reversion/240/overlap/base|76/39.16/1.38|90/6.90/1.04|-15.06|
|GBPUSD|reversion/240/overlap/base|80/36.59/1.30|93/42.16/1.26|19.84|
|USDJPY|ema/240/overlap/base|74/67.63/1.58|82/-35.22/0.79|-55.23|

## GBPUSD frozen reversion / 240 min / 13–16 UTC

|Sample|Weeks|Trades|P&L base|P&L stress|
|---|---:|---:|---:|---:|
|2024 primary|10|80|36.59|17.37|
|2025 primary|12|93|42.16|19.84|
|2023 additional|13|103|-94.17|-118.59|

|2025 additional|11|88|-8.03|-29.13|


2025 additional bootstrap CI on mean weekly P&L: [-7.67, +6.68] base, [-9.72, +4.85] stress. No daily 40-unit target achieved for frozen candidate in any sample.

## Pooled ML

HistGradientBoosting two cost-aware return models trained on 23,400 2024 observations, fixed hyperparameters and 1.5bp expected net edge threshold, 60min horizon, same execution, 2025 only evaluation (already inspected for rule research, exploratory). All negative.

|Asset|Trades|P&L base|PF|P&L stress|
|---|---:|---:|---:|---:|
|EURUSD|195|-57.68|0.85|-104.31|
|GBPUSD|201|-123.86|0.71|-180.80|
|USDJPY|249|-56.98|0.88|-108.27|

No strategy approved for broker deployment. Reproduce: python gold/download_fxcm.py, python gold/research10.py, python gold/research10_validate.py (requires additional GBPUSD weeks 1,5,9,...49 in 2023/2025), python gold/research11_fx_ml.py. Source files via https://candledata.fxcorporate.com/m1/{asset}/{year}/{week}.csv.gz. Results JSON written locally by scripts.
