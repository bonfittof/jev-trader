# Research 08 — Alternative GOLD strategies

2026-12-25. Offline only; no broker orders. Source: https://github.com/simom1/XAUUSD-history.
Development: April/October 2024, March/August 2025. Fresh chronological holdout: May/July/August 2026. Nonconsecutive months; no synthetic operations between months. 35,547,958 accepted ticks, 152 session days. Rejected April 2026 source file due to mixed price scales (45.53 to 4795.37 USD; ratio 105.32); March 2026 requested source URL returned 404. Excluded entire bad month and substituted May without changing strategy parameters. Prior sample files checked for gross scale anomalies, none found; no independent source validation. New gross scale check aborts if monthly max/min >2 or non-finite prices.

Eight fixed policies (pullback, mean reversion, fixed UTC session opening range breakout, adaptive routing; each M1/M5). Closed M15 trend and H1 efficiency ratio; prefix equivalence test passed. Adaptation is deterministic, not trained AI. Capital 3000 normalized EUR-equivalent units, fixed conversion assumption (not actual EUR settlement); continuous equity across months within each split, reset between development and holdout. Risk 0.25% and 1x nominal cap; one open position, 1% realized daily entry brake, 5% drawdown halt, 40-unit daily new-entry cap; no recovery sizing. Stop 1.5 ATR and target 2.25 ATR. Timeouts 30/90 min M1/M5. Entry 07–20 UTC; extra cost 0.17 USD/oz and 250ms latency. Stress 0.50 USD/oz and 1000ms. Exact historical bid/ask tick paths, stable source row order for same-ms ticks, no real fill guarantee; no actual FX, commissions, swap or lot-rule verification. P&L attributed to entry day; gap/last observed quotes may affect timing. Halt can exceed 5% in gaps; remaining days counted as no trades. No portfolio diversification. Fixed session hours are not exchange/DST calendars.

No policy qualifies for selection: all negative in development and holdout; fresh holdout is diagnostic, not validation of a selected strategy. No deployment.

## dev: 16,326,360 ticks

| Policy | Trades | P&L | Profit factor | DD % | 40 target days | Best day | Halt | Stress P&L |
|---|---:|---:|---:|---:|---:|---:|---|---:|
|pullback_1/base|231|-148.07|0.61|5.00|0|10.90|True|-148.99|
|reversion_1/base|224|-150.03|0.60|5.00|0|8.59|True|-150.22|
|session_1/base|293|-139.54|0.64|5.00|0|9.11|True|-143.94|
|adaptive_1/base|225|-149.57|0.56|5.00|0|2.98|True|-149.97|
|pullback_5/base|230|-18.75|0.96|2.39|0|26.69|False|-112.63|
|reversion_5/base|135|-135.59|0.66|5.00|0|14.63|True|-138.00|
|session_5/base|195|-86.45|0.81|3.84|0|14.22|False|-142.28|
|adaptive_5/base|288|-139.27|0.81|5.00|0|28.05|True|-140.98|

Inputs:
- data/2024_04.parquet: 4058725 ticks, 2024-04-01 00:00:00+00:00 to 2024-04-30 23:00:00+00:00
- data/2024_10.parquet: 4264310 ticks, 2024-10-01 00:00:00+00:00 to 2024-10-31 23:55:00+00:00
- data/2025_03.parquet: 4385357 ticks, 2025-03-02 23:05:00+00:00 to 2025-03-31 23:55:00+00:00
- data/2025_08.parquet: 3617968 ticks, 2025-08-01 00:00:00+00:00 to 2025-08-31 23:55:00+00:00

## holdout_clean: 19,221,598 ticks

| Policy | Trades | P&L | Profit factor | DD % | 40 target days | Best day | Halt | Stress P&L |
|---|---:|---:|---:|---:|---:|---:|---|---:|
|pullback_1/base|488|-111.18|0.86|5.00|1|44.68|True|-143.86|
|reversion_1/base|359|-129.84|0.76|5.00|0|13.02|True|-136.94|
|session_1/base|203|-50.00|0.84|3.71|0|16.80|False|-98.14|
|adaptive_1/base|513|-105.01|0.87|5.00|1|44.00|True|-124.86|
|pullback_5/base|203|-59.41|0.90|4.12|0|17.11|False|-131.65|
|reversion_5/base|160|-28.96|0.94|2.71|0|24.65|False|-41.56|
|session_5/base|77|-130.79|0.53|5.01|0|14.33|True|-131.75|
|adaptive_5/base|179|-120.11|0.80|5.00|0|26.51|True|-121.38|

Inputs:
- data/2026_05.parquet: 6009943 ticks, 2026-05-01 00:00:00+00:00 to 2026-05-31 23:55:00+00:00
- data/2026_07.parquet: 6730768 ticks, 2026-07-01 00:00:00+00:00 to 2026-07-31 20:55:00+00:00
- data/2026_08.parquet: 6480887 ticks, 2026-08-02 22:00:00+00:00 to 2026-08-31 23:55:00+00:00

Reproduce:

`python gold/research08.py dev data/2024_04.parquet data/2024_10.parquet data/2025_03.parquet data/2025_08.parquet`

`python gold/research08.py holdout_clean data/2026_05.parquet data/2026_07.parquet data/2026_08.parquet`

Source filenames are YYYY/xauusd_YYYY_MM.parquet. SHA256:
6d7cdbed4598067e7c7f8b6635712a5208d60327f9a399016c702ffc66b32767  data/2024_04.parquet
c1fdcd51d7d10d35e38269ee1b6b90d28760660567a8ca9c427a57de5a0b094c  data/2024_10.parquet
7a121ca3adbdb5a41263ca31d3ce10bd708e6a13f2531e6af69d7c431e585f05  data/2025_03.parquet
517ce2f95e9960e8825ea8b459b52e143633903a317b0b178b2c2df8cab9ce3c  data/2025_08.parquet
d590a0d0fe7bfc97448a97ea7f15821388d6f40cb0861943dd24f9c9faf854c6  data/2026_05.parquet
6cf0b6b30994a3cbadca8fcfb1e5859cdd99d0dfba0ce3eae69ced05f531fd01  data/2026_07.parquet
1d91eb73dd6e42b906bb48224dc44573baf5ca4e60eea4ba243813b2073a8ba7  data/2026_08.parquet
496be237a2fbe3dd78945759d9b798cf2c10cc808aeec6e9ff5fbc2b9b701789  data/2026_04.parquet
