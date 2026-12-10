# PsicoAvvisi — checkpoint di ripresa (10 dicembre 2026)

## Riferimenti
- Repository: salottinorelazioni-dot/PsicoAvvisi; produzione main, versione di riferimento 0.5.15.
- Main verificato: ee0b1ba28bfd05b405e24e80f912f6dc99955feb.
- PIB 0.3: 0d296ce07371d36535cccb736d2f99336762c523.
- PIB 0.4: branch pib-0.4; ultimo commit di risultati prima del checkpoint af91ebb5eadc1bac23053303cadf32bb5d7194c7.
- Dataset supervisionato identico a main, blob 77dea626bfdc7eca87780c5130bf941ec2723ac1. Addestramento fermo alla verifica 64; casi 59–64 separati.

## Risultati verificati
- PIB 0.3: 16/16 storico, 6/6 negativi, estrazione 71/83 su estratti; non indipendente. E5 ungated recall 5/8; nessuna promozione.
- PIB 0.4: infrastruttura di holdout, controllo anti-leakage, ambiente E5, 215 test Python e 18 JS superati (run 48534788932; commit 67ef502ee00f9d0ebade521d0cf501039655b9eb).
- Sei scadenze recuperate dai PDF utente: 83/83 campi corretti su estratti con contesto, non sui documenti integrali e non indipendente (run 48535814781; commit 6c7cdc01ec741bce1170487f81946bf86f420360).
- Registri holdout-candidates-01/02/03.json: 26 candidati, 13 positivi e 13 negativi provvisori; 11 record in quarantena (alcuni rappresentano più documenti). Report result-candidate-capture-01/02/03-2026-12-10.json.
- Lotto 1: 8 con evidenza su 12, 4 non recuperati, 19 richieste (run 48537390218).
- Lotto 2: 5 con evidenza su 9, 4 non recuperati, 15 richieste (run 48538315155).
- Lotto 3: 4 originali recuperati su 5, 3 con evidenza testuale, uno con evidenza non trovata H022, H026 bloccato da robots; 9 richieste. H022/H024 stessa famiglia dichiarata, overlap testuale 0,0724; non equivale a prova di indipendenza. H023: il PDF indicizzato riporta numerazione 8 pagine, il runner ne ha contate 7; verificare copia/versione e integrità prima dell'ammissione. Primo run 48539116853 fallito su poppler-utils con ubuntu-latest (26.04); corretto pin ubuntu-24.04 e installazione condizionale; run 48539236494 verde, commit testato 48646a1a30f9cccf165eaa4ce4d63476d9a53963.
- Totale: 26 riferimenti, 17 originali recuperati nel corso dei job, 16 con evidenza trovata; 9 non recuperati; 43 richieste mirate. Gli originali non sono stati conservati nei job dopo l'esecuzione: report con hash e metadati soltanto. 0 documenti definitivamente ammessi al manifest holdout, nessun punteggio indipendente.

## Ripartenza
1. Leggere questo checkpoint e controllare HEAD, stato Actions, file effettivi. Continuare da H027, Q012; non ricreare i registri.
2. Priorità: diversificare fonti/procedure (incarichi libero-professionali, servizi sociali, formazione, ricerca, concorsi, sanità). Cercare fonti ufficiali e documenti completi, rispettare robots e accesso. Distinguere opportunità storica pertinente, stato temporale, accessibilità e requisiti; tenere ambigui e famiglie già viste fuori dal campione.
3. Superare il limite di conservazione: creare corpus privato locale o altro spazio privato gratuito autorizzato; non pubblicare dati personali o graduatorie integrali. Congelare originali e testo con hash, confrontare con report di cattura; risolvere H022 e H023 senza cambiare etichette per ottenere punteggi. Non aggirare H026/robots. Estendere audit delle famiglie tra lotti e storico, mantenere separati registri candidati, quarantena e manifest finale. Non conteggiare solo URL o hash.
4. Migliorare workflow di cattura: ora punta al lotto 03; introdurre selezione esplicita del lotto e test offline dei controlli, senza recuperare inutilmente tutti i lotti. Non avviare classificazione sul holdout prima del congelamento. Puntare a 50+50 documenti verificati, con fonti e famiglie differenti, valutazione su corpus congelato e separato dallo sviluppo.
5. Poi benchmark acquisizione/OCR e catalogo, confronto main/candidato con regole, Naive Bayes, E5, architettura ibrida prudenziale; criteri di promozione definiti prima dei risultati. Nessuna esclusione automatica basata sul solo modello. In seguito restyling grafico professionale e semplificazione ricerca, funzionalità candidature e rilascio verificato.

Vincoli: esclusivamente PsicoAvvisi; zero euro, GitHub Pages/Actions, una sola scansione regionale effettiva al mattino; test e acquisizioni mirate separati; non modificare main, dataset supervisionato o altri repository durante il benchmark; nessuna API AI a pagamento; preservare funzionalità. Non promettere lavori futuri, eseguire concretamente e riportare esiti verificati. Aggiornare questo checkpoint e fornire prompt di ripresa prima di perdere il contesto della chat.

## Ripresa successiva — lotto 04 e protezioni holdout
- Corretto confronto tra famiglie interne al manifest; aggiunto test su procedure differenti nella stessa famiglia. Aggiunto parametro --corpus-dir per corpus privato separato. Salvataggio locale fuori repository, rifiuto di sovrascrivere copie differenti. Nessun originale pubblicato.
- Workflow di cattura: selezione di un solo registro modificato su push oppure input esplicito; non ripete lotti precedenti su modifiche al codice. Lotto 04 H027–H030, Q012; totale preliminare 30 candidati (15+15), 12 quarantene. CI diagnostica run 48541690536 verde (216 Python, 18 JS); acquisizione run 48541690703 verde; nessun candidato ammesso, nessun modello valutato sul holdout.
- H022/H023 ancora aperti per ammissione definitiva. Prossimi H031 e Q013. Conservazione privata: cartella locale fuori repository, da materializzare su macchina autorizzata; non conservare PDF o testo in artifact pubblico. Manifest finale invariato.

## Risultati lotto 04 verificati
- Commit testato e1158ce8f13d10cf32aa2bdd51d4b1212610b8fe. Acquisizione 48541690703: 3/4 originali, 2/4 evidenze, 6 richieste; H027 non acquisito per errore robots.txt (non aggirare); H028 acquisito, evidenza non riconosciuta da pdftotext-layout, 15 pagine; H029 e H030 acquisiti con evidenza, nessun flag storico in cattura. Report result-candidate-capture-04-2026-12-10.json. Totale storico 30 candidati, 20 originali recuperati nei job, 18 evidenze, 10 non recuperati, 49 richieste; 0 originali conservati permanentemente e 0 ammessi. Main verificato identico a ee0b1ba.
- H022: controllo visivo pagina 3 del PDF ufficiale conferma requisito laurea; l'estrazione del runner (6 pagine, nessuna low-text) non ha trovato la frase. Non modificare la ground truth; confrontare output di pdftotext-layout/raw e pypdf su copia privata con hash c5ac5bff3b608124d336ce8c97537b0ac0082f26193b582afec6139be31f665c. H028 presenta problema simile su cella di tabella, requisito verificato visivamente alla pagina 14. H023: fonte ufficiale ha realmente 7 pagine e ultima pagina con etichetta 7/8, tabella e firma in fondo; non è differenza di conteggio tra web e runner. Non provato che pagina 8 fosse vuota/assente intenzionalmente: cercare altra copia ufficiale o escludere dal congelamento. Non alterare registro 03/04 per evitare riacquisizioni automatiche.
- Aggiunto audit metadata-only inter-lotto per famiglia, procedura, URL, titolo, hash e flag storico; non sostituisce audit testuale completo su originali. Test e report workflow separato, non attiva scansioni regionali o benchmark modelli.

## Audit metadati inter-lotto verificato
- Commit 0eefb3d2e3913900ca56e4d1c66424283be0d721, run 48542170664 verde, 4/4 test dedicati. 30 candidati (15+15), 12 quarantene, 20 originali recuperati, 18 evidenze, 2 evidence_missing, 10 capture_failed. Quattro famiglie ripetute H001/H002, H004/H005, H011/H012, H022/H024. Nessuna duplicazione esatta di hash segnalata; non prova indipendenza testuale. Report result-metadata-audit-2026-12-10.json.
- Ricerca di una seconda copia ufficiale H023 non riuscita; la copia di 7 pagine è l'unica identificata. Avviata diagnosi mirata esplicita H022/H023/H028: confronto SHA-256 prima di estrazione alternativa, evidenza per pagina e verifica integrità firma senza controllo certificato. Nessun testo originale nei log; nessuna valutazione modelli. Esito da verificare.
