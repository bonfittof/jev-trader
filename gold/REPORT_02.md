# GOLD — report 02: tre strategie
21 dicembre 2026. Stessa fonte/dati e split del REPORT_01.md. Nessun dato IC Markets, nessun ordine. Prezzi OHLC trattati come proxy midpoint; costi ipotetici round trip USD/oz. Il 30% finale era già osservato nella baseline, dunque questo è screening esplorativo e non validazione indipendente.

Regole fisse: EMA M15 20/50 e H1 10/30 su candele complete UTC per breakout e pullback; breakout chiusura oltre 24 barre precedenti, pullback attraversamento EMA20 M5 concorde con trend; mean reversion rientro dalla soglia z-score 2 su 20 chiusure precedenti se differenza EMA M15 contenuta. Entrate 07:00–20:00 UTC, non calendario DST; max durata posizione 2 ore, stop 1.5 ATR14, target 1.5R, capitale 10.000 USD, rischio 0,25%, cap nozionale 1x, freno nuove entrate al -1% realizzato giornaliero. Esecuzione apertura successiva, stop prima del target se entrambi toccati, gap stop all'apertura. Quote frazionarie, mark-to-market a fine barra; no commissioni variabili, slippage reale, funding, min lotti o news. I filtri e la durata cambiano anche rispetto alla baseline, dunque non isolano singoli contributi.

| strategia | costo | primo 70% (%; trade; DD%) | ultimo 30% (%; trade; DD%) |
|---|---:|---|---|
| Breakout | 0.5 | -5.81; 324; 8.28 | +0.43; 163; 1.71 |
| Breakout | 1 | -8.94; 324; 10.49 | -1.26; 163; 2.66 |
| Breakout | 2 | -14.56; 324; 15.81 | -4.56; 163; 5.34 |
| Pullback | 0.5 | -3.58; 455; 5.07 | -4.78; 195; 5.82 |
| Pullback | 1 | -8.28; 455; 8.98 | -6.50; 194; 7.42 |
| Pullback | 2 | -16.54; 451; 16.81 | -10.12; 194; 10.79 |
| Mean reversion | 0.5 | -4.97; 580; 6.80 | -9.28; 242; 9.91 |
| Mean reversion | 1 | -10.60; 579; 12.00 | -11.35; 241; 11.93 |
| Mean reversion | 2 | -20.36; 578; 21.32 | -15.21; 233; 15.21 |

Riproduzione: normalizzare CSV come nel report 01 e lanciare python3 gold/research02.py dati.csv. Controllo invariabilità segnali al prefisso: PASS, non sostituisce test completi; asserzione contabile PASS. Nessuna strategia supera le due finestre. Nessuna è promossa al demo automatico. Passo successivo: ottenere storico nuovo bid/ask da altra fonte, fissare metriche e comparare baseline e modello ML semplice con validazione temporale; non continuare a ottimizzare su questi stessi dati.
