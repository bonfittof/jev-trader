# GOLD — report 01, baseline storica
Eseguito il 21 dicembre 2026.
Fonte pubblica di valutazione: https://github.com/getdata-finance/xauusd-5m-ohlcv-metals-historical-data/blob/main/XAUUSD_5m.csv
Blob GitHub f1496e97c406794e4a1287dfdb7d0058407c8c61. SHA256 CSV acb0d2f86b030a3ead93d92038ea27c21db6f5171acfec7a7c316faf90a9e3db.
35.954 barre dal 2026-03-26 02:30 UTC al 2026-09-25 20:40 UTC. OHLC validi, tempi crescenti, 136 intervalli non di 5 minuti (sessioni/possibili lacune). Fonte non IC Markets, tipo di prezzo bid/ask/mid e qualità indipendente non verificati. OHLC usati come proxy midpoint solo per screening. Nessuna garanzia di redditività.

Baseline già definita: EMA9/21, ATR14 stop 1.5 ATR, target 1.5R, capitale 10.000 USD, rischio simulato 0,25%, cap nozionale 1x, costi round trip ipotetici USD/oz. Nessuna leva reale, nessun ordine.

| Costo USD/oz | Rendimento intero | Trade | Win rate | Drawdown approssimato | Profit factor |
|---:|---:|---:|---:|---:|---:|
|0|+3.40%|1156|40.05%|6.58%|1.029|
|0.5|-8.82%|1141|40.05%|9.97%|0.924|
|1|-18.60%|1128|40.25%|19.18%|0.836|
|2|-35.41%|1105|40.27%|35.73%|0.677|

Controllo temporale: primo 70% fino al 3 agosto 2026 17:00 UTC e ultimo 30% da 17:05 UTC; simulazioni indipendenti, capitale ripristinato. A $0.50/oz: -7.81% e -1.14%. A $1/oz: -14.54% e -4.80%. Ultimo 30% già osservato: non è più un holdout intatto per nuove strategie.

Riproduzione: scaricare il CSV della fonte, verificare SHA256, rinominare la colonna datetime in time mantenendo i timestamp ISO e OHLC. Eseguire `python3 gold/backtest.py dati.csv --capital 10000 --roundtrip-cost 0.5` (ripetere con costi 0, 1, 2). Test sintetico del motore: PASS.

Conclusione: baseline respinta per costi non sostenibili, niente demo live o reale. Prossimi esperimenti: filtri regimi/volatilità, riduzione turnover, alternative trend e mean reversion; valutazione predefinita e test futuro non osservato; dati bid/ask e slippage reali, specifiche IC Markets, sensibilità alle sessioni, finanziamento overnight e gap. Non usare dati di questo report come segnale operativo o stima del profitto futuro.
