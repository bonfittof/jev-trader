# Report 15 — confronto Exit Engine dinamico / standard (31 dicembre 2026)

Test offline, non un collaudo del terminale/broker. 10 finestre distinte da gennaio 2024 a settembre 2026, 49.237.971 quote bid/ask, 205 giorni UTC con dati nella sessione. Ogni finestra riparte da EUR 3.000; risultati monetari aggregati, NON curva di capitale continua. Il file aprile 2026 è escluso: mediana bid 47,65 contro 4.764,17 nello storico M5, rapporto 0,01. Nessuna correzione arbitraria.

Regole congelate prima del replay: EMA 9/21 M5 e conferma EMA 36/120 M15/H1/H4/D1 su candele chiuse, 150 barre, ATR, max 10 ingressi, 2 posizioni stessa direzione Hedge, rischio stimato EUR 3, freno EUR 30, drawdown EUR 60, margine massimo EUR 150. Dynamic: soglia EUR 1,50, trailing EUR 0,50 minimo/circa 50%, inversione, timeout 45 min. Profili comparati sulle stesse quote.

Modello di esecuzione: 0,01 lotto con contratto ipotetico 100 oz/lotto (1 oz), FX fisso 0,92 EUR/USD, tick 0,01 USD, distanza broker minima 0,10 USD con buffer, FOK ipotizzato. Base: commissioni/costi ulteriori EUR 0,20 round-trip e slippage avverso USD 0,02 per invio/stop; stress EUR 0,50 e USD 0,10; leva proxy 1:100 oppure sensibilità 1:20. Spread bid/ask effettivo dai file. Stop/target controllati sui tick fra poll da 2 s, TP senza miglioramento di prezzo; segnali e trailing a poll. Nessuna latenza di rete/ritardo server esplicito, swap non disponibile. Margine nominale approssimato. Drawdown a campioni da 2 s, non tick-level completo. Storico precedente da parquet M5; nelle finestre attive barre bid ricostruite, resample UTC può differire dall'orario server MT5. Verifica di causalità: prefix ricalcolato senza futuro identico nelle ultime 80 righe di ciascuna finestra. Non riproduce esattamente ordine_check, freeze level e riempimenti del broker. Chiusura forzata a fine finestra se restano posizioni.

| Finestra | Standard n / P&L EUR | Dynamic n / P&L EUR |
|---|---:|---:|
| 2024-01-01 – 2024-01-31 | 2 / -0.02 | 2 / -1.65 |
| 2024-04-01 – 2024-04-30 | 9 / -6.16 | 9 / -7.77 |
| 2024-10-01 – 2024-10-31 | 27 / -16.47 | 27 / -5.05 |
| 2025-03-02 – 2025-03-31 | 8 / -14.78 | 8 / -5.48 |
| 2025-08-01 – 2025-08-31 | 8 / +13.21 | 8 / +9.97 |
| 2026-02-01 – 2026-02-27 | 0 / +0.00 | 0 / +0.00 |
| 2026-05-01 – 2026-05-31 | 0 / +0.00 | 0 / +0.00 |
| 2026-07-01 – 2026-07-31 | 0 / +0.00 | 0 / +0.00 |
| 2026-08-02 – 2026-08-31 | 0 / +0.00 | 0 / +0.00 |
| 2026-09-01 – 2026-09-15 | 0 / +0.00 | 0 / +0.00 |

| Scenario | Operazioni | Vincite | P/L EUR | DD massimo di singola finestra EUR | Giorni ≥40 EUR |
|---|---:|---:|---:|---:|---:|
| base/standard | 54 | 20 | -24.22 | 24.27 | 0 |
| base/dynamic | 54 | 29 | -9.97 | 10.36 | 0 |
| stress/standard | 0 | 0 | +0.00 | 0.00 | 0 |
| stress/dynamic | 0 | 0 | +0.00 | 0.00 | 0 |
| margin20/standard | 46 | 14 | -37.43 | 24.27 | 0 |
| margin20/dynamic | 46 | 22 | -19.95 | 10.36 | 0 |

Base: standard 37,0% win rate, profit factor 0,715; dynamic 53,7%, profit factor 0,799. Dynamic riduce perdita di EUR 14,24 (58,8%) ma non è profittevole. Vincita/perdita media dynamic 1,37/1,99 EUR. 34 giorni con P/L diverso da zero, 16 positivi e 18 negativi nel dynamic; 171 giorni senza P/L. Nessun giorno raggiunge EUR 40. 76 segnali nei cinque periodi 2026 validi: tutti bloccati per rischio al lotto minimo superiore al cap; nessun ingresso. Nel test stress costi, zero ingressi perché rischio o reward netto insufficienti; non prova robustezza. Leva 1:20: 46 trade, -37,43 standard / -19,95 dynamic. Esiti dynamic: 18 trailing SL, 14 timeout, 13 SL iniziali, 5 TP, 4 inversione; nessuna chiusura micro-profit esplicita nella simulazione.

Decisione: non aumentare rischio/volume per forzare operazioni. Verificare specifiche effettive del simbolo e costo presso demo, valutare compatibilità del lotto minimo con il cap e solo poi confronto su altri strumenti/contratti; non acquistare VPS solo sulla base di questi risultati. Dynamic mantenuto come profilo sperimentale, configurazione operativa invariata. Nessun ordine demo/live trasmesso.
