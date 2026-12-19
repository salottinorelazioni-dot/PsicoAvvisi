# PsicoAvvisi 0.4.6 — beta indipendente

Osservatorio gratuito per psicologi e psicoterapeuti. Interfaccia statica, crawler Python e archivio JSON. Nessuna chiave API o servizio a pagamento. Le fonti istituzionali selezionate vengono affiancate all'anagrafe MIM delle scuole statali e paritarie della Campania, raggruppate per sito e provincia. L'elenco effettivo è prodotto durante il primo avvio.

## Pubblicazione su GitHub Pages

Repository pubblico dedicato, branch main. Settings → Pages → Build and deployment → Source: GitHub Actions. Actions → PsicoAvvisi - scansione e pubblicazione → Run workflow (main). Il workflow esegue i test, cerca i bandi, aggiorna l'archivio e pubblica il sito. Se una policy impedisce il commit o il deploy, verificare Settings → Actions → General e Pages.

Scansione ogni giorno alle 08:13 Europe/Rome, con controllo di recupero alle 09:17. GitHub può ritardare i job o disattivare workflow programmati di repository pubblici inattivi. Nessun runner a pagamento previsto; utilizzare esclusivamente runner standard. Non caricare dati privati o credenziali.

## Esecuzione locale (Python 3.12)

- python -m pip install -r requirements.txt
- python -m unittest discover -s tests -v
- python regional.py --workers 16
- python -m http.server 8080 --directory site

Aprire http://localhost:8080. I preferiti sono locali al browser.

## Limiti

La scansione regionale effettua fino a 60 richieste per fonte, con eccezioni
documentate per i portali istituzionali. Segue fino a 7 pagine di elenco, 18
avvisi e 16 allegati per ente. Il limite del job è 120 minuti con un solo avvio
giornaliero, fino a 16 worker. Gli indirizzi dello stesso sito sono elaborati in
sequenza e si rispettano i limiti di accesso dichiarati. Le date negli URL sono
indizi e i risultati non più riconfermati restano da ricontrollare. Duplicati
tra enti diversi possono persistere. Le fonti con accesso negato o non verificabile
restano in diagnostica.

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
inPA usa la sitemap pubblica e le schede HTML. Elabora fino a 48 schede nazionali per scansione e riprende le voci non lette o aggiornate. Le date della sitemap servono esclusivamente per la rilettura. ANAC resta in diagnostica quando l’accesso automatizzato è limitato.
Il catalogo ANAC riguarda appalti e non è una fonte di assunzioni.

`python regional.py --institutions-only` aggiorna le fonti selezionate e l’anagrafe,
conservando l’archivio e la data della scansione regionale. Lo stesso controllo
parte quando cambia `sources.json` e si può avviare con la modalità `institutions`.
La scansione regionale programmata resta una al giorno.

## Acquisizione 0.3.2

Spaggiari, Argo (incluse le viste precedenti), Nuvola e Gecodoc riconoscono
le righe degli albi con oggetto, pagina di dettaglio, allegati e link di paginazione.
L’interpretazione dipende dalla struttura pubblicata dal singolo ente.
La scansione regionale può renderizzare fino a sei pagine al giorno con Chromium
via Playwright, se installato. Il browser accede solo all’origine del portale,
via GET e nel rispetto di robots.txt e delle pause dichiarate dal sito. Un
blocco del server rimane visibile in diagnostica; nessuna autenticazione è prevista.

Sono leggibili PDF, DOCX, buste P7M con contenuto estraibile e ZIP con allegati
selezionati. Il PDF conserva l’impaginazione mediante Poppler quando possibile,
con OCR locale per i documenti senza testo. Il testo di uno ZIP con più documenti
serve per la pertinenza e non attesta la scadenza. I file sono riutilizzati per
impronta durante la scansione. Per i bandi con collegamento diretto a un
documento e un ETag forte viene riusata l’evidenza archiviata quando il sito
conferma che la copia è invariata. Il rilascio rilegge gli avvisi già indicizzati
privi di scadenza senza rilanciare la scansione regionale.

## Classificazione semantica locale 0.3.3

La scansione regionale può analizzare fino a 48 documenti potenzialmente
pertinenti con [Multilingual E5 Small](https://huggingface.co/intfloat/multilingual-e5-small)
in ONNX int8 su CPU, usando i pesi MIT dell’autore, con revisione e impronte
SHA-256 fissate. I pesi e il tokenizer occupano circa 130 MiB. Le richieste
dei bandi non vengono inviate a un servizio di inferenza remoto.

Il modello aggiunge un segnale sperimentale diagnostico. La sola somiglianza
semantica non determina l’inclusione o la candidabilità. Nel campione preliminare
di 12 casi misti sintetici e documentali il segnale positivo ha intercettato
6/6 casi pertinenti e ha incluso 4/6 casi negativi al margine zero. Il picco
locale è stato di circa 481 MiB, con caricamento inferiore a un secondo e
30 ms circa per i 12 esempi brevi dopo il caricamento. Non sono misure di
prestazione sul catalogo regionale. L’evidenza di un requisito esplicito, come
LM-51 o un elenco di lauree ammesse, può confermare la pertinenza anche con
un titolo generico.

Per ripetere il benchmark con Python 3.12:

```sh
python -m pip install -r requirements.txt -r requirements-semantic.txt
python semantic.py /tmp/psico-e5 --benchmark tests/fixtures/semantic_it.json
```

## Evidenze e scadenze 0.3.4

Le schede riportano i campi documentati, con URL della fonte per ciascun dato.
Le scadenze esplicite discordanti e le scadenze relative BURC in conflitto con
la pagina istituzionale sono visibili in archivio e richiedono verifica. La
data di rilevazione resta separata dalla data di pubblicazione. Gli importi
annui e le ore settimanali sono mostrati con l’unità dichiarata nell’avviso.
Le revoche, rettifiche, proroghe e riaperture aggiornano il precedente avviso
se l’atto dell’ente collega espressamente l’originale. Gli atti privi di un
collegamento univoco richiedono verifica manuale.

È stato aggiunto il portale dei concorsi AOU San Giovanni di Dio e Ruggi
d’Aragona. Un aggiornamento a `sources.json` avvia una rilettura delle sole
fonti introdotte o modificate. La modalità manuale `institutions` consulta
tutte le fonti istituzionali selezionate.

## Segnalazioni e Telegram 0.3.5

Da «Leggi tutto» si può segnalare un avviso come non pertinente, duplicato o
scaduto e annullare la segnalazione. Il browser posiziona più in basso gli
avvisi segnalati. Dopo due segnalazioni di non pertinenza per lo stesso ente
e ambito, abbassa la priorità degli avvisi simili. Una modifica documentata
della scadenza rende superata la precedente segnalazione di scadenza.
Le preferenze restano sul dispositivo che le ha prodotte.

Le [notifiche Telegram](https://core.telegram.org/bots/faq#broadcasting-to-users)
sono fattibili senza costo con i limiti ordinari di un bot. La simulazione
locale seleziona gli avvisi verificati e confronta ID, alias e documenti
con un elenco di notifiche già registrate. Il comando produce solo un elenco
e funziona senza token o chat.

```sh
python notify_preview.py site/data.json --already-sent previous-keys.json
```

## Validazione 0.4.0

Il [rapporto del 9 dicembre 2026](validation/README.md) confronta un campione
pubblico di Rivelio con i bandi originali e l’archivio di PsicoAvvisi.
GitHub Actions esegue il confronto sui dati effettivi prima di pubblicarli.

## Recupero della scansione e filtri 0.4.1

Il calendario delle 08:13 e il recupero delle 09:17 usano lo stesso gruppo di
concorrenza. Ogni avvio programmato legge l'ultimo archivio da main dopo aver
ottenuto il runner. Se la scansione è già stata salvata e pubblicata oggi,
il controllo termina prima di installare le dipendenze. Se i dati risultano
salvati ma il sito non li mostra, il controllo ripubblica l'archivio. Una
lettura istituzionale mirata non conta come scansione regionale.

La fonte UniSA per gli incarichi dipartimentali acquisisce le schede con
insegnamenti affini alla psicologia. Il termine è estratto dalla singola
scheda nella pagina ufficiale. Gli allegati esclusi da robots.txt restano
cliccabili e i dati disponibili solo negli allegati restano da verificare.
Il confronto del 9 dicembre resta il riferimento iniziale della 0.4.0.

La ricerca comprende attività, qualifiche e titoli documentati. Il filtro del
compenso distingue tariffe orarie, importi per incarico e importi annui. Il
filtro per esterni si basa su clausole esplicite e mostra separatamente accesso
condizionato, riserva interna e casi da verificare. I bandi precedenti senza
una clausola registrata rientrano nei casi da verificare.

## Copertura istituzionale 0.4.2

Il catalogo comprende 40 fonti pilota regionali, oltre ai quattro portali di
ricerca trasversale. Il rilascio verifica le fonti configurate su un runner
standard. La diagnostica distingue pagine, schede, documenti, errori e avvisi
accettati. Raggiungere la pagina di una fonte indica che il sito risponde,
mentre leggere schede e documenti misura la copertura effettiva.

inPA e BURC salvano in `portal_state.json` quali voci sono state lette con
successo e quali restano da riprovare. Il BURC elabora fino a tre fascicoli
per scansione, a partire dai PDF pubblicati nella pagina ufficiale.
Lo stato di rilettura viene salvato con l’archivio nello stesso commit e
resta fuori dai file distribuiti su Pages. Le riletture istituzionali non
riavviano il controllo regionale.


## Verifica per incarico 0.4.3

Le tabelle elaborate nei PDF multiprofilo conservano i requisiti, i compensi e
le scadenze nelle sezioni da cui sono stati estratti. Le scadenze documentate
in comune valgono per le posizioni della stessa procedura. Convocazioni e
termini per candidarsi restano distinti. L’OCR esteso è limitato a un fascicolo
di specialistica ambulatoriale dell’ASL Salerno per scansione, fino a 16 pagine.
L’annuncio originale e gli atti collegati esplicitamente restano consultabili.


## Ricerca e profilo locale 0.4.4

I filtri combinano attività, qualifiche, accesso e compenso sul singolo incarico.
Una soglia monetaria si applica al tipo di compenso scelto, con priorità agli
importi documentati. Gli importi indicati solo come massimi restano visibili
quando il filtro non imposta un minimo. Il profilo di ricerca si salva sul
browser da «Filtri professionali e profilo».

La ricerca riconosce le varianti italiane e le sigle più comuni. Il ranking dà
precedenza ai termini nel profilo e nei requisiti. Il modello E5 resta uno
strumento di confronto locale fino a misure indipendenti su un campione reale.


## Notifiche Telegram

Il bot invia un riepilogo alla chat configurata dopo la pubblicazione.
Il riepilogo include fino a otto nuovi avvisi con scadenza verificata,
aggiornamenti documentati e un promemoria nei tre giorni precedenti la scadenza
per i bandi già annunciati. I rilasci eseguono la sola anteprima del riepilogo.

1. Crea un bot dedicato con [@BotFather](https://t.me/BotFather) e premi **Avvia**
   nella chat privata del bot.
2. Recupera l'identificativo numerico della chat. Su un computer personale, invia
   al bot `/start CODICE`, usando un codice casuale di almeno 12 caratteri.
   Dalla cartella del progetto, esegui
   `python telegram_digest.py --find-chat CODICE` e inserisci il token al prompt.
   Il comando restituisce l'identificativo della sola chat associata al codice.
3. Salva il token in `PSICO_TELEGRAM_BOT_TOKEN` e l'identificativo in
   `PSICO_TELEGRAM_CHAT_ID`, nei
   [segreti GitHub Actions](https://github.com/salottinorelazioni-dot/PsicoAvvisi/settings/secrets/actions).
   Conserva le credenziali fuori dai file del progetto.
4. Avvia il [workflow](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/workflows/scan.yml)
   su `main` con modalità `telegram_check`. Verifica bot e chat e aggiorna la
   sezione **Notifiche**. Questa modalità evita scansioni e invii.
   La modalità `publish_only` consente di inviare il riepilogo corrente
   quando contiene eventi da notificare.

Il sito riceve soltanto il nome pubblico del bot e l'esito della verifica.
Il registro antiduplicati conserva le sole impronte degli eventi e lo stato
dei tentativi. I tentativi con esito incerto evitano un secondo invio.

## Validazione 0.4.5

Il [rapporto](validation/RIFERIMENTI.md) descrive i 50 avvisi indipendenti,
i 20 controlli negativi e i tre riferimenti pubblici già abbinati a Rivelio.
Ogni pubblicazione aggiorna `benchmark.json`, raggiungibile da «Diagnostica
delle fonti».


## Ricerca sperimentale nei requisiti 0.4.6

Tre fonti pilota in Campania consentono fino a tre letture aggiuntive per
fonte sugli avvisi con titolo generico. Si parte dagli avvisi già intercettati
dalle regole e si leggono fino a due allegati per ogni lettura aggiuntiva,
nel limite ordinario di richieste. Ogni accesso passa dai controlli robots.txt.
La lettura può trovare una laurea LM-51 riportata solo nel documento.

E5 confronta fino a tre passaggi per documento. I suggerimenti sopra la
soglia di 0,035 appaiono nel filtro «Da verificare» con l’estratto e il
link ufficiale. Le segnalazioni restano distinte dagli avvisi dell’archivio
e dalle notifiche Telegram. Il confronto numerico è in «Diagnostica delle
fonti» e in [validazione](validation/SEMANTICA.md).

## Verifica supervisionata scuole 0.5.8
Undici esiti manuali del 9 dicembre 2026 sono registrati in deadline_reviews.json; un ZIP non disponibile resta da acquisire. Le date esatte provengono dalle clausole di candidatura; negli altri casi l'esito manuale è distinto dalla data di protocollo. Le intestazioni datate sono indizi di archivio, non prova automatica di scadenza. Le riserve obbligatorie agli interni prevalgono sul titolo; la sola priorità non è motivo di esclusione. I casi alimentano test di regressione, non un nuovo addestramento del modello E5. Nessun servizio a pagamento.

## Verifica supervisionata sanità 0.5.9
Sedici esiti raccolti il 9 dicembre 2026 in deadline_reviews.json. I conflitti BURC/portale del Ruggi restano aperti. Le scadenze esplicite delle relate e delle schede ospedaliere sono riconosciute; le date relative senza pubblicazione certa non vengono inventate. Due coppie di duplicati sono associate per procedura verificata. Profilo Dirigente psicologo distinto e filtro dedicato. Le verifiche sono regole e test, non riaddestramento del modello E5. Restano da migliorare la lettura delle incompatibilità e dei requisiti preferenziali, i formati ordinali non coperti e il calendario delle proroghe.


### Interfaccia essenziale (UI v38)
Bandi, Salvati e Impostazioni: niente riquadri tecnici nella ricerca. Provincia, settore e stato sempre disponibili; criteri professionali facoltativi sotto Altri filtri. Documenti, fonti e assistente candidatura in dettagli espandibili. Il pulsante **Nuova ricerca** apre il workflow GitHub ufficiale: accedi con un account abilitato, Run workflow, branch main, modalità `force_scan`. Questa modalità manuale permette una nuova scansione regionale anche se quella giornaliera è già stata eseguita. La pianificazione automatica resta una al giorno, il gruppo di concorrenza impedisce scansioni simultanee; nessun token nel sito e nessuna attivazione anonima. `scan` conserva il controllo giornaliero; `publish_only` non avvia il crawler. La modalità manuale può inviare il riepilogo Telegram se configurato, come la scansione normale. Non abusare della modalità forzata.


### Ricerca diretta (UI v39)
Nuova ricerca invia una richiesta POST autenticata direttamente all'API GitHub del workflow scan.yml (main, force_scan). Alla prima pressione nella pagina, il gestore inserisce un token fine-grained limitato al repository PsicoAvvisi, Actions Read and write, durata breve. Il token resta soltanto in memoria JavaScript fino a chiusura/ricarica o scollegamento; non inserirlo nel codice, nei segreti pubblici, nel repository o in chat. Nessun server aggiuntivo. Se una pubblicazione/scansione è già in corso, non invia un altro dispatch. La conferma API non equivale al completamento; quando disponibile l'identificativo, mostra lo stato del run. I test usano esclusivamente token fittizi e risposte simulate, senza scansione reale.


### Assistente Telegram interattivo
Il workflow `telegram-bot.yml` legge i comandi della sola chat privata configurata ogni 5 minuti (intervallo minimo di GitHub Actions, a cui possono aggiungersi ritardi di coda ed elaborazione). Non è un servizio in tempo reale; non esegue scansioni regionali periodiche aggiuntive. `/start` mostra il menu; `/bandi`, `/nuovi`, `/scuole`, `/sanita`, `/napoli`, `/scadenze` consultano l'archivio di main e mostrano fino a otto avvisi con scadenza verificata. `/stato` controlla la scansione/pubblicazione, `/cerca` richiede force_scan solo se non risulta un workflow attivo e non è stata richiesta una scansione manuale negli ultimi 15 minuti. I comandi di scansione vecchi di oltre 30 minuti non vengono eseguiti. `/impostazioni` permette filtri provincia/settore, pausa e promemoria. Le preferenze sono cifrate con il token del bot e l'identificativo chat e salvate in un ramo di stato separato `telegram-settings` del repository pubblico: nessun token, ID o testo in chiaro; dopo rotazione del token o cambio chat usare Ripristina filtri. Se non sono leggibili l'invio automatico viene sospeso. I comandi non leggono dati personali del profilo web. La pianificazione giornaliera resta invariata. Il bot usa il GITHUB_TOKEN temporaneo del workflow, non un nuovo PAT. Nessun servizio esterno a pagamento. I test usano soltanto dati fittizi e API simulate.

La frequenza di controllo dei comandi non modifica l'orario della scansione regionale (08:13 Europe/Rome), né la protezione contro richieste ripetute di scansione nei 15 minuti precedenti. Usa il runner Linux standard del repository pubblico. Nessun long polling permanente o servizio aggiuntivo.


### Telegram in tempo reale — Cloudflare Workers Free
Il webhook riceve i comandi subito, senza attendere la schedulazione GitHub. La scansione dei bandi e i riepiloghi restano su GitHub. L'account Cloudflare deve essere sul piano Workers Free, con sottodominio workers.dev già inizializzato. Crea un API token Cloudflare da modello Edit Cloudflare Workers, limitato al solo account; su GitHub aggiungi i secret CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN e PSICO_GITHUB_ACTIONS_TOKEN (fine-grained PAT già usato per la ricerca web, solo repository PsicoAvvisi, Actions Read and write). Non modificare i segreti Telegram esistenti. Dopo che la pubblicazione su Pages contiene telegram-index.json, esegui il workflow telegram-cloudflare.yml in modalità activate su main. Il workflow riusa i segreti Telegram, trasferisce le preferenze, verifica autenticazione, indice e menu, poi registra il webhook; solo a quel punto disabilita il polling. Il Worker usa un Durable Object SQLite gratuito per preferenze e deduplicazione delle richieste; non accetta altre chat né richieste prive del segreto webhook. Le preferenze sono lette da GitHub attraverso un endpoint autenticato e, in caso di errore, il riepilogo è sospeso. Non sono presenti piani o risorse a pagamento. La ricerca forzata richiede il PAT GitHub non scaduto; i comandi di sola consultazione non lo usano. Per tornare alla modalità a cinque minuti esegui il workflow con mode rollback: esporta le preferenze, rimuove il webhook e riabilita il polling. Non revocare il token Telegram prima del rollback. La latenza dipende da Cloudflare, Telegram e GitHub: non è garantita una risposta in un numero fisso di secondi.

L'installazione Cloudflare scopre automaticamente l'Account ID se il token è limitato a un solo account; preserva un sottodominio esistente e ne crea uno gratuito solo quando esplicitamente mancante. Non sono necessarie autorizzazioni di fatturazione. `CLOUDFLARE_ACCOUNT_ID` è facoltativo per account univoci. Il push del solo workflow di installazione attiva il preflight; senza il PAT dedicato non modifica il webhook, lasciando operativo il polling.

### Estensione scolastica Lazio
L'anagrafe MIM statale e paritaria comprende Campania e Lazio; Indice PA integra esclusivamente siti scolastici ufficiali. Il Lazio (Roma, Frosinone, Latina, Rieti, Viterbo) è limitato al settore Scuole; i settori e le fonti Campania restano invariati. L'importazione dell'anagrafe non certifica l'avvenuta scansione. Prima scansione Lazio alla successiva esecuzione giornaliera o manuale; nessuna seconda schedulazione. I riferimenti BURC e i benchmark storici restano campani. UI v40. Il bot mostra i bandi del Lazio nelle liste generali e scolastiche dopo la pubblicazione dell'indice; i filtri personali di provincia restano quelli esistenti.

## 0.6.2 — Recupero dei bandi multiprofilo e catalogo leggero

Le schede inPA della Campania vengono esaminate anche attraverso gli allegati
principali PDF esplicitamente collegati, entro 24 documenti e 136 richieste
complessive per scansione, mantenendo i controlli robots.txt, i limiti e le
pause della fonte. Niente endpoint inventati o aggiramento di restrizioni.
I titoli generici con documento non acquisibile rimangono nella coda e
nella diagnostica, non sono validati in automatico. Una quota dei 96 slot
viene destinata alle schede più vecchie ancora da leggere. Il primo ciclo
riaccoda le schede precedentemente lette senza documenti; non altera la
data della precedente scansione.

Il bando Sele Inclusione del 27 novembre 2026 è registrato separatamente in
institutional_reviews.json come verifica documentale del 18 dicembre,
non come scoperta autonoma o campione di addestramento. Scadenza 27 dicembre,
due posti per psicologi, fonte Allegato A su inPA. Le aperture successive
richiedono conferma della scheda e identità del documento; le chiusure,
variazioni e conflitti prevalgono sulla verifica storica. L'estrazione delle
quantità multiprofilo controlla anche la somma dei posti dichiarati.

Il sito genera catalog.json durante il rilascio, senza la diagnostica delle
fonti; data.json e schools.json sono consultati su richiesta. Il catalogo
originale resta disponibile per Telegram, benchmark e controlli di integrità.
Il layout presenta profilo, posti documentati, orario e scadenza con priorità.
La fonte pubblica Ossian (https://ossian.cloud/concorsi/dati.html) offre
un CSV aggiornato con contenuti inPA CC BY 3.0. È usata esclusivamente per
dare priorità alle schede ufficiali della Campania, mai per attestarne
professioni, posti, scadenze o candidabilità; se non accessibile, rimane
operativa la sitemap inPA. Il catalogo riporta l'attribuzione. Restano da
misurare la copertura live e l'effettivo incremento di bandi verificati.

## 0.6.3 — Copertura istituzionale e priorità documentale

Ispirazione funzionale dal confronto con i servizi pubblici, senza
riprodurne l'interfaccia, il codice, le schede o il database: le selezioni
multiprofilo devono essere analizzate per singola figura professionale,
anche quando il titolo non menziona la psicologia. Il registro degli
ambiti territoriali della Regione Campania (Carta dei servizi per
l'autismo, DGR 124/2024) permette di individuare ulteriori fonti sociali
ufficiali, complementari a inPA, BURC, ASL, università e scuole.
Il servizio istituzionale Filo di Arianna (https://oprc.it/news/online-filo-di-arianna-ricerca-bandi-psicologia/)
dichiara più di 500 fonti nazionali e regole/parser automatici: è un
riferimento comparativo pubblico, non una sorgente di dati incorporata.
Non conosciamo gli algoritmi privati degli altri servizi.

Il motore ordina le schede candidabili per segnali professionali,
contesto, multiprofilo, natura dell'ente e profili esplicitamente
non pertinenti. Questi segnali stabiliscono l'ordine di lettura,
non l'ammissibilità; manteniamo quote di recupero per gli altri
documenti e i controlli sulla fonte ufficiale. La diagnostica conta
le fonti istituzionali e sociali realmente raggiunte, priorità e
letture rinviate. Il nuovo catalogo distingue i bandi con scadenza
rilevata dalle segnalazioni ufficiali recenti ancora da verificare:
queste ultime non entrano nel conteggio dei verificati o nelle
notifiche Telegram. Il portale di riferimento resta sempre consultabile.
Campania (tutti i settori), Lazio (solo scuole), stessa scansione
automatica giornaliera, budget e vincoli robots invariati.

## 0.6.4 — Fonti di lavoro non concorsuali, territorialmente verificate

La ricerca del 18 dicembre ha individuato a Cava de' Tirreni un
incarico di psicologia in libera professione sulla pagina ufficiale
dell'Associazione La Nostra Famiglia, non un concorso inPA.
La fonte è ora registrata nel settore Sanità; un parser separato legge
i collegamenti pubblicati nell'elenco "Lavora con noi", ammettendo solo
le pagine dell'ente con sede locale dichiarata, ruolo pertinente,
effettiva ricerca di un professionista e istruzioni di candidatura.
Il titolo o lo slug consentono la scoperta, non la pubblicazione.
Un contesto nazionale non implica che l'opportunità sia campana.
Scadenza, compenso e requisiti provengono dal testo ufficiale.
Non vengono importati dati né riprodotte schede del portale degli Ordini.

## 0.6.5 — Ricerca multicanale e avvisi del terzo settore

- Per le schede inPA aperte e prioritarie prive di documento principale,
  il motore tenta una seconda via pubblica: sito dichiarato dall'ente e
  sezioni di bando già registrate. Il parser segue i link pubblicati,
  anche verso un albo esterno espressamente associato all'ente; non
  aggira robots.txt o controlli di accesso. Il PDF recuperato deve
  contenere titolo coerente, numeri identificativi e scadenza verificata
  indipendentemente. Massimo tre tentativi e dodici letture aggiuntive per
  scansione inPA, entro il budget complessivo. I casi incerti restano lead.
- Fonti dirette aggiunte: LESS Impresa Sociale (Napoli), Cooperativa La
  Città della Luna (Salerno), Cooperativa Terzo Millennio (Benevento).
  La scheda LESS del 16/12/2026 è un caso di sviluppo: ruolo, sede di lavoro,
  contratto, tariffa e scadenza sono nella tabella dell'avviso originale.
  Il nuovo lettore richiede una singola tabella con ruolo psicologico,
  sede campana esplicita, data valida e modalità di candidatura;
  non promuove candidature spontanee o pagine generiche. Il settore
  Terzo settore è distinto dagli enti pubblici anche nei filtri.
- I portali di riferimento sono osservati come benchmark funzionale,
  non acquisiti come fonti del catalogo. Il test di regressione del nuovo
  percorso usa fixture sintetiche e non è una stima del recall reale.
  Restano invariati aggiornamento giornaliero e copertura geografica.

## 0.6.6 — Correzione lettore Elementor

La prima scansione reale di LESS ha individuato il collegamento ma non la
scheda: il template Elementor usa il primo elemento `article` per gli avvisi
correlati. Il lettore ora associa il titolo e il contenuto univoci dello
stesso template single-post ed esclude il pannello laterale. Test di
regressione aggiunto per questa struttura reale.

### Confronto periodico delle opportunità pubbliche (0.6.10)

Dopo la scansione, anche durante una pubblicazione, il controllo dei collegamenti
pubblici tenta un aggiornamento al massimo una volta al giorno. Conserva solo
URL originali e diagnosi, non descrizioni o scadenze dei portali di confronto.
Il monitor rispetta robots.txt, i limiti di richiesta e le risposte di accesso;
assenza di HTML leggibile, errori o liste troncate sono dichiarati esplicitamente.
Il rendering JavaScript pubblico tenta, ove consentito, anche il filtro
regionale delle proposte private di PsiGo e i risultati dinamici di Arianna.
Il browser non accede a host esterni o API private direttamente e i limiti
di rete e robots.txt restano applicati anche alle richieste del browser. Il Lazio resta limitato alle scuole.
Il confronto per URL non stima la copertura complessiva: una pagina generica
dell'ente non conferma la presenza di un bando e un riferimento mancante è
un'indicazione di verifica, non un avviso automaticamente importato.
Il risultato è persistito in monitoring/competition-latest.json e rivalutato
rispetto al catalogo pubblicato nelle impostazioni di copertura.

I riferimenti esatti mancanti e osservati nelle ultime 48 ore possono inoltre
riordinare al massimo tre verifiche per fonte registrata: inPA solo se
il riferimento compare nel suo indice ufficiale; pagine di reclutamento
solo se l'URL appartiene alla rotta già configurata dell'ente e la lista
originale è stata raggiunta. La classificazione e la scadenza derivano
sempre dalla lettura originale; nessun avviso viene creato dal confronto.

## 0.6.13 — Catalogo responsive e recupero delle opportunità

Nuovo layout originale di PsicoAvvisi: ricerca in evidenza, territorio selezionabile con accessi rapidi, colonna dei filtri a sinistra su desktop e schede compatte. Su smartphone i filtri rimangono sopra i risultati; tema scuro, preferiti, candidatura e Telegram restano disponibili. Il service worker aggiorna la cache v48. L'impostazione funzionale riprende le convenzioni dei cataloghi professionali senza riprodurre l'interfaccia o i contenuti di un altro portale.

La ricerca nel catalogo riconosce le varianti scolastiche, DSA e le classi LM-51 in risposta a una ricerca per psicologia, senza dedurre il possesso di una specializzazione. Per il crawler, i riferimenti ufficiali mancanti o con documento/scadenza non verificati possono essere riprovati: quelli non più osservati nel confronto vengono conservati separatamente per sette giorni con data originale, fino a 160 riferimenti; massimo tre priorità per fonte registrata, con precedenza alle osservazioni concordanti e recenti. Nessun aumento del budget di richieste e nessuna promozione automatica a bando verificato. Il confronto giornaliero non conta questi riferimenti come nuove osservazioni. Nuovi test unitari verificano recupero, scadenza della coda, deduplicazione e filtri. La misura del recall effettivo richiede una nuova scansione e confronto con fonti ufficiali.
