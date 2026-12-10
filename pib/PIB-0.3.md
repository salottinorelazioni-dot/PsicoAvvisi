# PIB 0.3 — correzioni candidate, 10 dicembre 2026

Ramo sperimentale: pib-0.3. Main e versione pubblica 0.5.15 non modificati.
Commit testato: 41cd8c062f50554464effe99601f134f58e1c108.
Workflow: https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48530903434

## Risultati diagnostici sullo stesso campione
- Regole: 16/16 storico, 6/6 nuovi negativi (prima 14/16 e 5/6).
- Estrazione: 71/83 (prima 62/83). Tariffe 18/18, totali dichiarati 7/7, massimi calcolati 12/12, accesso esterni 4/4.
- Data e orario: 12/18 ciascuno, invariati. I sei estratti mancanti non contengono una frase completa che ancora la data alla candidatura: verificare i PDF integrali, senza introdurre una regola generica per date isolate.
- Nove test aggiunti, suite Python 208 test OK e suite JavaScript OK. Prima esecuzione fallita per due test nuovi; codice corretto, test mantenuti.
- Nessun cambiamento a pesi, soglia o modello E5. Il secondo run riproduce PIB 0.2; il primo riportava risultati diversi sullo stesso corpus. Non attribuire la variazione a un miglioramento del modello: registrare ambiente, versioni e checksum e approfondire la riproducibilità.
- Nessuna scansione o pubblicazione aggiuntiva.

## Criterio di promozione
Non interpretare il 100% sul campione di sviluppo come capacità di generalizzazione. Prima di promuovere il ramo: verifica sui documenti originali per le scadenze, set di controllo indipendente con positivi e negativi e famiglie distinte, verifica delle regressioni della pipeline di acquisizione e del catalogo. Non modificare retroattivamente le etichette del benchmark per migliorare il punteggio. Il test indipendente da 100 documenti resta da costruire. I risultati di questa fase non misurano il recupero dei bandi.
