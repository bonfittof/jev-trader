# GOLD — report 03: ML cronologico
21 dicembre 2026. Nuovo archivio: https://github.com/simom1/XAUUSD-history/blob/main/XAUUSD_OHLC_M5-D1_2026-11-17/M5_2018-09-14_2026-11-17/XAUUSD_M5.parquet
SHA256 e9c9f2c628d0c1c1a61c6a2a1c13b103fcaf1cbdd994e0b295d0feda8b871847.
579531 barre, 2018-09-13 22:00 UTC – 2026-11-17 06:10 UTC; dati OHLC attribuiti dal fornitore a Infinox MT5, non verificati indipendentemente, non IC Markets. OHLC proxy, spread reale e slippage non usati. Capitale 10k USD virtuale, nozionale 1x, rischio 0,25% simulato, frazioni di oncia non validate, freno nuove entrate a -1% perdite chiuse giornaliere.
Due regressori sklearn HistGradientBoosting per rendimento long e short normalizzato ATR; target ingresso apertura successiva, stop 1.5 ATR, uscita temporale 30 minuti. 14 feature causali di prezzi, volatilità, momentum e tick volume, sessione UTC. Training 2019–2023: 283362 campioni con sufficiente storia e orizzonte continuo. Soglia fissa previsione lorda 1 USD/oz. Comparator momentum 12 barre con forecast ipotetico pari a un ATR. Nessuna ottimizzazione sui test, nessun Jev/TimesFM, nessun ordine. Finestra 2026 limita a ottobre–novembre per escludere date già esaminate nei report precedenti. 2024 e 2025 non usati per fit. Test futuri dovranno usare dati nuovi. Controllo invariabilità feature su prefisso 10000 barre e contabilità: PASS. 
| Finestra | costo USD/oz | N ML | ML rendimento % | DD % appross. | PF | momentum rendimento % |
|---|---:|---:|---:|---:|---:|---:|
|2024|0.5|7|+0.02|0.61|1.037|-69.82|
|2024|1|7|-0.10|0.62|0.841|-87.66|
|2024|2|7|-0.31|0.64|0.533|-93.35|
|2025|0.5|86|-0.85|3.78|0.892|-58.95|
|2025|1|86|-1.82|4.13|0.779|-80.33|
|2025|2|86|-3.58|4.81|0.593|-91.30|
|ott–nov 2026|0.5|15|-1.05|1.43|0.459|-11.51|
|ott–nov 2026|1|15|-1.19|1.51|0.410|-17.01|
|ott–nov 2026|2|15|-1.43|1.69|0.328|-25.64|

I test sono separati: capitale ripristinato ad ogni finestra. I rendimenti relativi non sono confrontabili direttamente con i report 01/02 perché dati e regole differiscono. Momentum è un semplice comparatore ad alto turnover, non un benchmark di mercato esaustivo. Il modello ML opera molto poco; non ha dimostrato vantaggio economico. Non promuovere a demo automatica o reale. Testare dati bid/ask effettivi e un protocollo forward fuori campione prima di spendere per VPS. 
Riproduzione: Python 3.12, numpy 2.3.5, scikit-learn 1.8.0, pandas e pyarrow; eseguire python gold/research03.py XAUUSD_M5.parquet.
