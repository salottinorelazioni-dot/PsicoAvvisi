# Validazione PsicoAvvisi 0.4.5

Il [campione del 9 dicembre 2026](campania-riferimenti-2026-12-09.json) contiene
50 opportunità campane individuate nei documenti istituzionali e 20 controlli
negativi. Include sanità, università, scuole e servizi sociali. I casi del
Ruggi, l’insegnamento di Ergonomia UniSA, il PDF multiprofilo ASL Salerno e
la consulenza Federico II sono conservati a parte perché già usati nelle
verifiche di sviluppo.

La maggior parte dei riferimenti proviene da archivi di anni precedenti.
La presenza nell’indice misura la copertura storica. Per misurare la
copertura corrente serve una finestra comune di pubblicazione e osservazione
sulle due piattaforme. Le schede Rivelio prive di un riscontro pubblico
restano senza esito nel confronto. Gli assenti dall’indice e i documenti
senza importo ufficiale noto non contribuiscono al denominatore
rispettivamente dell’accuratezza delle scadenze e dei compensi.

| Misura sul rilascio del 9 dicembre | Risultato |
| --- | --- |
| Presenza nell’archivio dei riferimenti storici | 4 su 50 |
| Controlli negativi esclusi | 20 su 20 |
| Duplicati sui riferimenti storici ritrovati | 0 su 4 |
| Scadenze univoche confermate dai riferimenti disponibili | 3 su 3 |
| Conflitti di scadenza del Ruggi mantenuti con entrambe le evidenze | 2 su 2 |
| Compensi verificabili nel confronto | 2 su 3 |
| Riferimenti Rivelio con corrispondenza pubblica già verificata | 3 su 3 presenti su entrambe le piattaforme |
| Fonti con almeno una pagina letta nella diagnostica | 638 su 2.874 |
| Primo rilevamento rispetto alla pubblicazione del caso ASL Salerno | 8 giorni di calendario |
| [Rilettura delle 40 fonti pilota e di inPA e BURC](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48277268305) | Circa 8 min e 55 s, 722 richieste |
| [Rilettura mirata dell’ASL Salerno](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48288117850) | Circa 49 s, 27 richieste |
| Costi del progetto | 0 €, runner pubblici standard e strumenti locali |

I tre obiettivi della valutazione corrente restano l’80% di copertura, il 90%
di pertinenza e il 95% di scadenze corrette su un campione corrente verificato.
Il confronto pubblico disponibile è troppo piccolo per stabilire la parità.
La durata regionale verrà registrata dalla prossima scansione programmata.

```sh
python benchmark.py site/data.json validation/campania-riferimenti-2026-12-09.json
```
