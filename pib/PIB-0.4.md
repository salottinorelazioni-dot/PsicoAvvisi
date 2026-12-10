# PIB 0.4 — protocollo indipendente (in costruzione)

Branch sperimentale, nessuna promozione. Il campione 59–64 resta fuori dall'archivio supervisionato. Il benchmark precedente è un diagnostico di sviluppo.

## Procedura
1. Un revisore raccoglie 50 opportunità pertinenti anche storiche e 50 controlli negativi autentici, da fonti ufficiali, senza scansione regionale. La pertinenza professionale è distinta dallo stato temporale. Per ogni documento conservare originale locale e testo integrale estratto, hash SHA-256 dei due, URL, titolo, famiglia documentale verificata, ID di procedura, categoria, etichetta, data revisione e citazione esatta verificata. Non pubblicare documenti con dati personali non necessari: il corpus può restare fuori dal repository, passato mediante --manifest.
2. Non usare fonti o procedure già viste. L'audit confronta URL normalizzati, ID, titolo, hash e famiglie quando disponibili, oltre a somiglianza tra sequenze di cinque parole. La revisione manuale delle famiglie è obbligatoria perché lo storico non ha metadati completi; nessun controllo automatico dimostra da solo l'indipendenza.
3. Il manifest parte vuoto. Ogni caso richiede i campi id, family, procedure, source, kind, expected (booleano), document, document_sha256, text, text_sha256, title, evidence, reviewed_on, review_status=verified_full_document, family_audit=checked. Percorsi relativi alla cartella del manifest. Gli hash garantiscono integrità, non autenticità o qualità della revisione.
4. Eseguire `python -m pib.independent --manifest /percorso/manifest.json`. Solo a 50+50 senza collisioni e status=frozen il report indica ready; congelare l'hash del manifest prima di valutare. La valutazione richiede inoltre `--score --expected-manifest-sha256 HASH`. Non usare i risultati per regolare il modello e poi riutilizzare il set come test indipendente.
5. Confronto regole e classificatore Python operativo sperimentale, opzionalmente E5 locale senza prefiltro mediante --model-dir. Report di precisione, recall, specificità, F1, copertura e errori per categoria; astensioni non contate come successi. Il report non rappresenta acquisizione né candidabilità corrente e non autorizza pubblicazione.
6. Registrazione ambiente E5: versioni effettive, CPU, provider e hash del modello. Non modifica pesi o soglia. Nessuna scansione o pubblicazione in questo workflow.

## Lavoro ancora necessario
- Recuperare e verificare PDF integrali dei sei estratti con date mancanti, mantenendo distinte le scadenze di candidatura e altre date.
- Popolare il corpus indipendente con revisione documentale autentica; non usare esempi sintetici come risultati di validazione.
- Aggiungere valutazione acquisizione/OCR e archivio finale separatamente, usando istantanee e fonti mirate. Confrontare versione main e candidata a corpus congelato prima di promuovere.
