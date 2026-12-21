# GOLD — report 06: ensemble tecnico + ML
21 dicembre 2026. Fonte tick: https://github.com/simom1/XAUUSD-history/blob/main/2026/xauusd_2026_02.parquet (Dukascopy secondo archivio pubblico, non IC Markets). 7.954.502 tick, 5.489 barre da 2026-02-01 23:00 a 2026-02-27 21:55 UTC. SHA256 80b15484bd6cdcc4c94406c6bcee236c5ab5c58e216926feee1e3785075a00af.
Periodo non incluso nei report precedenti; file OHLC training invariato, SHA256 e9c9f2c628d0c1c1a61c6a2a1c13b103fcaf1cbdd994e0b295d0feda8b871847. Riproduzione dei due regressori fissi report03 con 283362 campioni 2019–2023. Feature test ricavate da midpoint tick e conteggi effettivi invece di OHLC broker, possibile domain shift. Gate di ricerca: segnale tecnico EMA o breakout report04, previsione gross long o short concorde e superiore al lato opposto; soglie 0 o 1 USD/oz. TimesFM non usato nei gate perché risultato negativo report05; Jev non integrato. La meta previsione ML ha orizzonte 30 min mentre l'esecuzione simulata tecnica usa SL/TP e tempo max 2h, mismatch esplicito da testare. Nessuna esecuzione reale/demo. 
| variante | costi extra 0.17 USD/oz, latenza 250ms: N / ret% / DD% | stress extra 0.50 USD/oz, latenza 1s: N / ret% / DD% |
|---|---|---|
| EMA |111 / +1.67 / 2.44|109 / +1.37 / 2.85|
| EMA ML 0 |24 / +0.16 / 1.54|24 / +0.04 / 1.60|
| EMA ML 1 |3 / +1.11 / 0.29|3 / +1.08 / 0.29|
| Breakout |87 / -4.32 / 5.31|86 / -4.55 / 5.45|
| Breakout ML 0 |30 / -2.22 / 2.39|30 / -2.35 / 2.44|
| Breakout ML 1 |10 / +0.40 / 0.53|10 / +0.32 / 0.55|
EMA ML1: 3 vincenti su 3, PF non definito senza perdite; non attribuire affidabilità statistica. Breakout ML1: 5 vincenti su 10, PF 1.365 (stress 1.287). EMA semplice ha rendimento totale maggiore del filtro AI. Nessuna promozione ad automatismo demo; un solo mese positivo è insufficiente, varianti multiple richiedono correzione per selezione e campione indipendente.
Gate unit tests e contabilità replay passed. Tutti i costi, liquidità, rischio e cap nozionale mantengono le ipotesi e limiti del report04. Download gennaio e marzo 2026 non riusciti (404): non inclusi. Prossimo: registrare quotazioni IC Markets in sola lettura, definire protocollo fissato prima di nuovi dati e replicare. Nessuna spesa o ordine.
Riproduzione: python gold/research06.py XAUUSD_M5.parquet xauusd_2026_02.parquet.
