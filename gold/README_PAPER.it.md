# GOLD AI — Paper bot v1

Prima versione di simulazione operativa e osservazione MT5 demo. Nessun ordine viene trasmesso, nemmeno al broker demo. Non utilizzare per denaro reale.

## Avvio dal repository
```sh
python -m pip install numpy pandas pyarrow scikit-learn
python gold/paper_bot.py --self-test
python gold/paper_bot.py --db replay.db --replay ticks.parquet --training xau.parquet --limit 180000
python gold/dashboard.py --db replay.db
```
Aprire http://127.0.0.1:8765 sul computer che esegue il bot. Aprire il cruscotto in un secondo terminale se il bot è ancora in esecuzione.

## Dati per riprodurre la prova
- [M5 storico](https://raw.githubusercontent.com/simom1/XAUUSD-history/main/XAUUSD_OHLC_M5-D1_2026-11-17/M5_2018-09-14_2026-11-17/XAUUSD_M5.parquet), salvare come xau.parquet.
- [Tick gennaio 2024](https://raw.githubusercontent.com/simom1/XAUUSD-history/main/2024/xauusd_2024_01.parquet), salvare come ticks.parquet.
- Usare esclusivamente dati di addestramento precedenti alla decisione; il replay applica il cutoff temporale.
- Prova locale: 180.000 tick storici, modello ML attivo, nessuna entrata virtuale. Self-test sintetico superato per ingresso, latenza, stop, riavvio, duplicati e audit.

## IC Markets / MT5 demo (da verificare sul broker)
Su Windows, con MT5 desktop installato e già autenticato sul conto demo:
```sh
python -m pip install MetaTrader5
python gold/paper_bot.py --db demo.db --observe --symbol XAUUSD --training xau.parquet
python gold/dashboard.py --db demo.db
```
Controllare il nome esatto del simbolo e il feed con il broker. Il bot rifiuta conti reali, legge solo quotazioni e simula autonomamente. Senza training resta in sola osservazione. L'iPad può controllare un computer Windows tramite desktop remoto; non esegue direttamente il bot. Dashboard accessibile solo localmente, non pubblicarla su Internet. Usare DB separati per replay e demo.

## Configurazione e limiti
Capitale virtuale USD 10.000; rischio simulato 0,25% per operazione, limite perdita giornaliera realizzata 1%, drawdown massimo 5%, esposizione nominale massima 1x, filtro spread 0,50 USD/oz e costo simulato aggiuntivo 0,17 USD/oz. Una posizione alla volta, attesa di latenza 250 ms, durata massima 2 ore. Sono parametri sperimentali, non indicazioni di investimento né garanzie di perdita massima. Stop virtuali possono subire gap.

SQLite conserva stato, eventi, segnali, trade e quotazioni. Lockfile impedisce un secondo writer; rimuovere un lock residuo solo dopo aver verificato che nessun bot stia girando. Il warmup richiede 120 barre M5. Feed con gap o dati stantii blocca nuove entrate. Tick con timestamp identico vengono scartati. TimesFM resta fuori dal gate; Jev non integrato.
Non ancora verificati: collegamento IC Markets live demo, dimensioni contrattuali/costi reali, continuità del feed e supervisione automatica, comportamento su periodi multipli indipendenti. Nessuna prova di redditività. Nessun ordine demo o reale implementato.
