# Research 07 — MTF and ML at 3000 account units

2026-12-23. Offline only; no broker orders. Source https://github.com/simom1/XAUUSD-history. Seven nonconsecutive intervals (September 2026 partial). 30,016,373 ticks, 140 quote-session days. ML trained using 283,362 observations before 2024.

Fixed policies: EMA9/21 M5 crossover, M15/H1 alignment, context requiring H4 or D1 confirmation, all four higher timeframes aligned, MTF breakout, strict EMA+ML, strict MTF+ML. Closed higher bars (UTC-aligned) only, historical M5 warmup before each interval; causality asserted for a truncated prefix.

3000 normalized EUR-equivalent units, constant conversion assumption; no FX spread or tax. Independent reset per interval, within-period compounding at 0.25% sizing, nominal cap 1x, 1% realized daily entry brake, 5% drawdown halt, 1.5 ATR stops and 2.25 ATR targets, 2h timeout, 07–20 UTC entries, max spread 0.50 USD/oz. Bid/ask replay plus 0.17 USD/oz extra cost, 250 ms assumed latency; stress 0.50 and 1000 ms. No forced entries; fixed daily target blocks new positions, not hard guaranteed limits. Daily P&L attributed to entry day (normally intraday); gaps may cross days, final sample quote used for unfinished positions. No broker-specific cost or lot validation. No continuous portfolio equity across intervals. Prior February data already examined, so not all samples are fresh holdout.

|Policy|Trades|Total P&L|Win %|PF|Worst interval DD %|Positive periods|40/45 target days|Stress P&L|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|ema/40|798|-251.17|40.1|0.87|4.89|2|0/0|-530.54|
|mtf_m15_h1/40|248|-179.22|36.7|0.72|2.71|1|0/0|-278.75|
|mtf_context/40|201|-156.13|36.3|0.69|2.08|1|0/0|-225.83|
|mtf_all/40|111|-65.64|38.7|0.74|1.65|4|0/0|-103.15|
|breakout_context/40|408|-322.15|36.3|0.71|4.44|1|0/0|-464.55|
|ema_ml/40|3|33.41|100.0|n/a|0.29|1|0/0|32.54|
|mtf_context_ml/40|0|0.00|0.0|n/a|0.00|0|0/0|0.00|

All target/no-target runs identical: no target reached. ML had three trades in February 2026 only; insufficient evidence. No strategy approved for live execution.

## Monthly results, target 40

|File|Ticks|Days|EMA|M15/H1|Context|All|Breakout|EMA ML|MTF ML|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|data/jan24.parquet|2346574|22|-28.25|-69.71|-50.37|-23.71|-66.62|0.00|0.00|
|data/2024_04.parquet|4058725|22|-124.44|-51.82|-40.93|-44.83|0.17|0.00|0.00|
|data/2024_10.parquet|4264310|23|-45.35|-2.58|0.69|1.86|-83.11|0.00|0.00|
|data/2025_03.parquet|4385357|21|-43.98|-22.76|-9.87|1.05|-3.22|0.00|0.00|
|data/2025_08.parquet|3617968|21|-86.85|-14.35|-11.74|-5.75|-59.87|0.00|0.00|
|data/2026_02.parquet|7954502|20|45.49|6.80|-10.73|0.67|-104.75|33.41|0.00|
|data/2026_09.parquet|3388937|11|32.23|-24.80|-33.18|5.06|-4.75|0.00|0.00|

Run: `python gold/research07.py data/xau.parquet data/jan24.parquet data/202*.parquet`. Download source M5 parquet into xau.parquet and monthly tick files matching the table (jan24 = 2024_01). Output data/research07_results.json.

SHA256 input files:

6d7cdbed4598067e7c7f8b6635712a5208d60327f9a399016c702ffc66b32767  data/2024_04.parquet
c1fdcd51d7d10d35e38269ee1b6b90d28760660567a8ca9c427a57de5a0b094c  data/2024_10.parquet
7a121ca3adbdb5a41263ca31d3ce10bd708e6a13f2531e6af69d7c431e585f05  data/2025_03.parquet
517ce2f95e9960e8825ea8b459b52e143633903a317b0b178b2c2df8cab9ce3c  data/2025_08.parquet
80b15484bd6cdcc4c94406c6bcee236c5ab5c58e216926feee1e3785075a00af  data/2026_02.parquet
ec2989a76be5997c1612969a6afe6deec65d40c6f5ee9e2a54911c70ea3b93b1  data/2026_09.parquet
8750baa8789849538b868e137419bdfc48e183612496231a820bc48ef18929dd  data/jan24.parquet
e9c9f2c628d0c1c1a61c6a2a1c13b103fcaf1cbdd994e0b295d0feda8b871847  data/xau.parquet
