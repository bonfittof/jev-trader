# GOLD — report 05: TimesFM 2.5
21 dicembre 2026. Installazione e inferenza effettive di `timesfm[torch]==2.0.2`, CPU PyTorch 2.16.0, checkpoint originale https://huggingface.co/google/timesfm-2.5-200m-pytorch. Documentazione https://github.com/google-research/timesfm. 200M parametri, quantile head abilitata. Smoke test sintentico: shape point (1,6), quantiles (1,6,10), PASS. Non Jev; nessuna chiave a pagamento.
Test fissato: finestre regolari alle 12 e 16 UTC di ogni giorno nei tre file tick di REPORT_04. 96 candele M5 midpoint chiuse come contesto, previsione sei candele (30m), confrontata con ultimo prezzo osservato (persistenza) e sempre rialzo (direzione). Non selezione ingressi o P&L. 126 finestre complete; l'esclusione per mancanza di candele future è solo per scoring, non un filtro di trading. Fonte Dukascopy secondo archivio pubblico; mesi già usati nei report 03/04, non holdout intatto. Pretraining del foundation model non riprodotto.
| Mese | finestre | MAE USD/oz TimesFM | MAE persistenza | direzione TimesFM | sempre rialzo |
|---|---:|---:|---:|---:|---:|
|2024-01|44|2.069|1.920|43.18%|52.27%|
|2024-06|40|2.309|2.111|50.00%|60.00%|
|2025-01|42|2.738|2.487|40.48%|50.00%|
|Totale ponderato|126|2.368|2.169|44.44%|53.97%|

Conclusione: il TimesFM 2.5 originale è integrato come adattatore di ricerca e funziona, ma in questo piccolo test zero-shot non migliora la previsione rispetto alla persistenza, né il tasso direzionale rispetto al benchmark sempre rialzo. Non promuovere a segnale operativo; non è una dimostrazione di perdita/profitto perché non è un backtest di ordini. Non escludere definitivamente altri orizzonti o fine-tuning, ma richiedere protocollo predefinito e nuovi dati. Non pagare server o API per questo solo risultato.
Riproduzione: python gold/forecast_timesfm.py tick.parquet; ripetere su tutti e tre i mesi. Pesi scaricati da Hugging Face, non inseriti nel repository.
