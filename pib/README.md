# PsicoAvvisi Intelligence Benchmark — PIB 0.1

Suite diagnostica offline, distinta dal crawler e dalla pubblicazione Pages. Eseguire dalla radice con Node >=20: `node pib/benchmark.js > pib-result.json`. Usa il dataset storico fissato al commit indicato nel manifest, quindi non cambia silenziosamente quando cresce l'addestramento. Nessuna dipendenza aggiuntiva, rete, API, o scansione. Il modello multinomiale riproduce il calcolo del Naive Bayes Python; non è un'importazione del codice Python. I candidati sono multinomiale con frequenze normalizzate per documento, Bernoulli con presenza/assenza e centroide TF-IDF. Nessuno è attivo in produzione.

## Set e limiti

- 16 estratti storici (8 positivi/8 negativi), già usati in sviluppo: confronto diagnostico, NON test finale indipendente.
- 6 estratti dei PDF verificati 59–64, tutti negativi, con link originali. Restano candidati di addestramento fuori da supervised/reviews.json. Si misura il modello precedente e il modello candidato con un gruppo escluso alla volta. La valutazione del campione storico dopo l'aggiunta non è una validazione indipendente.
- Identità/URL esatti e frammenti sono controllati; audit di modelli documentali simili e procedimenti correlati ancora necessario. Non dedurre recall dal gruppo di soli negativi. Gli estratti non equivalgono a PDF integrali.
- Non misura acquisizione, OCR, scadenze, compensi, accesso o stato operativo. Questi richiedono set separati. E5 non è stato rieseguito. Il report storico 0.4.8 non prova la discriminazione E5 dei negativi, perché nessun controllo negativo è arrivato all'inferenza.

## Roadmap e criteri

1. Congelare un test finale di 100 documenti autentici (50 positivi, 50 negativi) con famiglie di procedura, date, hash, fonte, evidenza e split separati. Non usare il test finale per scegliere modello o soglia. Il set non è ancora disponibile: non confondere riferimenti storici con testi classificabili. Usare un set di sviluppo distinto per selezione del modello.
2. Valutare gruppi per famiglia documentale, non solo per URL; riportare errori e copertura per categoria. Confrontare precisione, recall, F1, specificità, astensioni e intervalli di incertezza. Testare E5 su tutti i positivi e negativi, non solo su casi prefiltrati. Confrontare con la pipeline operativa sullo stesso input.
3. Suite campi: separare data/ora candidatura da reclamo, pubblicazione, immatricolazione e fine incarico; separare compenso, quota da pagare, finanziamento e totale per posizione; distinguere requisiti obbligatori, preferenziali e valutabili. Misurare esattezza e copertura dei campi, incluso il valore non determinabile.
4. Suite acquisizione: utilizzare validation/campania-riferimenti-2026-12-09.json (50 opportunità, 20 controlli) solo come riferimento storico; costruire un campione corrente con data di pubblicazione e finestra osservata; distinguere mancato recupero da errata classificazione.
5. Nessuna promozione automatica: prima confronto su test indipendente, con soglie definite in anticipo e nessuna regressione su esclusioni critiche. Modifiche alle regole e addestramento operativo separati dalla suite.
