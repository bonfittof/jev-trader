# JEV 16 · Micro scalping rialzista su XAU/USD

Studio offline del 1 gennaio 2027, senza interventi sul bot. 49.237.971 quote, 205 giorni con dati in 10 finestre non continue (gen/apr/ott 2024, mar/ago 2025, feb/mag/lug/ago e parte di set 2026). Escluso aprile 2026 per scala anomala. Ricerca esplorativa su dati già utilizzati nel progetto. Nessuna validazione prospettica.

## Regole e limiti
BUY soltanto dalle 07 alle 20 UTC. EMA 36 sopra EMA 120 su D1, H4, H1 e M15 (150 chiusure, barre UTC già chiuse, storico M5 antecedente come riscaldamento). Verificata causalità sul prefisso di ogni finestra. 7.961 di 31.812 candele M5 allineate. Nessun allineamento nelle tre finestre più recenti. Ingresso A alla prima quotazione almeno 250 ms dopo apertura M5. Ingresso B dopo M5 ribassista chiusa, con una M1 rialzista appena chiusa preceduta da una M1 ribassista, entro la nuova M5. B può durare oltre il termine della M5. Scarto spread oltre 0,50 USD, spread nullo, attesa quote oltre 5 secondi in apertura o alla scadenza, e posizioni già oltre lo stop stimato al primo tick. Il filtro sui dati mancanti a scadenza è retrospettivo.

Proxy del report precedente, 1 oncia (0,01 lotti se 100 oz/lotto), 0,92 EUR per USD, costi EUR 0,20 per round trip e slippage USD 0,02 per lato oltre allo spread effettivo. Acquisto ask, vendita bid. Soglie monetarie nette stimate, profitto limitato al target e stop al primo prezzo osservato anche se peggiore. Nessun ritardo extra per l'uscita, nessun controllo vincoli broker, margine o latenza MT5. Il tick di scadenza è compreso. La prova misura un'ipotesi alternativa alle regole live e non garantisce eseguibilità.

## Esito
Su 7.938 ingressi A idonei (stop 1 EUR), 5.507 hanno percorso almeno +0,50 EUR bid-bid senza costi, 3.970 raggiunto +0,50 al netto ignorando lo stop, 2.694 prima dello stop. Costo medio iniziale 0,415 EUR. Al target 0,50 EUR si contano 4.261 stop e 983 scadenze. Tempo mediano dei soli target raggiunti 61,92 secondi. Media -0,416 EUR. L'ora meno negativa per questa configurazione è 16-17 UTC (-0,328 EUR). Per B con 60 s e stesse soglie, 15-16 UTC (-0,340 EUR). Tutte le ore negative in entrambe queste configurazioni.

Nessuna delle 12 combinazioni A o 36 B mostra media positiva. Le medie sono negative anche separando 2024-25 e 2026. Non sono campioni indipendenti. La variante con minore perdita media per B (30 s, SL 0,50 e TP 1) perde comunque 0,386 EUR a segnale. Non selezionare un vincitore sulla base di questa griglia.

## Simulazione sequenziale B
Solo una posizione alla volta, un nuovo segnale distinto per rientrare, 10 tentativi al giorno, 30 EUR di perdita giornaliera, stop 60 EUR dal picco su capitale di 3.000 EUR, verificati sul realizzato. Finestre concatenate cronologicamente senza reset nel totale. Le due sottoserie ripartono ciascuna da 3.000. Con TP 0,50, SL 1 e durata 60 s, 123 operazioni in 13 giorni attivi, -60,05 EUR. Di queste 36 sono rientri nella stessa M5 e contribuiscono -22,73 EUR. Il freno interrompe il test. Nel campione senza freni la perdita media allo stop è 1,0355 EUR, la peggiore 1,89 EUR. 

## Riproduzione
Eseguire da root python gold/research16_micro.py poi python gold/research16_summary.py con gli archivi locali del progetto e le dipendenze del report 15. CSV open e pullback. n, tp, sl, timeout, hit, net e avg riguardano tutti i segnali considerati singolarmente senza freni di portafoglio. Le somme net non sono profitti di un conto. median_sec include solo target raggiunti. Le colonne executed e successive riguardano la simulazione sequenziale. Nessun ordine inviato.
