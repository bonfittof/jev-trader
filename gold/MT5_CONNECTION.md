# JEV AI QUANT — fase 1: connessione MetaTrader 5

Obiettivo: verificare la connessione al terminale desktop MT5 con un conto
demo in EUR, prima di attivare un server a pagamento e prima di inviare ordini.

## Stato

- Il bridge legge conto, capitale, posizioni, spread e disponibilità di
  120 candele chiuse M5/M15/H1/H4/D1.
- Non invia né modifica ordini. Non integra ancora i segnali del paper bot.
- Blocca conti non demo, valuta diversa da EUR e cambio conto durante
  la sessione. Non conserva login o password.
- 3.000 EUR è solo il capitale di riferimento; non altera il saldo del
  broker e non costituisce un limite operativo.
- I nove test utilizzano un terminale simulato; nessun test reale su Windows.
- Disponibilità dei dati non significa strategia validata o profittevole.

## Avvio quando sarà disponibile Windows

1. Installare MetaTrader 5 desktop e Python 3 a 64 bit.
2. Accedere nel terminale desktop allo stesso conto demo EUR visibile su
   iPad, usando le credenziali direttamente nell'applicazione.
3. Dalla cartella del repository eseguire:

    py -m pip install MetaTrader5
    py gold/mt5_bridge.py --symbol XAUUSD

   Se il nome del simbolo è diverso, usare il nome esatto dal terminale.
   Per monitoraggio continuo aggiungere --watch. Non eseguire la modalità
   watch in più processi sullo stesso file di stato.
4. Controllare il risultato JSON: DEMO_READ_ONLY, valuta EUR,
   market_data_ready true durante un mercato attivo e
   orders_enabled_by_bridge false. Il file mt5_status.json è locale.
   Controllare anche timestamp e saldo; uno stato vecchio non è prova di
   connessione attuale. Non pubblicare il file con dati del conto.
5. In caso di mercato chiuso ripetere a mercato aperto.
6. Solo dopo un test reale riuscito implementare/validare l'esecuzione
   demo con limiti, stop loss, riconciliazione e controllo dei costi.

## Test senza MT5

    python -m unittest discover -s gold -p test_mt5_bridge.py -v
    python gold/paper_bot.py --self-test

Non è necessario il VPS per scrivere o testare il codice simulato,
ma serve un terminale Windows raggiungibile per la prova effettiva.
