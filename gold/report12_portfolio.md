# Research 12–14 — Long/cash diversified trend

2026-12-26. Offline research; no broker or real orders. Data: Binance public spot 1h klines (https://github.com/binance/binance-public-data), BTCUSDT and ETHUSDT, 2022–2025 96 monthly files, 35,063 common hourly observations per asset. One missing hour 2023-03-24 13:00 UTC excluded, not imputed. Additional Jan–Nov 2026 22 monthly files. Binance spot prices are not IC Markets CFD quotes. USD/USDT normalized EUR-equivalent equity without actual FX conversion; fees and spread/slippage modeled as 15bp per side base, 30bp stress. Daily closed-bar signals, execute 01:00 UTC at recorded hourly open, 2 percentage point no-trade band, cash/long only, no leverage. Conservative risk target 5% or 10% annualized, using rolling 30-day vol and half risk budget per crypto asset, max 25% weight per asset. 5% observed hourly DD halt (not guaranteed; gaps and intrahour movements not modeled), no auto restart. Buyhold benchmark exempt from halt. Final liquidation included. Equity reset at start of each analytical period; within-period compounding. Dev 2022–23, holdout 2024–25, frozen dev-ranked candidates separately tested 2026. Candidate selected as highest dev P&L among policies with no dev halt and positive both cost scenarios: SMA50 5% risk target. Annual slices are independent resets, not additive. 2022 negative; 2023+ positive, limited regime coverage. No formal proof of statistically significant excess return; multiple comparisons, correlated assets, simulated fees.

Index proxy: FRED SP500 (price index excludes dividends), NASDAQ Composite (not Nasdaq-100), and public gold M5 archive daily closes aligned on common days. 2019–23 dev, 2024–25 holdout, Jan–Nov 16 2026 fresh. Previous daily data used, next observation close price proxy; no exact bid/ask, spreads, commissions, financing, lot constraints, tracking error or executable index products. Assume 10bp/20bp per side cost, same EUR-equivalent normalization, 5% observed daily DD halt, no leverage, 5/10% annual vol budget, equity group half risk, gold half; 2pp no-trade band. Dev-ranking criterion same; selected MOM60/5% (not higher holdout EMA). 2026 positive but marginal. FRED price indices are not directly tradable. Not suitable for live deployment; require broker-specific tradable instrument data.

## Crypto

|Policy|Dev P&L|Dev max DD %|Holdout P&L|Holdout max DD %|Holdout stress P&L|Days >=40|
|---|---:|---:|---:|---:|---:|---:|
|sma50/0.05/base|188.69|4.13|267.68|3.92|245.02|0|
|sma50/0.10/base|-138.78|5.45|249.80|5.16|243.90|4|
|ema20_80/0.05/base|24.89|4.46|55.64|5.03|55.16|0|
|ema20_80/0.10/base|-140.87|5.30|285.39|5.06|280.73|4|
|mom30/0.05/base|175.48|4.01|248.97|3.21|216.28|1|
|mom30/0.10/base|-134.71|5.10|110.19|5.02|97.14|5|
|channel20_10/0.05/base|93.44|4.23|170.72|3.84|155.10|0|
|channel20_10/0.10/base|-95.29|5.10|186.69|5.06|179.46|3|
|risk_benchmark/0.05/base|-103.56|5.16|239.94|4.97|235.15|1|
|risk_benchmark/0.10/base|-50.68|5.14|285.39|5.06|280.73|4|
|buyhold/base|-707.22|69.63|2054.00|44.57|2038.86|255|

## Index proxies

|Policy|Dev P&L|Dev max DD %|Holdout P&L|Holdout max DD %|Holdout stress P&L|Days >=40|
|---|---:|---:|---:|---:|---:|---:|
|sma50/0.05/base|175.64|4.44|485.08|2.20|441.87|0|
|sma50/0.10/base|210.97|5.01|1015.05|4.29|917.67|6|
|ema20_80/0.05/base|230.60|3.22|672.52|2.72|665.06|0|
|ema20_80/0.10/base|290.03|5.39|295.79|5.10|285.68|0|
|mom60/0.05/base|262.93|3.62|566.05|2.67|540.48|0|
|mom60/0.10/base|356.31|5.09|1213.72|4.90|1151.21|7|
|risk_benchmark/0.05/base|39.44|5.44|665.18|2.87|665.34|1|
|risk_benchmark/0.10/base|-148.39|5.40|295.79|5.10|285.68|0|
|buyhold/base|1455.48|25.10|2103.85|13.44|2093.65|41|

## Frozen candidates

|Candidate|Period|Profit base|Profit stress|DD base %|Goal 40|Mean/day|
|---|---|---:|---:|---:|---:|---:|
|BTC/ETH SMA50|dev|188.69|165.36|4.13|1|0.26|
|BTC/ETH SMA50|holdout|267.68|245.02|3.92|0|0.37|
|BTC/ETH SMA50|2026 fresh|90.48|77.96|2.57|1|0.27|
|Indices/gold MOM60|dev|262.93|216.94|3.62|0|0.26|
|Indices/gold MOM60|holdout|566.05|540.48|2.67|0|1.13|
|Indices/gold MOM60|2026 fresh|14.28|2.07|2.92|0|0.06|

Crypto yearly reset diagnostics SMA50/0.05: 2022: -108.24, 2023: 308.04, 2024: 177.87, 2025: 84.78

Conclusion: first plausible research candidate for prospective paper monitoring, not evidence of 40/day or verified profitability. No capital deployment.

Reproduction: python gold/download_crypto.py; python gold/research12_crypto.py; python gold/research13_index.py (FRED CSV and XAU parquet); fetch 2026 monthly archives using download_crypto.get; python gold/research14_frozen.py. Source FRED: https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500,NASDAQCOM&cosd=2020-01-01&coed=2026-11-17.
