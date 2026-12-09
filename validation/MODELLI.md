# Confronto CPU 0.4.8

I tre esperimenti usano gli stessi 16 estratti istituzionali e le stesse
regole di ammissione alla verifica semantica. Il GTE rivaluta il passaggio
selezionato da E5 Small. Le proposte semantiche richiedono revisione umana.

| Configurazione | Pertinenti rilevati | Falsi positivi nel flusso | RSS di picco |
| --- | ---: | ---: | ---: |
| E5 Small | 6/8 | 0/8 | 495 MiB |
| E5 Base | 6/8 | 0/8 | 648 MiB |
| E5 Small + GTE | 8/8 | 0/8 | 1176 MiB |

I controlli negativi sono stati fermati a monte oppure non avevano un
passaggio adatto alla valutazione. Il modello ha esaminato soltanto due
documenti, entrambi pertinenti. Il risultato individua un candidato per
ulteriori prove. Il motore quotidiano continua con E5 Small fino a una
verifica su avvisi recenti e su controlli difficili effettivamente valutati
dal modello.

E5 usa pesi MIT. GTE usa pesi Apache 2.0. Il programma usa pesi ONNX
quantizzati su CPU e controlla la revisione e lo SHA-256 dei file. Il primo
avvio scarica circa 790 MB per i tre modelli, senza interrogare fonti regionali.
Tempi e risultati completi sono nel [report](risultato-modelli-048.json).

```sh
python -m pip install -r requirements.txt -r requirements-semantic.txt
python compare_models.py /tmp/psico-modelli validation/semantica-campania-2026-12-09.json
```
