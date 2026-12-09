# PsicoAvvisi 0.3.1 — beta indipendente

Osservatorio gratuito per psicologi e psicoterapeuti. Interfaccia statica, crawler Python e archivio JSON. Nessuna chiave API o servizio a pagamento. Le fonti istituzionali selezionate vengono affiancate all'anagrafe MIM delle scuole statali e paritarie della Campania, raggruppate per sito e provincia. L'elenco effettivo è prodotto durante il primo avvio.

## Pubblicazione su GitHub Pages

Repository pubblico dedicato, branch main. Settings → Pages → Build and deployment → Source: GitHub Actions. Actions → PsicoAvvisi - scansione e pubblicazione → Run workflow (main). Il workflow esegue i test, cerca i bandi, aggiorna l'archivio e pubblica il sito. Se una policy impedisce il commit o il deploy, verificare Settings → Actions → General e Pages.

Scansione ogni giorno alle 08:00 Europe/Rome. GitHub può ritardare i job o disattivare workflow programmati di repository pubblici inattivi. Nessun runner a pagamento previsto; utilizzare esclusivamente runner standard. Non caricare dati privati o credenziali.

## Esecuzione locale (Python 3.12)

- python -m pip install -r requirements.txt
- python -m unittest discover -s tests -v
- python regional.py --workers 16
- python -m http.server 8080 --directory site

Aprire http://localhost:8080. I preferiti sono locali al browser.

## Limiti

40 richieste per fonte, massimo 4 pagine di elenco, 12 avvisi e 10 allegati per fonte. Timeout del job 120 minuti; un unico avvio giornaliero, fino a 16 worker, siti dello stesso host elaborati in sequenza. Le pagine bloccate da robots.txt non vengono aggirate. Analisi HTML e PDF testuali (12 MB/80 pagine max); OCR, rendering JavaScript, form di ricerca, paginazione specifica, inPA/BURC sono da integrare. I turni vacanti generici richiedono un estrattore tabellare dedicato. Le date sono estratte solo da formule esplicite di scadenza della domanda; verificare sempre il documento originale. I risultati non ritrovati restano in archivio come da ricontrollare. Duplicati tra enti diversi possono persistere. I PDF non sono archiviati, solo link e metadati. Non pubblicare informazioni personali. ASL Caserta potrebbe non rendere pubblici i bandi senza autenticazione. Il parsing dal vivo e la copertura devono essere validati. Notifiche ed estrazione completa dei requisiti sono fasi successive.

## Anagrafe regionale
Dati MIM (IODL 2.0), aggiornati ogni sette giorni durante l'unico workflow quotidiano. Importazione statali e paritarie di tutti i gradi, raggruppamento dei plessi con lo stesso sito e indicazione delle scuole senza URL. In caso di errore si conserva l'ultimo archivio valido, con errore visibile. Non vengono importati recapiti e-mail. La ricerca di counseling/counselling, mentoring, psicologia, sportelli e requisiti LM-51 è indicativa. La copertura e la durata della scansione regionale devono essere validate sul primo run; i portali con JavaScript e documenti senza testo restano limiti noti.

## Filtro professionale 0.2.1
Esclusione di esiti, convocazioni, graduatorie, atti di assegnazione, avvisi per alunni, libri di testo e selezioni solo interne. Mentoring/counseling richiedono un avviso di selezione professionale o evidenza specifica nel documento. PNRR e dispersione scolastica non bastano. I vecchi risultati senza evidenza nel titolo sono rimossi dall'indice pubblico e rivalutati con la prossima scansione. La cronologia precedente resta in Git. Il filtro è prudenziale: alcuni bandi con titolo generico potrebbero essere temporaneamente esclusi. La modalità manuale 'publish_only' pubblica senza avviare il crawler; il calendario quotidiano rimane invariato.

## Compensi orari 0.2.2
Estrazione conservativa di importi espliciti in euro/ora da HTML e PDF testuali, con fonte e trattamento lordo/netto solo se indicato. Più tariffe sono mostrate separatamente senza attribuirle automaticamente al profilo. Nessun calcolo dal totale. Gli avvisi già archiviati sono riletti una sola volta durante la pubblicazione, senza ricerca regionale. Il filtro orario è facoltativo. Importi non rilevati non equivalgono a compenso assente; OCR e tabelle complesse restano limiti.

## Schede 0.2.3
Layout compatto con preferiti, stato, località, ente, categoria, compenso, durata, scadenza, allegati espandibili e accesso al bando. Importo complessivo e monte ore sono estratti solo se espliciti, senza calcoli o descrizioni inventate. Orario di scadenza solo quando associato alla scadenza estratta. La rilettura mirata degli avvisi esistenti non è una scansione regionale.

## Duplicati 0.2.4
Identità per URL normalizzato e PDF principale, con SHA-256 dei PDF acquisiti. Non si eliminano bandi solo per titolo simile, moduli condivisi, scadenze incompatibili o riaperture. Gli ID precedenti restano come alias per i preferiti. Avvisi omogenei dello stesso istituto sono mostrati in un gruppo espandibile, senza perdere i documenti dei singoli plessi. L'archivio esistente viene riorganizzato in pubblicazione, senza scansione regionale.

## Validità 0.2.5
La schermata predefinita richiede una scadenza di candidatura esplicita, non trascorsa, con documento e frase di evidenza. La data di prima rilevazione non determina mai la validità. Scadenze mancanti, conflittuali e avvisi non riconfermati restano in filtri separati. Le date negli URL sono soltanto indizi. La rilettura degli avvisi esistenti non è una scansione regionale. Le scadenze relative e gli albi non leggibili richiedono ulteriori adattatori; non presumere che un elenco vuoto equivalga all'assenza di bandi.

## Acquisizione 0.3.0
Rilevamento dei collegamenti pubblici Argo, Nuvola, Spaggiari e Gecodoc (anche iframe), RSS pubblicizzati, maggiore profondità e limiti per fonte. Non sono ancora implementati rendering JavaScript o API specifiche dei gestionali. Robots.txt segue redirect sullo stesso sito, blocchi espliciti non aggirati. OCR locale Tesseract italiano per PDF illeggibili: massimo 2 documenti per fonte, prime 3 pagine. Scadenze relative solo con data di pubblicazione esplicita nello stesso testo. inPA e BURC aggiunti come fonti sperimentali; copertura da verificare. Nessuna API a pagamento, nessun modello AI integrato. Una sola scansione regionale giornaliera; rilettura archivio durante pubblicazione.

## Fonti istituzionali 0.3.1

L’anagrafe MIM resta la base per statali e paritarie. I siti mancanti delle statali
sono integrati con [Enti, Indice PA (AgID, CC BY 4.0)](https://indicepa.gov.it/ipa-dati/dataset/enti)
usando codici meccanografici esatti e conservando i siti MIM già presenti.
Un URL in anagrafe indica un recapito istituzionale. La raggiungibilità del crawler
è riportata separatamente nella diagnostica.

Sono stati aggiunti elenchi di ASL, ospedali, università, comuni e ambiti sociali.
La Gazzetta Ufficiale usa i sommari degli ultimi 30 giorni e il testo degli atti
degli enti campani riconosciuti. Il BURC legge la prima pagina di ciascun avviso
riconoscibile nel fascicolo pubblico più recente, fino a 56 MB e 1.000 pagine,
con Poppler. Le edizioni prive di testo e le scadenze riportate solo nelle pagine
successive possono sfuggire. Una fonte consultabile può restituire zero avvisi pertinenti.
inPA usa la sitemap pubblica e le schede HTML, con un limite di 48 avvisi nazionali recenti per scansione. La campionatura non copre tutti i bandi del portale. ANAC resta in diagnostica quando l’accesso automatizzato è limitato.
Il catalogo ANAC riguarda appalti e non è una fonte di assunzioni.

`python regional.py --institutions-only` aggiorna le fonti selezionate e l’anagrafe,
conservando l’archivio e la data della scansione regionale. Lo stesso controllo
parte quando cambia `sources.json` e si può avviare con la modalità `institutions`.
La scansione regionale programmata resta una al giorno, alle 08:00 Europe/Rome.
