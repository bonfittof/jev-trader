# GOLD — fase 1 (ricerca, solo simulazione)

Mercato: XAU/USD, candele M5 complete. Nessuna connessione a broker, nessuna chiave API, nessun ordine reale.

## Esecuzione
Da root del repository:
```sh
python3 gold/backtest.py --self-test
python3 gold/backtest.py dati.csv --capital 10000 --roundtrip-cost 0.50 > report.json
```

Dati CSV da un feed XAU/USD verificato, con intestazione `time,open,high,low,close`, timestamp ISO 8601 con fuso orario (inizio della candela M5), prezzi midpoint USD/oncia, ordine cronologico e candele chiuse. Non includere la candela corrente incompleta. Il capitale e costo di esempio sono ipotesi di ricerca, non consigli o costi verificati.

## Motore
Baseline non AI: incrocio EMA 9/21 su candele chiuse, ingresso all'apertura successiva, ATR14, stop e target ipotetici, una posizione, senza leva simulata. Se stop e target vengono toccati nella stessa candela si usa lo stop. Le aperture oltre lo stop possono subire perdite maggiori. Non si apre una posizione dopo un intervallo irregolare tra candele. Limite perdite giornaliere realizzate: blocco di nuove entrate al superamento della soglia. Report JSON con operazioni, P&L, win rate, profit factor e drawdown approssimato di chiusura/mark-to-market.

## Prima della demo online
- Importare storico reale e controllare fonte, timezone, buchi, qualità e sessioni.
- Sostituire il costo costante con bid/ask, commissioni, slippage variabili, finanziamento overnight e specifiche contrattuali del broker.
- Separare dati di sviluppo da dati fuori campione, stressare costi e gap; confrontare baseline semplici.
- Validare con forward test e feed demo; nessun risultato sintetico è una prova di profitto.
- Implementare controlli di riconnessione, ordini idempotenti, stop server-side, riconciliazione e arresto di emergenza prima di qualsiasi esecuzione demo.
- AI e dashboard sono sviluppi futuri, non presenti in questa versione.

Il self-test utilizza candele artificiali, verifica contabilità, riproducibilità e trattamento degli stop; non verifica la redditività. I risultati non includono ancora tutti i costi reali, il drawdown è approssimato e le quantità frazionarie non rispettano ancora la dimensione minima del contratto del broker.
