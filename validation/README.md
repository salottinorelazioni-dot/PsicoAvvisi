# Validazione iniziale · 9 dicembre 2026

Dalla prima pagina pubblica di Rivelio filtrata per la Campania, sono stati
selezionati tre avvisi con un originale istituzionale verificabile. Nella
stessa pagina erano presenti anche avvisi scaduti. Il campione è mirato,
con due casi dello stesso ente, e non misura la percentuale di copertura
dell’intero mercato. Il confronto usa l’identità per URL e allegati, quindi
può sottostimare le corrispondenze prive di un collegamento comune.

| Avviso | Rivelio, scheda pubblica | PsicoAvvisi | Originale |
| --- | --- | --- | --- |
| Psicologia in oncoematologia, AOU Ruggi | 24 dicembre, 25.000 €/anno | Acquisito, 25.000 €/anno, conflitto tra 23 e 24 dicembre | [Bando AOU](https://sangiovannieruggi.patisweb.it/download/2811259.html) |
| Psicologia nelle cure palliative, AOU Ruggi | 24 dicembre, 25.000 €/anno | Acquisito, 25.000 €/anno, conflitto tra 23 e 24 dicembre | [Bando AOU](https://sangiovannieruggi.patisweb.it/download/2811382.html) |
| Ergonomia cognitiva, UniSA | 9 dicembre alle 12:00, 1.400 € | Assente dall’indice | [Scheda UniSA](https://www.dipsum.unisa.it/home/bandi?anno=2026&bando=15035&modulo=139) e [bando](https://www.dipsum.unisa.it/uploads/rescue/139/15035/bando-dispc-tit69-2-.pdf) |

Per i due avvisi AOU, la pagina del concorso indica il 24 dicembre alle
23:59. I PDF nel BURC del 23 novembre indicano il trentesimo giorno
successivo, che porta al 23 dicembre alle 24:00. La discrepanza è mantenuta
in archivio con entrambi i riferimenti. Per l’avviso con una data univoca,
l’originale UniSA conferma il dato mostrato da Rivelio.

| Misura | Risultato |
| --- | --- |
| Intercettazione sul campione | 2 su 3 (66,7%) |
| Duplicazioni pubblicate nel campione | 0 nei due avvisi intercettati. Le seconde pubblicazioni risultano come alias. |
| Compensi | 2 su 2 per gli avvisi acquisiti. Copertura 2 su 3 sull’intero campione. |
| Scadenze | 2 su 2 discrepanze documentate. L’unico avviso del campione con scadenza univoca è assente, quindi l’accuratezza sulle scadenze univoche non è stimabile. |
| Controlli negativi | 0 intercettati su 2. Il tasso di errori dell’archivio completo non è misurato. |
| Copertura delle fonti nel prospetto pubblicato | 633 con almeno una pagina letta su 2.867 (22,1%), incluse 623 parziali. Il prospetto combina l’ultima scansione regionale con gli aggiornamenti mirati. |
| Durata e richieste | Aggiornamento mirato Ruggi, 37 richieste e circa 49 secondi dall’inizio dell’acquisizione al commit dell’archivio. L’ultima scansione regionale registrata ha effettuato 5.540 richieste. La durata di una nuova scansione regionale con questa versione non è stata misurata. |
| Costi | 0 €. Repository pubblico con runner GitHub standard, modelli e OCR locali e nessun abbonamento per il confronto. |

Le referenze pubbliche e i due controlli negativi sono nel
[campione riproducibile](campania-2026-12-09.json). I valori del prospetto
sono quelli del rilascio [0.3.4](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48198520806).
La [scansione](https://docs.github.com/en/actions/concepts/billing-and-usage) usa runner standard per repository pubblici.
Le [schede pubbliche di Rivelio](https://rivelio.it/psicologi/offerte) sono
state consultate senza attivare la prova.

```sh
python validate_sample.py site/data.json validation/campania-2026-12-09.json
```
