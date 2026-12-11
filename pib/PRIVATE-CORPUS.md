# Corpus privato — PIB 0.4

Non utilizzare repository pubblico, cache CI o artifact non cifrati per archiviare originali e testo. Gli atti possono contenere dati personali. Il manifest pubblico resta vuoto fino alla verifica. La soluzione a costo zero scelta è un archivio su una macchina privata autorizzata, fuori dal clone Git, protetto da accessi locali e cifratura del disco, con backup privato. Non è stato materializzato da questa chat.

Esempio (Windows PowerShell, eseguire nella copia del repository sul branch pib-0.4 con Python, dipendenze requirements.txt e Poppler/pdftotext installati):

```powershell
$corpus = Join-Path $env:USERPROFILE "PsicoAvvisi-holdout-private"
python -m pib.capture_candidates --register pib/holdout-candidates-04.json --local-corpus "$corpus"
```

Acquisizione solo del lotto esplicito, non scansione regionale. Il salvataggio non ammette cartelle nel repository e non sovrascrive copie diverse. Conservare anche il report di acquisizione localmente e confrontare SHA-256 documento e testo con i report precedenti; se diversi, sospendere ammissione. Le copie con evidence_missing possono essere archiviate privatamente ma richiedono revisione separata; non promuoverle tramite correzione opportunistica dell'etichetta. H022/H028: verificare estrazione alternativa senza pubblicare il testo. Conservare originali con accesso ristretto; non aggiungerli con git add.

Per audit finale (manifest privato, hash congelato, percorso file relativo al corpus):

```powershell
python -m pib.independent --manifest "$corpus/manifest.json" --corpus-dir "$corpus"
```

Nessuna valutazione fino a 50+50 verificati e assenza di contaminazioni. Non abilitare --score prima del congelamento. L'audit metadata-only è separato e non certifica indipendenza testuale.

## Ripristino selettivo con verifica SHA-256

Esempio per H022 e H023 (un solo registro):

```powershell
python -m pib.capture_candidates --register pib/holdout-candidates-03.json --only H022 H023 --local-corpus "$corpus" --expected-report pib/result-candidate-capture-03-2026-12-10.json
```

Il controllo confronta entrambi gli hash prima di salvare; un cambiamento produce reference_hash_mismatch_not_saved. La copia evidence_missing resta da revisionare. Per un originale non recuperato in passato, omettere il riferimento solo dopo nuova acquisizione autorizzata, senza promuovere automaticamente. Nessun caricamento in GitHub o Pages. Verificare che il profilo Windows abbia ACL appropriate; il programma usa modalità 0700/0600 su sistemi POSIX ma non configura BitLocker o ACL Windows.

## Ripristino privato dei cinque lotti — PIB 0.5

Al 10 dicembre 2026: 36 candidati, 25 acquisizioni storiche con entrambi gli hash (22 in attesa di audit, 3 evidence_missing), 11 fallimenti. Nessun originale ammesso. Sulla macchina privata autorizzata, con clone aggiornato al branch pib-0.5, Python, dipendenze e Poppler, si possono recuperare solo i 25 candidati già acquisiti, senza riprovare quelli bloccati. Prima verificare cifratura del disco, ACL e percorso esterno al repository. Conservare output e originali solo in locale. Non usare CI per trasferire gli originali.

```powershell
$corpus = Join-Path $env:USERPROFILE "PsicoAvvisi-holdout-private"
python -m pib.capture_candidates --register pib/holdout-candidates-01.json --only H004 H005 H006 H007 H009 H010 H011 H012 --local-corpus "$corpus" --expected-report pib/result-candidate-capture-01-2026-12-10.json
python -m pib.capture_candidates --register pib/holdout-candidates-02.json --only H013 H014 H019 H020 H021 --local-corpus "$corpus" --expected-report pib/result-candidate-capture-02-2026-12-10.json
python -m pib.capture_candidates --register pib/holdout-candidates-03.json --only H022 H023 H024 H025 --local-corpus "$corpus" --expected-report pib/result-candidate-capture-03-2026-12-10.json
python -m pib.capture_candidates --register pib/holdout-candidates-04.json --only H028 H029 H030 --local-corpus "$corpus" --expected-report pib/result-candidate-capture-04-2026-12-10.json
python -m pib.capture_candidates --register pib/holdout-candidates-05.json --only H031 H032 H033 H035 H036 --local-corpus "$corpus" --expected-report pib/result-candidate-capture-05-2026-12-10.json
```

I comandi sono istruzioni per la macchina privata, non un ripristino eseguito. Eventuali nuovi fallimenti o divergenze hash sospendono il caso. Il salvataggio non implica ammissione; verificare documento integrale, famiglia, evidenza e indipendenza, in particolare H022/H028/H033. Nessun classificatore o scoring.

## Ripristino cumulativo su PC privato — branch pib-0.5

Il comando `pib.restore_private` permette di pianificare tutti i lotti che possiedono un report di acquisizione univoco. Eseguire dalla radice del clone aggiornato con dipendenze Python e Poppler già installati. Il percorso deve essere esterno al repository, su disco cifrato e protetto da ACL locali; nessun upload e nessun uso di Actions per il ripristino.

```powershell
$corpus = Join-Path $env:USERPROFILE "PsicoAvvisi-holdout-private"
python -m pib.restore_private --corpus-dir "$corpus"
```

Il piano è senza rete e non scrive file. Solo dopo aver verificato il piano e l'archivio privato autorizzato:

```powershell
python -m pib.restore_private --corpus-dir "$corpus" --execute
```

Il ripristino verifica le impronte già registrate, evita copie differenti e non ritenta candidati senza acquisizione precedente. I report di ripristino rimangono nella cartella privata. Non inviare originali o ricevute contenenti dati personali al repository pubblico. Il risultato del ripristino non equivale ad ammissione nel manifest; eseguire poi revisione integrale e audit famiglie. Se un lotto è ancora in acquisizione e manca il report, attendere il suo consolidamento prima di usare il comando. Nessuna esecuzione reale sulla macchina privata è stata verificata da questa sessione.

## Aggiornamento lotti 13–14 (11 dicembre 2026)
Il piano cumulativo read-only ora include 80 restore_pending e 22 not_eligible (run 48686600593). I due nuovi report sono consolidati. Il comando cumulativo sopra rimane invariato; non è stato eseguito in modalità --execute. H097 richiede revisione pagina, H088 e H099 non riprovare senza motivo documentato. Non è un corpus congelato: 0/100 ammessi.

## Lotti 15–16 (11 dicembre 2026)
Report consolidati. 103 acquisizioni storiche con hash, di cui H129 known_overlap da escludere; 102 potenzialmente ripristinabili. Audit cumulativo da verificare. Usare il comando cumulativo documentato sopra esclusivamente su PC privato autorizzato; non è stato eseguito il ripristino effettivo.

Audit 48755285269 completato: 102 restore_pending, 30 not_eligible (incluso H129), piano senza rete e senza scrittura. Il minimo teorico di 50+50 non certifica l'indipendenza. Nessun ripristino reale o ammissione effettuati.

## Revisione privata guidata e congelamento (PIB 0.5, 11 dicembre 2026)

Lotto 17 consolidato: 112 casi ripristinabili, 30 non eleggibili. Il nuovo modulo `pib.private_review` è stato verificato su fixture sintetiche (run 48757624683), non sul corpus reale. Non eseguirlo in CI. Il percorso deve essere esterno al repository, su disco privato protetto e cifrato, con ACL appropriate. Non caricare originali, testo, decisioni o manifest privato in GitHub pubblico.

1. Aggiornare il clone sul ramo pib-0.5, senza sovrascrivere modifiche locali. Con Python, dipendenze e Poppler disponibili, effettuare prima il piano e poi il ripristino con `pib.restore_private` come descritto sopra. Non sovrascrivere divergenze hash; per HTML dinamici può essere necessaria una nuova acquisizione documentata e revisione, mai sostituire automaticamente gli hash.
2. Ispezionare l'archivio ripristinato (senza rete, senza scoring):
```powershell
$corpus = Join-Path $env:USERPROFILE "PsicoAvvisi-holdout-private"
python -m pib.private_review --corpus-dir "$corpus"
```
3. Generare una sola volta il file privato di revisione (rifiuta sovrascrittura):
```powershell
python -m pib.private_review --corpus-dir "$corpus" --prepare-template
```
4. Aprire gli originali e i testi locali e revisionare ogni caso. Editare `review-decisions.json` nella cartella privata, senza alterare gli hash. Ogni ammissione richiede `decision: "admit"`, `expected: true` o `false` secondo la natura della procedura (non stato temporale), una breve evidenza presente nel testo archiviato, motivazione, data ISO, `full_document_verified: true` e `family_verified: true` soltanto dopo le verifiche effettive. I campi iniziano vuoti/falsi. Escludere o differire casi dubbi, copie incomplete o famiglie duplicate. Non ammettere H022/H023/H028 al corpus combinato. Per le date e i requisiti/compensi serve successivamente una ground truth per campo separata, non prodotta da questo strumento. Non modificare la ground truth sulla base di risultati modello.
5. Congelare solo dopo 50 positivi e 50 negativi verificati:
```powershell
python -m pib.private_review --corpus-dir "$corpus" --freeze
python -m pib.independent --manifest "$corpus/manifest.json" --corpus-dir "$corpus"
```
Il freeze richiede corrispondenza hash, evidenze e audit anti-leakage, e rifiuta sovrascrittura del manifest. Le verifiche automatiche non sostituiscono il giudizio umano, né provano l'indipendenza rispetto a materiale di sviluppo non indicizzato. Il digest restituito va conservato privatamente. Non abilitare --score prima del gate 7, configurazione e criteri predefiniti. Non inviare testo originale o decisioni nominative nei log. Nessun archivio reale è stato ancora ripristinato o congelato da questa sessione.

## Ground truth indipendente per campi (PrivateFields, 11 dicembre 2026)

Dopo ripristino, verifica integrale e congelamento del manifest di classificazione, preparare le annotazioni **prima di qualunque scoring**:
```powershell
python -m pib.private_fields --corpus-dir "$corpus" --prepare
```
Il programma verifica il manifest frozen 50+50 e tutti gli hash. Genera field-review.json soltanto nella cartella privata, senza sovrascrittura. Tutti i campi iniziano unreviewed, non sono precompilati da classificatori. Per ogni documento e campo scegliere present (valori verificati), absent (dato non riportato), not_applicable, ambiguous (conflitto/indeterminatezza esplicita). Indicare una motivazione; present richiede items con value, section, evidence. Ambiguous richiede items con value null, section ed evidenza. Absent/not_applicable devono avere items vuoto. Registrare data di revisione ISO e full_fields_reviewed true solo dopo verifica effettiva.

Esempio puramente sintetico di items per una scadenza:
```json
{"state":"present","reason":"Termine esplicito nelle modalità di candidatura",
 "items":[{"value":{"audience":"esterni","date":"2027-01-31","time":"12:30","relative_rule":null},
 "section":"p. 3, art. 5","evidence":"TESTO ESATTO DEL DOCUMENTO"}]}
```
Usare il testo effettivo, non l'esempio. Le forme di value richieste da private_fields.py:
- act: kind e original_reference (riferimento o null).
- deadline: audience, date (ISO o null), time (HH:MM o null), relative_rule (regola o null); data o regola obbligatoria.
- access: profile e category (external, internal_only, public_employee_mobility, reserved, internal_priority_external, other).
- requirements: profile, obligation (mandatory/preferred), requirement.
- compensation: profile, amount_eur (stringa decimale, ad es. "40.00"), maximum_eur (stringa o null), unit (hour/day/month/year/total/session/other), basis (gross/net/unspecified).
- duration: profile e duration (testo).
- act kind: recruitment, reopening, extension, correction, revocation, ranking, commission, award, service_activation, education, planning, other.

Una volta completate tutte le annotazioni:
```powershell
python -m pib.private_fields --corpus-dir "$corpus" --freeze
```
Il programma controlla copertura, valori, hash e evidenze, genera fields-frozen.json senza sovrascriverlo e restituisce il digest. Non esegue scoring; non certifica la correttezza semantica dei valori. Per documenti multiprofilo con informazioni parziali, registrare solo valori sostenuti dalle evidenze e annotare le limitazioni nella motivazione. I criteri di valutazione e denominatori dei campi (compresi assenti/ambigui/non applicabili) devono essere stabiliti prima dell'uso dei risultati. Nessun originale, annotazione o manifest privato va pubblicato. Il run 48758489037 ha verificato 11 test del modulo e 40 controlli mirati complessivi, con fixture sintetiche, non con il corpus reale.

## Alternativa cloud privata autorizzata — 11 dicembre 2026
L'utente ha autorizzato un repository GitHub privato separato in sostituzione del PC. Non rendere pubblico quel repository, non attivare Pages, non aggiungere collaboratori non autorizzati. I file possono contenere dati personali e GitHub privato non equivale a cifratura end-to-end. Nessun originale/testo/manifest in questo repo pubblico. I divieti CI dei moduli locali restano in vigore: soltanto il wrapper dedicato al repo privato, con verifiche di visibilità, usa le funzioni offline e l'acquisizione esplicita, senza modificare o fare push al checkout pubblico. 107 originali e testi archiviati dopo sette run verdi, 84 identici a hash storici, 23 HTML nuovi con testo SHA identico, URL finale canonico e ricevuta di provenienza; nessuna ammissione. Budget spesa zero da verificare dall'account, runner standard con timeout e cap. L'istruzione precedente sul PC resta una modalità alternativa, non un prerequisito. La procedura privata di revisione e le ricevute restano nel repository riservato. Non utilizzare artifact pubblici o pubblicare originali.

Aggiornamento: 116 originali privati, 28 note di revisione, 9 selezioni provvisorie (2+7) sottoposte ad audit offline senza overlap rilevati; non sono approvazioni umane o corpus congelato. Continuare con revisione effettiva dei PDF e delle restanti unità HTML nel repository riservato. Nessun PC necessario.

Aggiornamento: il wrapper riservato supporta anche revisione PDF con controllo pagina per pagina e provenienza. 16 preselezioni, nessun congelamento. Le evidenze e le annotazioni restano nel repository privato.

Aggiornamento: 124 originali archiviati e 28 preselezioni (6+22), nessun congelamento. Capienza teorica aggiornata 52+53. Annotazioni e manifest esclusivamente nel repository privato.

## Sequenza autorizzata aggiornata
La fase 6 tecnica è chiusa; il gate di corpus integrale 50+50 e campi frozen è bloccante all'ingresso della fase 8. Hybrid-1 è congelato sul codice testato 33a658614d619875692d1ac7f43a331579f19559. Non utilizzare il corpus privato per addestramento, tuning o scelta del modello. Prima di ogni scoring, completare la revisione e le annotazioni, congelare manifest/digest e protocollo; il confronto fra tre versioni richiede ancora adapter dedicato.

Fase 8: 47 note e 32 preselezioni (7+25); congelamento non avvenuto. Replay pubblico solo sintetico. Nessuno scoring reale prima di corpus, campi, riproducibilità e protocollo verificati.
