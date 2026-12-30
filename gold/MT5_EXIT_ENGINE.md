# Exit Engine dinamico — profilo sperimentale demo

Il profilo base SL/TP resta disponibile. Il nuovo profilo va selezionato con
--dynamic-exit durante l'anteprima e, solo dopo collaudo, l'operatività demo.
Non ha prove di redditività. Non è stato eseguito su un terminale reale.

## Regole ipotizzate
- Il broker conserva sempre SL e TP iniziali; il bot non rimuove o allarga
  la protezione, non aumenta il volume, non apre una posizione inversa.
- Quando il P/L stimato netto raggiunge 1,50 EUR e il differenziale EMA M5
  non progredisce nella direzione del trade, valuta la chiusura. Se accelera
  o il segnale di momentum non è disponibile, valuta il trailing stop.
- Il trailing tenta di proteggere almeno 0,50 EUR e circa il 50% del profitto
  stimato corrente compatibilmente con la distanza minima/freeze del broker.
  Se non può proteggere almeno EUR 0,50, lascia invariato lo SL. Usa una
  riserva di slippage di almeno 10 punti o spread, non una garanzia.
- Un'inversione EMA 9/21 su candela M5 chiusa dopo l'apertura può chiudere
  prima del target, anche in perdita. Dopo 45 min tenta la chiusura alla
  prima quotazione valida. Non promette un'uscita in un mercato chiuso.
- L'importo netto è stima tramite order_calc_profit, swap e costo round-trip
  configurato. Commissioni effettive e slippage possono risultare diversi.
- Gestisce solo posizioni del magic JEV, XAU/USD, su EUR demo Hedge;
  nel netting conserva il profilo broker SL/TP. Verifica ticket, volume,
  conto, quote recenti e order_check; non compete con SL/TP già raggiunti.
- Esegue al massimo un intervento per ciclo (circa 2s oltre ai tempi API).
  Se due posizioni necessitano intervento, la seconda attende un ciclo.
  Gli ingressi non vengono eseguiti nello stesso ciclo di un'uscita.
- La pausa ingressi e i freni giornalieri non disattivano la gestione
  delle posizioni aperte, ma interrompere il processo lascia soltanto SL/TP.
- Esiti incerti bloccano nel registro persistente sia nuovi ingressi che
  ulteriori interventi: riconciliare manualmente sul terminale. Nessun retry
  automatico; non cancellare il registro.
- Il limite di 10 tentativi nuovi ingressi, 2 posizioni, EUR 30 freno
  giornaliero ed EUR 3 rischio stimato per ingresso non cambia.

## Avvio in anteprima, su Windows
    py gold/mt5_demo_executor.py --account NUMERO_DEMO --server SERVER_DEMO --cost-eur COSTO_STIMATO --dynamic-exit --watch

Il flag --arm-demo abilita invii solo dopo collaudo e autorizzazione esplicita.
Senza tale flag l'Exit Engine valuta richieste ma non trasmette ordini. La
dashboard mostra profilo, azione, ragione e ultimo intervento confermato.

## Verifica
    python -m unittest discover -s gold -p "test_mt5*.py" -v

48 test tecnici complessivi, inclusi 12 test dell'Exit Engine con Fake MT5:
chiusura al microprofitto, trailing BUY/SELL non peggiorativo, timeout,
inversione, anteprima, stale quote, richiesta incerta, protezione già
raggiunta, vecchio segnale, conto reale e fallback netting. Non sono test
di strategia, performance finanziaria o integrazione reale.
