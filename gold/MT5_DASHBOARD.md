# JEV AI QUANT · dashboard privata

Dashboard responsive con dati del conto demo, stato dell'esecutore, equity
campionata, P/L realizzato oggi/settimana/mese (UTC), posizioni JEV aperte e
ultime 50 chiuse, win rate giornaliero, risk state e motivazione dell'ultima
decisione e ultimo intervento dinamico confermato. Nessuna cifra di trading di esempio viene inserita nella UI.

## Installazione
Da una stessa cartella di lavoro (repository) nel Windows remoto:
1. Avviare MT5 e l'esecutore in anteprima secondo MT5_DEMO_EXECUTION.md
   (usare --watch per la telemetria continua).
2. In una seconda finestra eseguire:

       py gold/dashboard_server.py

3. Aprire nel browser del PC remoto http://127.0.0.1:8765.
   Dal proprio iPad entrare nel PC Windows tramite Windows App.
   Il server ascolta solo in loopback. Non esporre la porta su Internet,
   non aprirla nel firewall. L'accesso diretto da Safari su iPad richiederà
   una connessione privata autenticata, non implementata in questa fase.

## Comandi
- Pausa ingressi crea il flag locale jev_pause.flag. L'esecutore lo verifica
  nel ciclo e subito prima della prenotazione dell'ordine. Un ordine già in
  trasmissione potrebbe completarsi. Le posizioni aperte NON sono chiuse;
  restano sul broker con SL/TP.
- Consenti ingressi rimuove il flag solo quando l'esecutore ha uno stato
  recente. Non avvia il processo né lo arma, non modifica limiti o stop
  e non consente conti reali.
- Se il servizio non scrive dati da 15 secondi, l'interfaccia rimuove le
  metriche non più attuali e mostra stato non connesso.
- Il freno giornaliero in demo è EUR 30, rischio stimato EUR 3 per ingresso,
  massimo due posizioni Hedge e 10 tentativi giornalieri.
- I periodi P/L includono solo deal buy/sell attribuibili a una posizione
  JEV con ingresso identificato dal magic number, includendo commissioni,
  swap e fee associate ai deal; eventuali costi separati dal broker sono
  esclusi. Le metriche storico possono essere ritardate fino a 15 secondi.
  Il grafico equity viene campionato ogni 30 secondi e conserva al massimo
  1440 punti in memoria per sessione; non è storico persistente.
- I valori sono esclusivamente quelli del terminale; dashboard offline
  mostra trattini. Il target EUR 40–45 è aspirazionale, non vincolo operativo.

## Verifiche
Eseguire da root del repository:

    python -m unittest discover -s gold -p "test_mt5*.py" -v

48 test tecnici con simulatore/interfaccia HTTP locale. JavaScript verificato
a livello sintattico; il browser grafico dell'ambiente di sviluppo non si
avvia, quindi verifica visuale su iPad e collaudo con MT5 ancora necessari.
