# Research 09 — Micro-scalping cash take profit

Offline historical simulation. User requested immediate exits at 0.50/1/2 net profit, and repeated entries. Tested 24 variants (trend M1/M5 alignment or adaptive M1, three cash targets, stop at 1x or 2x target, base/stress). Fix parameters before replay. Immediately reenter after assumed 250ms/1000ms delay while last completed M1 signal remains valid. No forced entries on missing signal. 5-minute timeout. Nominal exposure <=1x, 0.25% equity risk ceiling, 1% daily realized loss brake, 40-unit daily realized profit brake, 5% drawdown halt. Stop is virtual, actual next tick can exceed limits. Cost includes actual historical spread, extra 0.17/0.50 USD/oz. Constant EUR-equivalent normalization, not actual EUR account. No fees/FX/lot verification, no broker real orders. Historical time windows already examined (exploratory, not prospective holdout). Price-scale check and truncated signal causality assertion. Source https://github.com/simom1/XAUUSD-history. A bad-scale April 2026 file remains excluded.

Continuous run: 27,103,876 ticks, 109 available session days; all variants hit 5% halt in first source month, later quotes do not trigger trades. Independent reset diagnostic: three separately funded 2026 months; aggregate losses not a single equity curve. Neither run supports deployment. No variant reached 40 or 45 daily units.

## continuous

|Policy/target/stop multiplier/cost|Trades|P&L|Win %|Target hits|Wins sum|Loss sum|Mean seconds|Best day|Goal 40|Halted intervals|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|trend/0.5/1/base|454|-149.72|18.5|84|42.00|191.72|27.2|0.00|0|5|
|trend/0.5/1/stress|310|-150.35|6.1|19|9.50|159.85|2.8|0.00|0|3|
|trend/0.5/2/base|423|-150.02|40.4|158|80.22|230.24|113.5|0.00|0|5|
|trend/0.5/2/stress|228|-150.61|22.4|49|24.65|175.27|63.3|0.00|0|5|
|trend/1.0/1/base|429|-149.72|32.9|102|114.56|264.28|146.3|0.00|0|5|
|trend/1.0/1/stress|220|-150.62|16.4|28|31.71|182.33|76.0|0.00|0|5|
|trend/1.0/2/base|440|-148.72|45.2|161|173.61|322.33|179.0|0.00|0|5|
|trend/1.0/2/stress|214|-150.19|25.2|35|42.76|192.95|247.4|0.00|0|5|
|trend/2.0/1/base|421|-148.12|40.1|81|217.42|365.54|203.7|0.00|0|5|
|trend/2.0/1/stress|214|-150.00|24.8|6|41.95|191.96|265.6|0.00|0|5|
|trend/2.0/2/base|356|-148.11|42.4|57|175.48|323.59|259.7|0.00|0|5|
|trend/2.0/2/stress|213|-150.00|25.8|7|42.04|192.04|294.6|0.00|0|5|
|adaptive/0.5/1/base|443|-149.79|17.6|77|38.72|188.51|23.4|0.00|0|5|
|adaptive/0.5/1/stress|314|-150.03|7.0|22|11.00|161.03|5.0|0.00|0|3|
|adaptive/0.5/2/base|370|-149.81|38.9|143|71.59|221.40|61.0|0.00|0|5|
|adaptive/0.5/2/stress|212|-150.53|18.9|38|19.27|169.80|62.3|0.00|0|5|
|adaptive/1.0/1/base|326|-149.90|26.7|77|80.16|230.06|89.8|0.00|0|5|
|adaptive/1.0/1/stress|209|-150.52|14.4|23|25.37|175.90|74.7|0.00|0|5|
|adaptive/1.0/2/base|304|-149.80|40.1|104|110.55|260.35|174.3|0.00|0|5|
|adaptive/1.0/2/stress|169|-150.07|27.8|34|40.09|190.16|168.2|0.00|0|5|
|adaptive/2.0/1/base|306|-149.75|32.7|44|126.52|276.27|218.2|0.00|0|5|
|adaptive/2.0/1/stress|176|-150.22|25.6|17|53.10|203.32|198.1|0.00|0|5|
|adaptive/2.0/2/base|245|-149.17|34.3|38|107.20|256.37|261.1|0.00|0|5|
|adaptive/2.0/2/stress|161|-150.04|29.2|19|56.03|206.06|265.8|0.00|0|5|

- data/2024_10.parquet: 4264310 ticks, 2024-10-01 00:00:00+00:00 to 2024-10-31 23:59:00+00:00
- data/2025_08.parquet: 3617968 ticks, 2025-08-01 00:00:00+00:00 to 2025-08-31 23:59:00+00:00
- data/2026_05.parquet: 6009943 ticks, 2026-05-01 00:00:00+00:00 to 2026-05-31 23:59:00+00:00
- data/2026_07.parquet: 6730768 ticks, 2026-07-01 00:00:00+00:00 to 2026-07-31 20:57:00+00:00
- data/2026_08.parquet: 6480887 ticks, 2026-08-02 22:01:00+00:00 to 2026-08-31 23:59:00+00:00

## independent months

|Policy/target/stop multiplier/cost|Trades|P&L|Win %|Target hits|Wins sum|Loss sum|Mean seconds|Best day|Goal 40|Halted intervals|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|trend/0.5/1/base|1336|-450.22|19.4|259|129.50|579.72|12.5|0.00|0|3|
|trend/0.5/1/stress|873|-419.81|6.9|60|30.00|449.81|2.3|0.00|0|2|
|trend/0.5/2/base|1229|-450.19|43.7|536|268.03|718.21|44.2|0.00|0|3|
|trend/0.5/2/stress|738|-450.25|27.8|204|102.24|552.49|34.7|0.00|0|3|
|trend/1.0/1/base|1308|-449.14|34.0|432|436.65|885.79|68.5|0.00|0|3|
|trend/1.0/1/stress|749|-449.71|21.6|155|156.40|606.11|47.7|0.00|0|3|
|trend/1.0/2/base|1508|-441.33|53.8|755|775.43|1216.76|122.0|0.00|0|3|
|trend/1.0/2/stress|771|-445.54|44.6|300|313.17|758.72|140.6|0.00|0|3|
|trend/2.0/1/base|1625|-422.89|43.6|532|1178.48|1601.37|262.5|0.00|0|3|
|trend/2.0/1/stress|806|-441.45|35.4|174|414.35|855.80|177.1|0.00|0|3|
|trend/2.0/2/base|1681|-389.17|51.8|636|1422.58|1811.75|318.9|18.14|0|3|
|trend/2.0/2/stress|977|-435.16|45.9|306|702.64|1137.80|219.7|0.00|0|3|
|adaptive/0.5/1/base|1453|-449.06|22.1|321|160.50|609.56|12.8|0.00|0|3|
|adaptive/0.5/1/stress|622|-300.14|6.3|39|19.50|319.64|4.4|0.00|0|2|
|adaptive/0.5/2/base|1385|-446.84|46.4|640|320.27|767.11|37.0|0.00|0|3|
|adaptive/0.5/2/stress|815|-449.92|31.3|254|127.15|577.07|37.1|0.00|0|3|
|adaptive/1.0/1/base|1304|-447.57|34.2|429|433.73|881.30|57.5|0.00|0|3|
|adaptive/1.0/1/stress|782|-445.17|22.9|172|174.63|619.81|52.0|0.00|0|3|
|adaptive/1.0/2/base|1203|-441.50|51.1|562|578.04|1019.54|284.4|0.00|0|3|
|adaptive/1.0/2/stress|764|-442.35|44.4|321|325.26|767.62|370.8|0.00|0|3|
|adaptive/2.0/1/base|1372|-437.24|41.9|396|901.00|1338.24|308.2|26.75|0|3|
|adaptive/2.0/1/stress|759|-442.25|34.3|180|408.99|851.24|417.6|0.00|0|3|
|adaptive/2.0/2/base|1287|-433.71|47.2|399|925.95|1359.66|374.9|22.18|0|3|
|adaptive/2.0/2/stress|793|-432.00|40.2|218|496.38|928.38|476.2|0.00|0|3|

- data/2026_05.parquet: 6009943 ticks, 2026-05-01 00:00:00+00:00 to 2026-05-31 23:59:00+00:00
- data/2026_07.parquet: 6730768 ticks, 2026-07-01 00:00:00+00:00 to 2026-07-31 20:57:00+00:00
- data/2026_08.parquet: 6480887 ticks, 2026-08-02 22:01:00+00:00 to 2026-08-31 23:59:00+00:00

Reproduce from repository root:

`python gold/research09.py data/2024_10.parquet data/2025_08.parquet data/2026_05.parquet data/2026_07.parquet data/2026_08.parquet`

`python gold/research09.py --reset data/2026_05.parquet data/2026_07.parquet data/2026_08.parquet`
