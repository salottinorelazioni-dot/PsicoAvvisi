# Ricerca nei requisiti con E5, 9 dicembre 2026

Sono stati provati 16 casi documentali campani, con estratti brevi e link
istituzionali nel [campione](semantica-campania-2026-12-09.json).
Il campione contiene otto avvisi pertinenti e otto casi da escludere. Le
misure riguardano il recupero su questi passaggi, con separazione tra
l’estensione della lettura e il contributo del modello.

| Configurazione | Pertinenti rilevati | Falsi positivi |
| --- | --- | --- |
| Lettura ordinaria e regole | 3 su 8 | 0 su 8 |
| Lettura dei titoli generici e regole | 6 su 8 | 0 su 8 |
| Lettura estesa, regole ed E5 | 6 su 8 | 0 su 8 |

E5 ha valutato due documenti rimasti senza corrispondenza. Nessuno ha
superato la soglia conservativa. Le misure locali comprendevano meno di
un secondo di caricamento e circa 0,02 secondi per la valutazione di
questo campione dopo il caricamento. Il [risultato riproducibile](risultato-semantic-046.json)
riporta il dettaglio per caso. Per stimare il contributo sulla scansione
quotidiana servirà un campione più ampio di avvisi correnti, con risultati
validati sugli originali.

```sh
python semantic.py /tmp/psico-e5
python compare_semantic.py /tmp/psico-e5 validation/semantica-campania-2026-12-09.json
```
