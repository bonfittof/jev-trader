# JEV — esecuzione sperimentale su MT5 demo

Questa è una versione sperimentale. Non è collegata a un terminale reale
in questo ambiente; non ha mai inviato un ordine sul conto del cliente.
I test sono tecnici con simulatore, non prove di redditività.

## Scelte di questa fase

- XAU/USD soltanto, un conto dedicato **demo EUR 3.000** esatto e inizialmente
  senza posizioni né ordini. Non utilizzare il conto da EUR 100.000.
- Segnale sperimentale: incrocio EMA 9/21 su M5, conferma direzionale EMA
  36/120 su M15, H1, H4 e D1. Adattamento di research04 a candele broker
  chiuse; non è lo stesso modello ML né una strategia con rendimento validato.
- Nuova entrata soltanto su nuovo segnale, tra 07:00 e 20:00 UTC e con spread
  e quotazioni freschi. Nessuna riapertura forzata; il profilo base non è una strategia di
  micro-target da 0,50–2 EUR. Il profilo dinamico sperimentale è separato (MT5_EXIT_ENGINE.md). I risultati storici non giustificano quel target.
- Fino a due posizioni contemporanee su conto hedging (una su netting),
  nella stessa direzione e su segnali distinti, massimo 10 tentativi giornalieri,
  lotto minimo; rischio stimato non oltre EUR 3 incluso costo stimato
  e riserva slippage. Rischio aggregato stimato non oltre EUR 6,
  subordinato al margine residuo dei freni. Stop e target sul server, target almeno pari al
  rischio stimato dopo costi. Margine complessivo stimato non oltre EUR 150.
- Stop a nuove entrate dopo EUR 30 di calo rispetto al riferimento
  giornaliero (UTC), EUR 60 di drawdown da picco osservato o dal capitale
  iniziale. Il riferimento giornaliero si aggiorna alla prima osservazione
  del giorno, non retroattivamente; non usare un terminale condiviso.
- I limiti sono **stime e freni a nuove entrate**, non garanzia di perdita
  massima. Gap, slippage, costi, disconnessioni o operazioni esterne possono
  superarli. Non c'è chiusura forzata a fine sessione o dopo uno stop del bot;
  le posizioni restano sul broker con SL/TP. La gestione dinamica è opt-in
  tramite --dynamic-exit (solo demo Hedge).
- Il registro SQLite impedisce doppio invio sulla stessa candela. Un esito
  incerto o una riconciliazione incongruente blocca nuovi ordini fino a
  verifica manuale. Non cancellare il registro per ripartire.
- Non cambiare account nel terminale mentre il software è attivo: le API
  MT5 non consentono di rendere atomici controllo account e invio.

## Prossimo collaudo Windows

1. Eseguire prima la procedura di MT5_CONNECTION.md.
2. Installare il pacchetto ufficiale MetaTrader5.
3. Verificare conto, server, nome simbolo, commissioni e condizioni del
   contratto; nessuna password va scritta nel codice o trasmessa in chat.
4. Avviare in anteprima, sostituendo i segnaposto LOCALMENTE:

       py gold/mt5_demo_executor.py --account NUMERO_DEMO --server SERVER_DEMO --cost-eur COSTO_STIMATO --watch

   Il costo indicato è la stima complessiva di commissioni e ulteriori
   costi per un round trip al lotto minimo, escluso lo spread già nei prezzi.
   L'anteprima non invia ordini. Attendere un segnale e verificare
   order_check, SL/TP, volume e stime nel file jev_demo_status.json.
5. Solo dopo un collaudo effettivo e autorizzazione esplicita, il flag
   --arm-demo abilita invii demo. Controllare subito il primo esito su MT5.
   Non ripetere il comando alla cieca se compare BLOCKED.
6. Per arrestare: Ctrl+C. Non chiudere una posizione automatica o modificare
   il registro senza riconciliare il terminale. Lo stop del processo non
   chiude automaticamente le posizioni.

## Test locali

    python -m unittest discover -s gold -p "test_mt5*.py" -v
    python gold/paper_bot.py --self-test

9 test del bridge + 21 dell'executor + 6 della dashboard + 12 dell'Exit Engine. Test di
integrazione MT5 reale, commissioni, latenza e verifica grafica iPad
sono ancora da effettuare. Per la dashboard vedere MT5_DASHBOARD.md.
