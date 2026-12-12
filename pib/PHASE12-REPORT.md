# PsicoAvvisi, validazione di fase 12

Aggiornamento del 12 dicembre 2026. **Fase 12 chiusa con esito di accettazione negativo. Il rilascio 1.0.0 è respinto.** La produzione verificata via HTTP è la 0.6.1 con 98 avvisi, di cui 75 scolastici. Gli esiti delle verifiche precedenti restano riportati sotto come storico.

## Decisione conclusiva del 12 dicembre 2026

Il candidato `750672fbd9d1ddc500af40cbb3d1bc73d574718a` è l'ultimo valutato in modo indipendente. Il ricalcolo usa i tre file di predizioni archiviati, i riferimenti e il comparatore congelati. I digest delle predizioni, dei riferimenti usati e del codice confrontato coincidono con i riferimenti archiviati. Il riepilogo ricalcolato è identico byte per byte a quello originale. Il calcolo assegna lo stesso esito a tutte e tre le repliche (48 veri positivi, 8 falsi positivi, 42 veri negativi e 2 falsi negativi).

| Criterio | Esito dell'ultimo candidato valutato | Soglia |
| --- | ---: | ---: |
| Recall | 96% (48/50) | 98% |
| Precisione | 85,71% (48/56) | 95% |
| Scadenze esatte | 24/49 | 98% |
| Requisiti | ≤1/48, limite superiore | 95% |
| Compensi esatti | 8/44 | 95% |

La correzione sperimentale successiva (`83f98c43887df41380c7ac3547e569231ca08770`) ha superato 409 test Python, 29 test JavaScript e verifiche Chromium e WebKit. Il miglioramento con due allegati marcati come principali è misurato su quattro schede ricostruite e su PDF autentici. I risultati indipendenti in tabella appartengono al candidato precedente. [Regressioni](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48985887226) · [Confronto di acquisizione](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48985887271)

Il terzo campione è archiviato in quarantena privata con 100 PDF distinti, cinque revisioni testuali preliminari, zero ammissioni definitive e zero scoring. Famiglie, bilanciamento 50+50, riferimenti e denominatori devono essere verificati prima di qualsiasi valutazione. Le soglie restano quelle concordate. Il commit di produzione è `43041001e6e9e0504eec24015de3e5e23b018e42`. La correzione resta sul ramo sperimentale.

Le sezioni sulla prima validazione usano come riferimento storico la 0.6.0 al commit `a012c088a8795259079ee0f6915ef8a62b580a6b`, con 99 avvisi e 2.869 fonti diagnosticate. Il ramo `phase12-integration` deriva da quel commit e da `7b6a89fb8dd6726e2391919a7d06a00bc37bb1c5`.

## Stato delle fasi

| Fase | Stato |
| --- | --- |
| 1 MultiExtractor | Gate di sviluppo superato. OCR e acquisizione indipendente ancora da misurare. |
| 2 SmartDiscovery | Gate di sviluppo superato. Recupero degli allegati indipendente da misurare. |
| 3 AdaptiveCrawler | Gate di sviluppo superato. Copertura regionale da misurare su scansione ordinaria. |
| 4 SourceMemory | Gate di sviluppo superato. |
| 5 SmartValidator | Gate di sviluppo superato. Accuratezza dei campi indipendente in attesa. |
| 6 Corpus indipendente | Classi, metadati, campi e protocollo congelati prima di ogni scoring. 50 avvisi pertinenti, 50 documenti non pertinenti, 100 famiglie distinte. |
| 7 IA ibrida | Candidato Hybrid-1 congelato. Su CPU native distinte E5 resta variabile. Il profilo virtuale ha superato i controlli sintetici e le repliche sul testo del corpus. |
| 8 Benchmark indipendente | Confronto autentico eseguito sui quattro pin. Soglie mancate. Restano aperte le verifiche di acquisizione, OCR e collegamento degli atti. |
| 9 Risorse | Gate tecnico superato. Nessun risparmio dichiarato per l’intera regione. |
| 10 Restyling | Regressioni su Chromium e WebKit superate. |
| 11 Assistente candidature | Regressioni su Chromium e WebKit superate, inclusi profilo locale, cancellazione, tastiera e cache della shell. |
| 12 Validazione e pubblicazione | Rilascio bloccato dai risultati. Produzione 0.6.0. Le correzioni successive proseguono nel ramo sperimentale. |

## Risultati verificati

- Integrazione `9432a9defd5ad321bf4db544bda4d82bf02da0bc`. Catalogo, anagrafe scolastica, stato scansioni e dati supervisionati coincidono byte per byte con la produzione. Il ramo propone una sola pianificazione alle 08:13 Europe/Rome. Il job di pubblicazione è riservato a main.
- [Collaudo browser e regressioni](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48867298103): Chromium e WebKit verdi, 358 Python e 28 JavaScript, ricerca su 99 avvisi, nessuna richiesta esterna, POST o errore JavaScript nei test. Verifica di navigazione con tastiera, etichetta del profilo e cache della shell. I browser sono emulati, senza dispositivi fisici, import effettivo di calendari o consegna Telegram.
- [E5 e confronto sintetico](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48867298119): replay nativo e replica seriale su Intel Xeon 6975P-C verdi, replica seriale su AMD EPYC 9V74 bloccata. Su AMD i margini di due sentinelle sono 0,0309 e 0,0541, contro 0,0290 e 0,0492. Lo scostamento è riprodotto localmente su AMD EPYC 9V45. Tre repliche native sullo stesso host producono per tutti e quattro i pin 2 TP, 1 FN, 0 FP, 3 TN, precisione 100%, recall 66,7% e F1 80% sui sei esempi sintetici. Nessuna stima indipendente da questi risultati.
- Fonti scolastiche. Sulle 12 correzioni già introdotte nel ramo, il crawler ha letto 11 home page e 8 pagine ufficiali di albo in 31 richieste, di cui 12 robots.txt, in 20,5 secondi. Una home è rimasta inaccessibile per timeout di robots.txt. Si tratta di acquisizione mirata di ingressi, senza prova di raggiungibilità di tutti i portali delegati o dei singoli allegati. L’ultima scansione regionale pubblica ha contato 19 fonti OK, 764 parziali, 904 con errori, 1.182 senza sito, 9.891 richieste e 867,3 secondi.
- Corpus privato. Verifiche assistite sui 100 originali selezionati, hash del documento e del testo, metadati autentici per replay cieco, nessuna sovrapposizione rilevata con lo sviluppo indicizzato e nessun confronto aperto con i classificatori. I documenti e le annotazioni sono conservati nel repository privato. Il manifesto di classificazione non sostituisce le annotazioni con evidenze dei campi.

## Criteri del benchmark

Precisione e recall su 100 documenti. Un bando pertinente non confermato, compresi i soli suggerimenti di revisione, conta come falso negativo. Per i campi presenti il denominatore è il numero di documenti con interpretazione determinata e pertinente. Il gruppo di valori deve risultare interamente corretto, con profilo, qualificatori e destinatari. Campi mancanti o aggiuntivi rendono il documento inesatto per quel campo. Ambiguità, assenza e inapplicabilità hanno conteggi distinti e le asserzioni spurie sono misurate separatamente. Una metrica senza casi applicabili resta indefinita. Il target è almeno 98% recall, 95% precisione, 98% scadenze, 95% requisiti e 95% compensi. Precisione e prevalenza nella scansione ordinaria richiedono un’analisi distinta dal campione bilanciato.

Le condizioni professionali comprendono titoli, abilitazione, albo, specializzazione, esperienza e vincoli professionali. Le alternative si registrano con la loro logica, conservando la distinzione tra obbligatorio, preferenziale e titolo a punteggio. I compensi dichiarati, i massimali, la base lorda/onnicomprensiva e le eventuali stime si distinguono. Note di servizio, atti di esito, scadenze dei beneficiari e rinvii a procedure future richiedono l’annotazione dell’atto effettivo. Il replay del documento principale e il replay testuale non misurano il recupero dei portali, degli allegati o le modifiche a più atti. Fino al congelamento delle annotazioni e alla verifica del protocollo il driver deve bloccare ogni scoring privato.

## Riferimenti delle fasi precedenti

[Ottimizzazione delle risorse](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48826425825) · [Restyling](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48828401269) · [Assistente candidature](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48830583817).

## Passaggi preliminari dell’11 dicembre

- [E5 con CPU virtuale fissa](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48870421829). Entrambi i job verdi, su host Intel Xeon 6975P-C e AMD EPYC 7763. Il profilo QEMU Haswell-v4, a pacchetto e binario verificati per SHA-256, ha riprodotto il digest dei vettori e tutti i margini delle sei sentinelle nelle tre inferenze per job. Due repliche locali su AMD hanno prodotto gli stessi risultati. La riproducibilità vale per questa prova sintetica nel profilo emulato. La variabilità del profilo nativo rimane documentata e l’equivalenza fra i profili non è stabilita.
- [Replay dopo il consolidamento dell’adapter](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48869691269). Replay nativo del candidato verde. Entrambe le repliche seriali senza emulazione sono state bloccate dalle sentinelle. Il comparatore adesso rappresenta compensi massimi senza inventare un minimo, basi lorde distinte e titoli a punteggio. Suite locale 358 Python e 28 JavaScript superata.
- Bozza privata dei campi. Tipologia annotata per 100 documenti. Nei 50 avvisi pertinenti, 48 scadenze determinabili, una assente e una ambigua. Compenso numerico documentato in 42 e assente in 8. Le annotazioni sono ancora da controllare e completare per requisiti, accesso e durata, inclusi profili multipli e atti collegati. Il preflight verifica il manifesto di classe e si ferma correttamente in assenza del file congelato dei campi. Nessuno scoring indipendente.

## Benchmark indipendente del 12 dicembre 2026

Il preflight ha verificato gli hash di 71 PDF e 29 HTML, i relativi testi, la separazione dallo sviluppo indicizzato e 100 famiglie distinte. Il manifesto dei campi e i denominatori sono stati congelati sul branch privato in `b012ecb90ddbebb9f0c2c477b813c90eaff5b6f2` prima dell’accesso dei motori ai documenti. Le tre configurazioni storiche sono quelle del protocollo. Il candidato indipendente è `ef11066e7f9d7fd9a284e9cd0afb9f43033cd2b1`. I commit di sviluppo successivi richiederanno un nuovo holdout.

### Classificazione nelle tre repliche native

| Input | Configurazione | VP | FP | FN | VN | Precisione | Recall | F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Testo comune | 0.5.15 | 47 | 5 | 3 | 45 | 90,38% | 94% | 92,16% |
| Testo comune | 0.6.0 | 47 | 4 | 3 | 46 | 92,16% | 94% | 93,07% |
| Testo comune | Hybrid-1 | 47 | 4 | 3 | 46 | 92,16% | 94% | 93,07% |
| Testo comune | Integrato | 47 | 4 | 3 | 46 | 92,16% | 94% | 93,07% |
| Originali | 0.5.15 | 46 | 5 | 4 | 45 | 90,20% | 92% | 91,09% |
| Originali | 0.6.0 | 46 | 4 | 4 | 46 | 92% | 92% | 92% |
| Originali | Hybrid-1 | 46 | 4 | 4 | 46 | 92% | 92% | 92% |
| Originali | Integrato | 46 | 4 | 4 | 46 | 92% | 92% | 92% |

Nessuna variazione di catalogo o revisione fra le repliche native sullo stesso host AMD EPYC 9V45. Ogni versione ha fatto una sola inferenza semantica per replica nel percorso effettivamente seguito dal suo scanner. Il confronto non dimostra un vantaggio di Hybrid-1 rispetto a 0.6.0. Nell’implementazione esaminata le valutazioni semantiche concorrono a segnalazioni di revisione dopo i controlli deterministici, senza scegliere autonomamente cosa escludere. La durata cumulata delle repliche native è stata 44,9 s sul testo e 153,7 s sugli originali, esclusi il preflight e il salvataggio del report.

### Estrazione del candidato integrato

| Campo | Testo comune | Originali | Soglia |
| --- | ---: | ---: | ---: |
| Scadenza completa | 19/48 | 20/48 | 98% |
| Requisiti strutturati | 0/48 | 0/48 | 95% |
| Compenso completo | 2/42 | 2/42 | 95% |
| Accesso per profilo | 1/51 | 1/51 | — |
| Durata completa | 1/48 | 1/48 | — |
| Tipo di atto e riferimento | 46/100 | 46/100 | — |

Ogni valore indica l’esattezza dell’insieme strutturato, comprensivo di profilo e qualificatori. Il comparatore usa il testo normalizzato per il confronto dei requisiti e l’adapter conservativo può lasciare non mappate evidenze reali. Lo 0/48 riguarda la ricostruzione dell’insieme strutturato completo. Non misura la sola presenza di parole o passaggi pertinenti nel documento. Il comparatore è rimasto identico per tutte le versioni e tutti i risultati.

Negli originali il candidato ha richiesto il dettaglio di 68 atti su 100 e restituito testo leggibile per 52 dei 71 PDF e 14 dei 29 HTML. Una invocazione OCR verificata con Tesseract 5.5.0, dati italiani disponibili e Poppler 25.03.0. I documenti non richiesti sono inclusi nei denominatori. Questi conteggi non sono una misura di correttezza dell’OCR. Il replay offline non forniva allegati o atti collegati. Le relative verifiche di recupero, collegamento, aggiornamento del catalogo e sostituzione del bando restano aperte. Negli atti di modifica non c’è un tipo con riferimento completamente corretto nella replica sugli originali. Nel sottoinsieme dei sei avvisi con profili distinti non è stato ricostruito integralmente alcun insieme di requisiti.

### Copertura, sviluppo e verifiche

- Cinque gruppi scolastici prima privi di URL sono stati associati a siti istituzionali verificati, con quattro albi raggiunti e inseriti tra gli ingressi. Il confronto sulla stessa anagrafe e sugli stessi identificativi mantiene 2.864 sorgenti configurate e riduce i gruppi senza sito da 1.181 a 1.176. Questo è un confronto della configurazione, distinto dai 2.869 record di diagnostica della scansione pubblica. Il probe mirato sui sei URL candidati ha contato 24 richieste e 21,41 s. Il sesto URL era un percorso non valido per un istituto già corretto. I portali delegati per cui robots.txt non era verificabile o vietava l’accesso sono stati esclusi dal probe, senza rimuovere le fonti scolastiche. La pagina bandi del Dipartimento di Psicologia dell’Università Vanvitelli è stata identificata ma robots.txt non era disponibile al crawler. La fonte resta da verificare.
- La correzione dei siti è in `4895c69dc74d3f4aae3ea67abe5d9e5fc8e1a3ed`. Verificati 358 test Python, 28 JavaScript, parità con il catalogo esistente e Chromium/WebKit. [GitHub Actions](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48898752566).
- Il successivo sviluppo `8abf5d561edc181d804be1fa7a1554c728cb5ae3` espone nella candidatura i titoli a punteggio documentati di SmartValidator, vincolati al profilo corrente. Il codice separa la clausola di esperienza con punteggio esplicito dall’esperienza generica. Verificate le regressioni locali e i cinque estratti storici di sviluppo. Dei quattro PDF originali di sviluppo controllati, due sono stati letti con esiti invariati nel confronto dei campi scelti e due erano esclusi da robots.txt. La correzione richiede una nuova validazione indipendente prima di trarne conclusioni di accuratezza. I primi cinque originali di riserva, disgiunti per hash e famiglia dal primo benchmark, sono registrati nel ramo privato per completare il nuovo campione.
- La produzione effettiva risponde con 0.6.0, 99 avvisi e lo stesso SHA-256 già osservato sul catalogo pubblico. Nessun aggiornamento di main, rilascio, invio Telegram o scansione regionale avviata durante questa valutazione. Non ci sono prove su smartphone fisico o consegna di notifiche. Le verifiche browser sono avvenute in emulazione Chromium e WebKit.

| Priorità scolastica nella scansione pubblica | Gruppi | OK | Parziali | Errore | Senza sito |
| --- | ---: | ---: | ---: | ---: | ---: |
| Istituti comprensivi | 473 | 0 | 252 | 208 | 13 |
| Secondarie di primo grado | 578 | 1 | 250 | 295 | 32 |
| Licei e altri istituti secondari di secondo grado | 732 | 3 | 251 | 239 | 239 |
| Totale dopo deduplicazione | 1.406 | 4 | 544 | 587 | 271 |

Il raggruppamento usa le tipologie dei plessi nell’anagrafe MIM e riunisce gli identificativi della fonte manuale e del relativo gruppo scolastico. Le tre righe possono condividere gruppi. Fra le altre fonti pubbliche, Sanità 10 parziali e 5 con errori, Enti pubblici 3 OK, 17 parziali e 1 con errore, Ordine professionale 1 parziale. Le correzioni sperimentali non forniscono ancora una nuova misura della copertura regionale.

### Regressioni dopo la correzione dei titoli

- [GitHub Actions 48899668210](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48899668210). Sul commit `8abf5d561edc181d804be1fa7a1554c728cb5ae3` 359 test Python e 29 JavaScript passati. Chromium e WebKit verdi con i titoli a punteggio, cache PWA v36, parità con il catalogo originale e nessuna richiesta esterna o POST osservati.
- [GitHub Actions 48901049234](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48901049234). Chromium e WebKit hanno verificato l’attivazione della cache v36, la rimozione della cache precedente v35 e la conservazione di un’altra cache del browser. Verifica eseguita con la cache precedente simulata. Registrate 359 regressioni Python e 29 JavaScript passate.
- Cinque nuovi originali ufficiali, quattro HTML e un PDF, si aggiungono ai cinque originali isolati dall’archivio precedente. La nuova riserva contiene dieci candidati acquisiti, cinque pertinenti e cinque non pertinenti in via provvisoria, senza ammissioni o scoring. Tre documenti sono rimasti indisponibili durante i tentativi circoscritti.

### Riproducibilità E5

- [Sentinelle E5 su Intel e AMD](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48870421829). Tre inferenze per host con CPU virtuale Haswell-v4, stesso digest di riferimento. [Replay sintetico completo](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48896361446). Due job verdi sullo stesso modello di CPU Intel, digest delle predizioni uguali per ogni configurazione. Il guard controlla il digest del binario QEMU e le sentinelle prima dell’avvio.
- [Riproduzione della divergenza nativa](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48896361501). Replay nativo verde, una replica seriale verde e una replica seriale su AMD EPYC 9V74 bloccata dal controllo con due margini differenti. Il blocco è conservato.
- Sul corpus autentico, 12 processi QEMU sul testo comune, tre per versione, 582,4 s cumulati. Gli esiti di conferma e revisione sono identici fra le repliche virtuali e rispetto a quelle native sullo stesso host AMD. Il tracciato semantico differisce fra i due profili per una delle 100 unità in ciascuna configurazione. L’equivalenza numerica al motore nativo e la riproducibilità dell’intero corpus su CPU fisiche distinte rimangono da dimostrare.

### Diagnostica degli stati basata su scadenze assolute

Prova separata, successiva al benchmark congelato. Per i 36 avvisi con una scadenza assoluta comune a tutti i candidati, alla data di riferimento 34 risultano scaduti e due aperti. Il candidato ha attribuito lo stato corretto a 20 scaduti e a un aperto. Quindici sono rimasti senza uno stato risolto, con zero scambi tra aperto e scaduto nel sottoinsieme. I risultati coincidono in tre repliche. Il controllo esegue la funzione di stato sul risultato del singolo avviso a partire dal documento originale, senza fusione con il catalogo o aggiornamenti procedurali provenienti da altri atti.

### Replay portabile dei documenti originali

Le ultime 12 repliche QEMU sono terminate, tre per configurazione. Su AMD EPYC 9V45 classificazione, campi esatti, letture e OCR hanno gli stessi conteggi del profilo nativo su tutte e quattro le configurazioni. In ciascuna configurazione il tracciato semantico differisce fra i profili per una sola unità. Le predizioni complete sono identiche tra le tre repliche virtuali sugli originali dello stesso host. Durata cumulata 1.183,2 s. I quattro gruppi di esecuzione hanno prodotto in tutto 48 replay dei 100 documenti. Le soglie restano mancate anche nel profilo virtuale. Il benchmark privato è stato eseguito nell’ambiente isolato e i risultati sono conservati nel repository privato. GitHub Actions pubbliche hanno eseguito solo i test sintetici e le regressioni autorizzate.



## 12 dicembre — acquisizione generica, requisiti, scadenze e classificazione

Base `12bff7166ebca61f105e856da21f3a7488eabc52`. Sviluppo dopo la seconda decisione negativa, senza uso di predizioni o originali dei due benchmark per calibrazione.

- `22aa04fdca275fa95e0afd309540c704b36ec14a`, [Actions 48957761384](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48957761384), 376 Python, 29 JS, Chromium e WebKit verdi. Per gli ingressi generici il recupero dei wrapper pubblici usa il medesimo controllo robots e riserva documenti, massimo due nuovi tentativi in aggiunta alle due richieste dirette esplorative già ammesse. Fixture end-to-end con scheda→wrapper→PDF (0→1 avviso nella fattispecie prima non gestita). Totali monetari: qualificazione esplicita, importi massimi separati, totale dichiarato nella stessa clausola della tariffa. Confronto locale isolato delle regole totali/annuali su 15 PDF autentici di sviluppo: 1→2 importi dichiarati, recuperati 700 EUR onnicomprensivi, preservato 3331,27 EUR con base non specificata. Nessuna nuova estrazione negli altri 13. Non è un confronto del campo compenso completo né del crawler. Primo commit 042590c aveva un errore di serializzazione della patch, corretto prima dell'esecuzione conclusiva; run 48957731203 cancellato.
- `6c141f978b71e4fb5d44637721b47cb60f435c21`, [Actions 48958056924](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48958056924), 378 Python, 29 JS, entrambi i browser verdi. Estrazione con ancoraggi distinti per profilo, sezione obbligatoria e singola clausola: laurea, anzianità Albo, regolarità professionale, partita IVA. Verifica locale isolata sui 15 PDF integrali: 5 bandi scolastici dello stesso schema 0→4 clausole ciascuno, 20 clausole complessive; gli altri 10 non attivano il nuovo ramo. Non copre tutti i requisiti generali o tutti i tipi di bando; non è accuratezza indipendente. I test sintetici verificano anche l'adapter e il rifiuto della proiezione su profili differenti.
- `e62efbe0bfaae70b1af2434a927b57561888dca9`: termini relativi ancorati al portale esplicitamente citato, non alla generica data di pubblicazione ospedaliera; settore passato alla verifica. Proiezione della clausola relativa senza data assoluta non verificata, conservando l'eventuale clausola festiva. Sul PDF autentico di sviluppo Bando.pdf (SHA verificato), p.2, riscontro di 30 giorni dopo pubblicazione InPA, ore 23:59, slittamento festivo. Nessuna data assoluta dedotta dalla sola pubblicazione BURC. Run 48958329864 cancellato da run successivo; regressioni comprese nell'esecuzione finale.
- `c34a9754d9da4315ccf0f1771a2f60650da6c618`, [Actions 48958455106](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48958455106): log Chromium 382/382 Python, 29/29 JS, nessun errore pagina, Chromium e WebKit success. Guard form: intestazione esplicita di facsimile o modello, dichiarazione in prima persona e campi vuoti; distingue domanda autonoma da allegato nel bando integrale. Prova locale isolata su 16 PDF integrali di sviluppo: nessun documento integrale attiva il nuovo guard; pp.11–18 del bando ospedaliero, considerate separatamente come modulo, lo attivano. Non equivale a 16 classificazioni corrette. Nuovi test mirati verdi; parità con archivio storico, ricerca, PWA e privacy verificati.
- Repository privato: `val3/intake-quarantine.json`, commit 8c7d34e54ed9832131297039b25b6ad246dde2c8, checkpoint 04b545580bd62f07ba9848696668ef0a9618a0f0. Audit solo metadati dei 142 intake: 116 esclusi per hash, 26 residui in quarantena; zero ammissioni, non certificati per famiglia, nessuna nuova acquisizione e nessuno scoring. Minimo teorico ulteriori 74 originali, da aumentare dopo revisioni/esclusioni. Non ripetere i due holdout consumati. Soglie immutate.

Nessuna nuova misura indipendente, nessuna prova autentica del percorso wrapper end-to-end o dell'aggiornamento regionale. Restano aperti: precisione e recall reali, copertura e catene di allegati/atti, requisiti completi e compensi multiprofilo, esattezza scadenze, terzo campione integrale 50+50. Nessun LLM introdotto, non è ancora dimostrato un beneficio che ne giustifichi l'uso. Non è possibile certificare chiusa la fase 12. Main verificato `e57883453e8b19f3102f22db91f4b17adf57feb5`, nessuna scrittura di produzione, scansione regionale o notifica avviata. Nessuna API a pagamento; quota gratuita residua di Actions private non verificabile, nessun workflow privato avviato.


## 12 dicembre — copertura e coda inPA, verifica successiva

Base effettiva `ed0993eda0be5b38df80dab882c1ed7cdbbdd8fb`, main `e57883453e8b19f3102f22db91f4b17adf57feb5`. Letto il catalogo effettivo della scansione 2026-12-12T00:25:45Z: 99 record, 55 scaduti, 29 scadenza da verificare, 8 documento da acquisire, 6 in altri stati da verificare e 1 scadenza rilevata. Due date registrate non precedenti al 12 dicembre, non due aperture certificate. I 2.869 record diagnostici correnti sono 18 OK, 765 parziali, 904 errore, 1.182 senza sito (la rilevazione storica precedente era 19/764/904/1.182). 9.955 richieste regionali storiche; 553 segnalazioni di limite e 100 acquisizioni illeggibili; nessun intervento del modello semantico. inPA: 1.634 URL, 48 dettagli letti, 1.444 pendenti, 0 corrispondenze, 50 richieste nella scansione registrata.

- `4e8878c036e2015930e79bf1f8d1e3917a5f6bee` e `890bf26be1fc5ba9f9356f270c542c6a4fe70c6e`: recupero bounded dei titoli esatti Bando/Avviso con allegato principale esplicitamente associato alla riga. Non combinare prove da allegati diversi; richiedere indizione, candidatura professionale e pertinenza nel documento. Non alterato il percorso Avviso pubblico. Mantiene 3 slot generici; contatori per candidati in coda, eccedenza e principale mancante. [Actions 48961719958](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48961719958): log Chromium 383/383 Python, 29/29 JS, nuovo test verde; WebKit e Chromium success, parità del catalogo e privacy.
- `d737f10726dc20cfb254f39b2bd757d2b401ea97`, [Actions 48961930857](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48961930857): 4 pagine ufficiali e 4 allegati leggibili con SHA-256 già fissati nel registro sviluppo (2 scuole, 2 sanità), 11 richieste totali, zero errori di rete. Replay offline identico per due checkout, riga ricostruita con titolo Bando: pagine 4→4, dettagli 0→4, documenti 0→4, classificazione 0→2, catalogo di prova dopo dedup/retention 0→2. Due documenti ancora non classificati; nessuna perdita nei quattro casi. Non è verifica di vero albo con titolo Bando, né misura regionale o dei campi esatti; non presentare come quattro nuovi avvisi aperti. Nessun testo originale o predizione individuale pubblicati.
- `fcdad20e001639cfce07bc0f2d43ac1d83d5179b`, [Actions 48962139815](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48962139815): raddoppio dello slice inPA 48→96, cap di richieste per la sola fonte 60→110; altri cap invariati, stessa scansione mattutina, nessun worker aggiuntivo. Interrompe il lotto su HTTP 429/503, retry-after della memoria o esaurimento budget; conserva i pendenti. Fixture offline da 100 schede: 48→96 letture, 52→4 pendenti, rifiuto HTTP 429 al quarto tentativo interrompe con 97 pendenti. Verificati 384/384 Python, 29/29 JS, Chromium e WebKit success. Non misurato l'aumento effettivo delle opportunità, latenza regionale o pressione reale su inPA; limite di richieste aggiuntive teorico 50 per fonte, nessuna nuova scansione reale.

Report aggregato `pib/result-phase12-coverage-2026-12-12.json`. Restano aperti: diagnosi dei due documenti non classificati su sviluppo, recupero sistematico dei siti scolastici, allegati e atti, scadenze/requisiti/compensi esatti, beneficio IA locale (nessun nuovo LLM), e terzo holdout. La seconda validazione aveva recall 96%, precisione 85,71%, scadenze 24/49, compensi 8/44, limite superiore requisiti 1/48. Non sono misure confrontabili come progresso su campioni diversi. Ramo privato verificato immutato `6b2708f091650c16f2eb7631ee5ce25be9fefdc4`: 26 candidati quarantena, 0 ammessi, minimo teorico 74 originali ulteriori, nessun nuovo scoring. Nessuna pubblicazione, nessuna notifica, nessuna scansione regionale effettiva avviata, nessuna scrittura main e nessun dato holdout utilizzato per sviluppo. Fase 12 aperta: mantenere soglie e chiedere approvazione esplicita solo dopo superamento dei gate; non dichiarare completamento.


## 12 dicembre — indizione, fonti scolastiche e integrità del terzo archivio

Base `203d879f792d59e49f30ed07c74c205dcd45e969`. Diagnostica `3fb656a6b8d144a9dbd0f94ffb1a0ddab7ed50cc`, [Actions 48969448366](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48969448366): quattro originali sviluppo con SHA già verificati, 11 richieste, 2/4 classificati; i due mancanti hanno entrambi candidatura, pertinenza e reclutamento, nessuno formula di indizione riconosciuta, nessun guard modulo/interno attivo.

- `4c08db481cef40622d7f2008f6d97e732f14d154`: formula operativa rende noto + articolo + avvio procedura, intestazioni sanitarie con candidatura effettiva, guard esiti/revoche. [Replay autentico 48969650320](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48969650320): 2→3/4 catalogo di prova, tutti e quattro originali verificati, 11 richieste, nessuna perdita nei casi. Righe di albo ricostruite; non misura copertura reale, campi esatti o apertura attuale.
- Due siti recuperati mediante riscontro del codice istituzionale nelle home: NAIC8JA00B Quarto (https://www.ic1capoluogodonmilani.edu.it/), NAIC8HZ008 Napoli (https://www.scuolapoerioriviera.edu.it/). Conservati ID e precedenza futura dell'anagrafe. Probe stesso run: 2/2 home, 2/2 link albo, 1/2 albo raggiunto; un controllo robots non verificabile, non aggirato. 6 richieste. Configurazione sperimentale 2.864 fonti, senza URL 1.176→1.174 (non confrontare direttamente con diagnostica pubblica 2.869). Nell'anagrafe grezza 1.182 gruppi senza sito: 1.165 paritarie, 17 statali; fra paritarie senza sito 19 voci con secondaria I grado e 238 con II grado, non sommare come gruppi disgiunti senza ulteriore audit. Altri siti con codici obsoleti o non raggiungibili non aggiunti.
- CI intermedia 48969448383: Chromium 384 Python/29 JS verde, WebKit fallito prima dei test per HTTP 403 del feed Microsoft apt; escluso solo il feed non necessario ai browser. CI 48969650315: nuovo test sanitario fallito perché il profilo esplicito nell'intestazione non era riconosciuto come prova professionale. Corretto senza rimuovere i guard: `57c58567762eefbaadbf63722576375fc022aaea`. [Replay finale 48969818899](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48969818899): 3→3/4, 4 originali verificati, 11 richieste, un caso residuo ancora senza formula riconosciuta. [Regressione finale 48969818932](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48969818932): 386/386 Python, 29/29 JS, Chromium e WebKit success. Non ripetuto probe scuole; nessuna scansione regionale.
- Audit aggiuntivo SOLO metadati/Git tree privato al commit `6b2708f091650c16f2eb7631ee5ce25be9fefdc4`: oltre alla quarantena iniziale già documentata, esiste manifest di archivio per 109 documenti, stato incomplete_until_verified; presenti 15/80 parti attese, report preesistente 25 coppie verificate nel prefisso. Non sono 109 originali conservati né ammissioni indipendenti; nessuna nuova verifica dei byte in questa sessione, nessuna lettura delle predizioni, nessuno scoring, nessuna scrittura privata. Ripristinare/integralmente verificare l'archivio e completare audit famiglie/annotazioni prima del freeze 50+50. Non riutilizzare i due holdout consumati.

Report aggregato `pib/result-phase12-coverage-followup-2026-12-12.json`. Main confermato `e57883453e8b19f3102f22db91f4b17adf57feb5`. Nessun rilascio, invio Telegram, API a pagamento o scansione regionale aggiuntiva. Fase 12 aperta: un caso residuo nello sviluppo, copertura e campi strutturati da consolidare, terzo holdout da completare e soglie invariate. Nessuna approvazione di pubblicazione richiesta in questa sessione.


## 12 dicembre — integrazione graduatoria BURC scuole

PDF utente di 7 pagine, SHA-256 `4c3cbd19bde42f3973f913501287d7936855a23dd94a1e80487cc2a8cf3b4250`: 453 riferimenti distinti (NA 275, SA 76, CE 70, AV 19, BN 13). La graduatoria non specifica il programma o l'attualità degli affidamenti; conservati solo denominazioni e codici, non ID istanze e punteggi. `school_burc_references.json` mantiene l'elenco completo, con rinvii documentati ai codici successori (provvedimenti UAT Napoli 2025/26 e 2026/27), anche nei casi di scorporo, e correzione NAI14300X→NAIS14300X. Commit `c0766718927d725d583f65ae4ae06a5eb04d335c` e `849428cdbb76975bd950b765f7bfe02750a0fed3`. Applicazione conservativa in `regional.py`: match esatto, alias documentato, URL con evidenza istituzionale; niente associazioni arbitrarie fra gruppi multipli. Audit offline: 409 codici diretti, di cui 200 in più gruppi; 25 riferimenti con alias documentati, 238 collegati (234 con URL configurato), 215 non collegati. Le categorie sono sovrapposte, non sommabili. Conservati gli ID preesistenti; 8 URL aggiunti senza duplicati esatti: 2.864→2.872 fonti configurate totali, non tutte operative. Riferimenti restanti da riconciliare: non eliminati. Segnalata anomalia del registro MIM con domini condivisi da istituti distinti; non attribuire automaticamente un sito a più enti. [Audit 48971150422](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48971150422): 16 test istituzionali verdi, probe mirato 24 richieste, 7/8 home, 7/8 link albo, 3/8 albi HTML raggiunti (Ruggero II, Ferraris, Della Porta); un robots denied, un HTTP 403, tre robots unavailable, non aggirati. Solo 1/8 codici visibile nel testo estratto della home; identità documentata separatamente, non prova dell'effettiva lettura dei bandi. [Regressione 48971150410](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48971150410): 389 Python, 29 JS, Chromium e WebKit success. Report `pib/result-phase12-burc-schools-2026-12-12.json`. Main invariato `e57883453e8b19f3102f22db91f4b17adf57feb5`, nessuna scansione regionale aggiuntiva o pubblicazione, nessuna nuova validazione indipendente. Fase 12 aperta.


## 12 dicembre — riconciliazione avanzata del registro BURC mediante Indice PA

Base `aec23ba1a1b615ec48620318d40881d2cea92f56`. [Audit IPA 48971597435](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48971597435), commit `992a176ec0ef9591e974400e4f98e6d89b6e7113`: una acquisizione del dataset ufficiale, 200 codici target correnti, 185 URL HTTPS esatti non .gov.it, 142 coincidenti con gruppi MIM, 41 non presenti nei gruppi corrispondenti e due conflitti con altri gruppi. Snapshot con provenienza nel registro BURC; non equivale a verifica di accesso del crawler.

- `ee36f95e26e9a95706a0dcd0c72fbeb54c12b78c`: risoluzione tramite codice corrente e URL IPA, precedenza a siti documentati e fonti già esistenti, nuovi domini solo per record istituzionale corrente univoco senza collisione host, esclusione URL profondi come nuovi siti e domini obsoleti .gov.it. Mappa IPA conservata durante il normale refresh settimanale; mappa futura prevale sullo snapshot. Nessun recupero automatico per nome simile. [Audit 48971914981](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48971914981): 182 codici IPA integrati, 183 riferimenti grezzi interessati (categorie sovrapposte), 238→420 collegati, 416 con URL, 33 non collegati; 2.872→2.910 fonti configurate (+38). Probe dei 38 URL aggiunti: 30 home/link albo, 18 albi raggiunti, 16 robots unavailable e 4 robots denied, 97 richieste. [Regressione 48971914953](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48971914953): 394 Python, 29 JS, entrambi browser verdi.
- `241cbfba5737f390a8272d1153c315f37ab27d1f`: altri 12 riferimenti riconciliati mediante siti istituzionali e record MIM/OpenCUP, tra cui Mondragone 3, Dante Alighieri Bellona, Mattia De Mare, Cimarosa, Massimo Troisi, Don Milani-Pestalozzi, Mascolo-De Curtis, Enrico De Nicola, Montalcini Afragola, Autonomia 82, Centola, Campagna Capoluogo. 10 alias aggiunti; conservato ciascun codice originario. Il workflow audit precedente non è comparso per quel commit; creato workflow separato `2869a90c3f863309833f62506f6543643da97bed`. [Audit finale 48972352122](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48972352122): 432/453 collegati, 428 con URL configurato, 21 non collegati, 35 alias documentati, 2.916 fonti configurate (+6 dopo IPA). Probe dei 12 siti riconciliati (comprende fonti preesistenti): 11 home/link albo, 8 albi HTML, 2 robots unavailable, 1 robots denied, 1 HTTP 403; 34 richieste. [Regressione 48972261663](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48972261663): 395/395 Python, 29/29 JS, Chromium e WebKit success.

Bilancio turno: +194 riferimenti collegati, +44 fonti configurate; dall'import PDF +52 fonti totali (2.864→2.916), non 52 albi operativi. 26/50 albi raggiunti nei due probe del turno, inclusi siti già configurati; nessuna lettura di bandi o prova di recall regionale. Residui 21 codici elencati nel report `pib/result-phase12-burc-ipa-2026-12-12.json`, quattro collegati senza URL. Nessuna forzatura robots, nessuna scansione regionale aggiuntiva, nessuna modifica a catalogo, corpus indipendente o main (`e57883453e8b19f3102f22db91f4b17adf57feb5`); gate fase 12 ancora aperto. Non presentare associazioni anagrafiche come esiti del benchmark indipendente o avvisi aperti.


## 12 dicembre — rilascio pubblico incrementale 0.6.1 autorizzato

L'utente ha autorizzato integrazione degli apprendimenti BURC/IPA nel motore AI e nella revisione ufficiale del sito. Release branch `release-0.6.1` costruito da main `e57883453e8b19f3102f22db91f4b17adf57feb5`, selezionando i moduli runtime e test documentali dal checkpoint `8b95153ee79c9cc0dbc9751c00cf8aeed1f44109`. Non sovrascritti archivio, stato portali, anagrafe o corpus supervisionato in preparazione. Candidato `d2b5dbf7590a13570c628670707daa95eeba3638`: generic queue delle fonti riconciliate nei tre slot già esistenti, revisione NB/E5 senza autorità di catalogo, blocco esiti e moduli, fallback locale; nessun riaddestramento dei pesi, corpus supervisionato invariato. E5 effettivo non caricato nel deploy publish_only, da verificare al normale run; non attribuire benefici di accuratezza misurati al modello. UI v37, copertura e directory ricercabile, distinzione URL configurato/scansione osservata, aggiornamento cache, mantenimento app candidature. [Gate 48973871507](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48973871507): 325/325 test Python di rilascio (subset dei test sperimentali), 29/29 JS, Chromium/WebKit, confronto byte archivio e verifica browser copertura su 320/1280 px. Primo tentativo 48973712872 aveva rilevato mancato routing generico delle fonti riconciliate; corretto e rieseguito. Main promosso dopo esito positivo. [Deploy 48974055546](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48974055546) success e conferma esplicita GitHub Pages; commit metadati main `5594e93b6163fea689a538a60b1ae364bb98a5cb`, versione 0.6.1, 99 avvisi conservati, last_scan 2026-12-12T00:25:45.018782+00:00; skip scansione e rilettura. Copertura generata 2.916 fonti configurate totali, 1.742 con URL, 432/453 riferimenti associati, 428 con URL, 21 irrisolti. La consultazione HTTP indipendente mediante web tool non è riuscita; conferma pubblicazione da Actions. Frequenza prevista 08:13 Europe/Rome una volta al giorno; rimosso secondo cron di ripiego, nessuna scansione aggiuntiva. Nessun nuovo benchmark indipendente o addestramento sul holdout. Gate fase 12 resta aperto: questo è un rilascio incrementale, non certificazione 1.0.0. Report `pib/result-release-061-2026-12-12.json`.


### Verifica della correzione dei massimali orari (12 dicembre 2026)
- Correzione `a9aeabb15be59cd4401011d9d9593e690d55477f`, harness corretto `c83459d9101272d7075fe0afdcb3a239989252da`. Baseline `084b8e5388a8ebc06a044efadb26615b4b40d4fe`.
- Primo [run 48991913123](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48991913123) fallito per selezione non univoca di estratti con la medesima sezione, senza scoring e regressioni. Corretto selettore del materiale già revisionato.
- [Run 48992025578](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48992025578) concluso success, log job 150688546200: cinque estratti autentici di sviluppo, corrispondenza esatta dell'insieme importo/tipologia oraria 4/5→5/5, un miglioramento, zero regressioni. Non è accuratezza dell'intero campo compenso.
- Replay mirato sui riferimenti agli stessi cinque originali: 3 PDF leggibili, 1 non PDF leggibile, 1 robots non disponibile, 11 richieste. Stesso testo acquisito per i due motori, corrispondenza importo/tipo 3/3→3/3, output di 2 documenti modificati; nessun aumento misurato su PDF integrali e nessuna attestazione di identità con copie storiche. Non superare restrizioni di accesso.
- 412 test Python e 29 JS superati. Browser non rieseguiti in questo run; nessuna modifica UI. Main verificato `43041001e6e9e0504eec24015de3e5e23b018e42`, nessuna nuova scansione regionale, pubblicazione o invio notifiche. Nessuna lettura dei documenti o delle predizioni dei benchmark indipendenti; consultato solo checkpoint privato.
- La fase 12 resta chiusa con esito di accettazione negativo; 1.0.0 non autorizzata. La correzione successiva non cambia i risultati indipendenti. Priorità successive: generalizzazione dei requisiti con obbligatorietà e scope di profilo, recupero allegati e verifica del terzo campione in quarantena prima del congelamento. Non riutilizzare i due holdout consumati.


## 12 dicembre — requisiti professionali scolastici su pagine distinte
- Baseline `acbd9e4af61e9bac8715fa4ce75aa6ebe7279116`, candidato `162b05ca9057a0d5a76461c9a4a3a003c5bb49af`. Nuovo estrattore scolastico con ancoraggi distinti di profilo, titolo articolo, introduzione esplicitamente obbligatoria ed elenco. Conserva clausole alternative intere, limita lo scope e non modifica il criterio di ammissione al catalogo. Non aggiunge requisiti generali per inferenza.
- [Run 48992646317](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48992646317), job 150690504774: 6 riferimenti di sviluppo, 5 PDF leggibili, 1 robots denied, 12 richieste. Stesso testo nelle due versioni; 16→21 clausole professionali proiettate, 5 aggiunte su 1 documento, 0 perdite. Conteggio di clausole, non accuratezza esatta dei campi completi e non validazione indipendente. 415 Python e 29 JS superati.
- Controllo locale sui due PDF originali già forniti dall'utente (review-042 e review-054), estratti con Poppler layout; confronto del sottosistema scolastico copiato dal codice: 0→5 e 4→4 clausole. Verificate le cinque clausole aggiunte contro la pagina 3 del primo PDF. Nessun PDF/testo utente caricato sul repository. Il confronto integrato è quello del run precedente.
- [Run 48992646253](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48992646253): Chromium e WebKit conclusi success, regressioni PWA e candidature, archivio preservato. Main `43041001e6e9e0504eec24015de3e5e23b018e42` invariato. Nessuna scansione regionale, pubblicazione o notifica. Nessun utilizzo del corpus indipendente.
- Fase 12 chiusa con accettazione negativa già registrata; correzione post-validazione. Terzo holdout ancora in quarantena, soglie invariate. Restano da estendere profili e alternative complesse, copertura degli albi e validazione 50+50 prima dell'eventuale accettazione 1.0.0.


## 12 dicembre — SmartDiscovery: priorità dei percorsi scolastici
- Baseline `0bfb3c22ae321ab0911c0d8044675e9442f96352`, candidato `7bf7bf3250f90bc08102c360c4c5b0f80521d389`. Nuove priorità per sezioni di reclutamento esplicitamente pubblicate; recupero dei link di paginazione in avanti dello stesso archivio; coda di 24 elementi con sostituzione di percorsi a priorità inferiore senza eliminare seed configurati. Limiti di 7 pagine, richieste e robots invariati. Nessun criterio di classificazione rilassato.
- Primo [run 48993456363](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48993456363) fallito per errore di sintassi durante l'integrazione, corretto nel candidato indicato. [Run 48993558682](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48993558682): regressioni Python/JS superate; test sintetico 7→7 pagine, 0→1 dettagli. Confronto mirato concluso con stato success. Estratto aggregato dei log:
```
  "role": "bounded_public_school_development",
  "eligible": 247,
  "sample": 10,
  "before": {
    "pages": 70,
    "details": 5,
    "documents": 2,
    "classified": 0,
    "catalog": 0,
    "reached": 10,
    "with_details": 1,
    "exhausted": 0
  "after": {
    "pages": 70,
    "details": 5,
    "documents": 2,
    "classified": 0,
    "catalog": 0,
    "reached": 10,
    "with_details": 1,
    "exhausted": 0
  "requests": 122,
  "limitation": "Paired routing priority comparison with shared cache and explicit next links in both arms. Not independent; no regional scan; not proof of open opportunities."
```
- [Run 48993558687](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48993558687): 418 Python e 29 JS superati, Chromium e WebKit conclusi success, catalogo di riferimento e candidature preservati. Main `43041001e6e9e0504eec24015de3e5e23b018e42` invariato. Nessun nuovo scan regionale, notifica, pubblicazione o utilizzo del corpus indipendente.
- Il confronto mirato usa cache e budget condivisi in ordine baseline/candidato e include i nuovi link espliciti in entrambi i bracci; misura il ranking/coda, non l'intera modifica. Non equivale a verifica della copertura regionale o della disponibilità di avvisi aperti. Fase 12: accettazione negativa già registrata; miglioramento successivo sperimentale, soglie immutate.


## 12 dicembre — connettori pubblici degli albi scolastici
- Baseline `0783cf4f79aca2833ce5e101415c290d972cabba`, candidato `cb11e4c49e7114a39e73887b36308e2eff4afbcb`. Nuovo riconoscimento delle pagine Trasparenza PA con codice cliente esplicito, navigazione delle categorie pubblicate nello stesso tenant per Nuvola, Trasparenza PA, Argo/Gecodoc e Spaggiari; paginazione esplicita di Trasparenza PA; riconoscimento URL pubblici di anteprima PDF Nuvola e selezione prudente di allegato principale su righe Nuvola/Trasparenza PA. Nessun endpoint ipotizzato, login, POST o aggiramento robots. Nessun aumento dei limiti di scansione.
- [Run 48994721916](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48994721916), job 150697126403: 422 Python e 29 JS superati. Tre URL istituzionali di sviluppo già registrati (review-041, review-043-supplement, review-051); 12 HTML di albo, 36 richieste. Confronto parser sul medesimo HTML: categorie riconosciute 0→38 occorrenze (non 38 URL distinti), tutte Nuvola; 6 categorie accodate. Candidati da righe strutturate 0→0. Candidato integrato: 11 tentativi dettagli, 0 documenti letti, 1 voce catalogabile non attestata come aperta/verificata. Nuvola: 7 pagine, 0 dettagli, 0 documenti, 0 voci. Trasparenza PA: 5 pagine, 11 dettagli, 0 documenti, 1 voce. 10 errori robots non disponibile e 1 budget. Nessuna prova di aumento dei bandi integrali o aperti. Argo e Spaggiari testati su strutture simulate, non ancora su albi live in questo confronto.
- [Run 48994721822](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48994721822): Chromium e WebKit conclusi success, integrità archivio e candidature. Riesecuzione automatica del precedente workflow di priorità ancora in corso all'ultima verifica; nessun esito finale dichiarato.
- Main `43041001e6e9e0504eec24015de3e5e23b018e42` invariato. Nessun nuovo scan regionale, notifica, pubblicazione o utilizzo del corpus indipendente. Fase 12 con accettazione negativa già registrata; correzioni sperimentali successive. Prossimo ostacolo concreto: azioni di visualizzazione della riga Nuvola senza href statico; ispezionare DOM pubblico e collegamento esplicito al documento, con robot policy invariata. Prima del rilascio, verificare anche isolamento tenant degli allegati e non promuovere voci senza originale come verificate.


## 12 dicembre — recupero documenti originali Nuvola
- Baseline `09c82491d925ab4d30fc1016463b6f819807dfb2`, candidato `fb632e3623dec03e5d90b920392aa76111d99992`. Diagnostiche [48995456347](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48995456347) e [48995565858](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48995565858): due albi pubblici reali, 76 e 57 righe, intestazione Oggetto/Visualizza prima della riga filtri. Collegamento esplicito dalla colonna Visualizza con aria-label uguale al titolo, pagina documento con link pubblici preview/download per lo stesso codice scuola. Non necessario eseguire JavaScript per questo percorso. Albo storico campano NAIC8CN00X aggiunto ai riferimenti di sviluppo e da escludere dai futuri holdout (nessun addestramento sul campione indipendente).
- Estrattore della riga con titolo e visualizzazione allineati, isolamento codice istituto, deduplicazione preview/download dello stesso UUID, lettura dei file dalla pagina documento anche senza main, selezione del principale unico; ammissione solo se testo originale e prova di reclutamento, non moduli/esiti; campi derivati dal principale. Nessun URL generato, nessun accesso protetto o browser aggiuntivo. Limiti di richiesta invariati.
- [Run browser 48995850016](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48995850016): 425 test Python e 29 JS superati, Chromium e WebKit conclusi success, archivio di riferimento preservato.
- Stato/aggregati dei tre confronti live all'ultima verifica (nessuna inferenza su esiti non ancora disponibili):
```json
[
  {
    "run": 48995850073,
    "status": "in_progress",
    "conclusion": null
  },
  {
    "run": 48995849956,
    "status": "completed",
    "conclusion": "success",
    "aggregate": "  \"role\": \"known_development_portals\",\n  \"configured\": 3,\n  \"totals\": {\n    \"board_html\": 7,\n    \"old_category_links\": 0,\n    \"new_category_links\": 17,\n    \"old_row_candidates\": 0,\n    \"new_row_candidates\": 18,\n    \"pages\": 7,\n    \"details\": 25,\n    \"documents\": 13,\n    \"catalog\": 1,\n    \"queued\": 6,\n    \"requests\": 45\n  },\n  \"platforms\": {\n    \"nuvola\": {\n      \"board_html\": 3,\n      \"old_category_links\": 0,\n      \"new_category_links\": 17,\n      \"old_row_candidates\": 0,\n      \"new_row_candidates\": 18,\n      \"pages\": 3,\n      \"details\": 18,\n      \"documents\": 13,\n      \"catalog\": 0,\n      \"queued\": 6,\n      \"requests\": 24\n    },\n    \"trasparenza_pa\": {\n      \"board_html\": 4,\n      \"old_category_links\": 0,\n      \"new_category_links\": 0,\n      \"old_row_candidates\": 0,\n      \"new_row_candidates\": 0,\n      \"pages\": 4,\n      \"details\": 7,\n      \"documents\": 0,\n      \"catalog\": 1,\n      \"queued\": 0,\n      \"requests\": 21\n    }\n  },\n  \"failures\": {\n    \"acquisition_budget\": 12,\n    \"acquisition_robots_unavailable\": 7,\n    \"acquisition_timeout\": 1\n  },\n  \"limitation\": \"Paired parser comparison on identical HTML seen during candidate scan; not an end-to-end before/after catalog benchmark. No document text, URLs or decisions logged.\"\n}"
  },
  {
    "run": 48995850044,
    "status": "in_progress",
    "conclusion": null
  }
]
```
- Main `43041001e6e9e0504eec24015de3e5e23b018e42` invariato. Nessun scan regionale, nessuna pubblicazione o notifica, nessuna lettura del corpus indipendente. I test su documenti storici non attestano disponibilità attuale. Fase 12 con accettazione negativa già registrata; miglioramento sperimentale successivo. Non promuovere 1.0.0 senza validazione indipendente.


### Esiti conclusivi Nuvola — 12 dicembre 2026
- [Replay 48995850073](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48995850073), job 150700731818, concluso success: due albi reali, baseline→candidato 8→4 pagine, 0→18 dettagli, 0→16 documenti letti, 0→0 voci catalogabili, 0→0 originali principali associati a voci con hash, 0→0 scadenze documentali. 10→38 richieste aggregate, due eventi di budget nel candidato. Il progresso di acquisizione non prova un aumento dei bandi validi: i 16 documenti non sono 16 bandi. L'albo storico 1→1 pagina e zero dettagli in entrambi i bracci; l'albo revisionato 7→3 pagine, 0→18 dettagli e 0→16 documenti. Le scansioni separate possono aver ricevuto risposte diverse. Nessuna opportunità aperta attestata.
- [Riesecuzione connettori 48995849956](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48995849956), job 150700731612, success: 18 candidati di riga riconosciuti contro 0 dal vecchio parser sullo stesso HTML; Nuvola 13 documenti letti, 0 voci; Trasparenza PA 1 voce senza documento; 45 richieste, 12 eventi budget, 7 robots indisponibile, 1 timeout. Confronto di parser e non benchmark di accuratezza indipendente.
- [Riesecuzione priorità 48995850044](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48995850044), job 150700731839, success: 8/10 siti raggiunti in entrambi i bracci, 56→56 pagine, 5→2 dettagli, 2→2 documenti, 0→0 catalogo, 108 richieste. Nessuna evidenza di aumento della copertura; la riduzione dei dettagli non va interpretata come miglioramento della precisione senza annotazione.
- Esito finale: acquisizione tecnica migliorata, ammissione di originali professionali ancora non dimostrata sul live. Priorità concreta successiva: separare i motivi di mancata ammissione (profilo non pertinente, principale assente/ambiguo, originale illeggibile, esito/formulario, prova di reclutamento insufficiente) e riservare gli slot ai titoli esplicitamente psicologici senza rilassare i filtri. Verificare su un originale psicologico autentico con provenienza di sviluppo. Evitare ulteriori replay live ridondanti. Produzione `43041001e6e9e0504eec24015de3e5e23b018e42` invariata, nessuna scansione regionale o accesso ai holdout.


## 12 dicembre — priorità professionale e motivi di mancata ammissione Nuvola
- Baseline `c8a7d8d09d913c7fd087f5a131c83d6c74d8c66b`, candidato `0441ddea1c0f41cdc5dd410a8d6ce35f10790c66`. Accoda le candidature Nuvola tra le categorie effettivamente raggiunte; prima profilo psicologo/psicoterapeuta/LM-51, poi temi psicologici e affettività, attività indirette, generici. Mantiene i cap delle pagine, richieste, dettagli e documenti; non altera la pertinenza per il solo ranking. Le verifiche di atti di modifica non passano dalla nuova coda. Contatori aggregati per priorità accodata, tentata, confermata, differita e motivi di mancata ammissione; richiesta prova di reclutamento nel testo originale, non nel solo titolo.
- [Diagnostica 49005863548](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/49005863548) completata success: albo storico con 2 titoli diretti e 2 collegamenti con codice scuola differente dal tenant; non autorizzato alcun allentamento dell'identità. Albo di sviluppo review-041: 2 righe pertinenti acquisite, 2 dettagli, 3 file nominati letti, 2 classificabili con classify_detail e 1 non classificabile, 7 richieste. Questi sono controlli di classificazione di file, non due bandi ammessi né attivi.
- [Regressione browser 49006082437](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/49006082437): 427 Python, 29 JS passati; Chromium e WebKit success, catalogo di riferimento e candidature preservati. Nuovo test sintetico: un bando esplicitamente psicologico in categoria successiva ottiene il primo slot documentale prima dei 18 avvisi generici, entro il limite di 18 dettagli; 1 generico differito.
- Confronti live, stato ed eventuali aggregati verificati:
```json
[
  {
    "run": 49006082468,
    "status": "in_progress",
    "conclusion": null
  },
  {
    "run": 49006082443,
    "status": "completed",
    "conclusion": "success",
    "aggregate": "  \"role\": \"known_development_portals\",\n  \"configured\": 3,\n  \"totals\": {\n    \"board_html\": 12,\n    \"old_category_links\": 0,\n    \"new_category_links\": 38,\n    \"old_row_candidates\": 0,\n    \"new_row_candidates\": 22,\n    \"pages\": 12,\n    \"details\": 17,\n    \"documents\": 10,\n    \"catalog\": 1,\n    \"queued\": 6,\n    \"requests\": 52\n  },\n  \"platforms\": {\n    \"nuvola\": {\n      \"board_html\": 7,\n      \"old_category_links\": 0,\n      \"new_category_links\": 38,\n      \"old_row_candidates\": 0,\n      \"new_row_candidates\": 22,\n      \"pages\": 7,\n      \"details\": 6,\n      \"documents\": 10,\n      \"catalog\": 0,\n      \"queued\": 6,\n      \"requests\": 24\n    },\n    \"trasparenza_pa\": {\n      \"board_html\": 5,\n      \"old_category_links\": 0,\n      \"new_category_links\": 0,\n      \"old_row_candidates\": 0,\n      \"new_row_candidates\": 0,\n      \"pages\": 5,\n      \"details\": 11,\n      \"documents\": 0,\n      \"catalog\": 1,\n      \"queued\": 0,\n      \"requests\": 28\n    }\n  },\n  \"failures\": {\n    \"acquisition_budget\": 4,\n    \"acquisition_robots_unavailable\": 10\n  },\n  \"limitation\": \"Paired parser comparison on identical HTML seen during candidate scan; not an end-to-end before/after catalog benchmark. No document text, URLs or decisions logged.\"\n}"
  },
  {
    "run": 49006082368,
    "status": "in_progress",
    "conclusion": null
  }
]
```
- Main `43041001e6e9e0504eec24015de3e5e23b018e42` invariato. Nessuna scansione regionale, pubblicazione, notifica o uso del holdout. Il materiale storico resta sviluppo, non prova di opportunità attive. Fase 12 con esito negativo già registrato; nessun rilascio 1.0.0. Le verifiche in corso non sono dichiarate concluse.


### Esiti conclusivi — priorità professionale Nuvola
- [Run 49006082468](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/49006082468), job 150733881863, concluso success: confronto live separato sull'albo di sviluppo review-041, pagine 3→7, dettagli 18→10, documenti 16→16, richieste 36→34, catalogo 0→0, originali associati con hash 0→0, scadenze documentali 0→0. Candidato: una priorità 0 e due priorità 1 tutte tentate; 19 priorità 3, 5 tentate, 14 differite; nove mancati ingressi di cui 3 principale ambiguo, 1 principale mancante, 5 non classificati. I contatori comprendono anche elaborazioni fuori dalla coda prioritaria. Nessun aumento dei bandi validati; classificazione negativa non equivale automaticamente a falso negativo. Le scansioni separate possono ricevere risposte diverse.
- [Run 49006082368](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/49006082368), job 150733881881, concluso success: 10/10 siti raggiunti in entrambi i bracci, 70→70 pagine, 5→2 dettagli, 2→2 documenti, 0→0 catalogo, 128 richieste condivise. Nessun incremento dimostrato della copertura.
- Prossimo intervento mirato: disambiguare il principale usando contenuto e identità della procedura (non semplice nome file); verificare il caso autentico review-041 e separare i veri falsi negativi dai corretti scarti. Non rilassare i filtri di ammissione; mantenere corpus indipendente separato. Main `43041001e6e9e0504eec24015de3e5e23b018e42` invariato; nessun nuovo scan regionale, pubblicazione o notifica. Fase 12 con accettazione negativa già registrata.


## 12 dicembre — disambiguazione del principale e tabella professionale scolastica
- Candidato `1cd0e39a614e2b5cb28cb53193532b613de6d800`, implementazione `8636f254492a580107fa15aac4987c5c9baa1e4c`: risolve principali Nuvola multipli solo dopo lettura dei file attesi, rimuovendo atti accessori provati o copie con hash identico; non seleziona arbitrariamente tra due procedure distinte. Tabella scolastica con intestazione esplicita, riga professionale, requisiti distinti e sezioni comuni di accesso, remunerazione e domanda. Compenso calcolato distinto da quello dichiarato. Correzione degli ancoraggi dopo form feed, verificata strutturalmente sul PDF autentico review-041 conservato nella libreria; 12 articoli riconosciuti, 1 psicologo, 23 ore, 80 euro/ora, ruolo giornalista separato, termine 19/11/2026. Hash SHA-256 dell'originale verificato localmente: 8a7600dabe9e2267aa9b24c92dde2c290fbda9fd77261118f3f69e91b0774446. Nessun PDF della libreria caricato sul repository.
- Regressioni 429 Python + 29 JS superate sul primo commit; browser [49007362852](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/49007362852) Chromium e WebKit conclusi success su tale commit, non ripetuti per la sola correzione di confine pagina. Sul commit corretto la fase regressioni risulta superata. Risultati live verificati:
```json
[
  {
    "run_id": 49007536000,
    "status": "in_progress",
    "conclusion": null
  },
  {
    "run_id": 49007362979,
    "status": "completed",
    "conclusion": "success",
    "summary": [
      "Ran 429 tests in 1.249s",
      "# pass 29",
      "{\"role\": \"review041_development_original\", \"totals\": {\"pages\": 7, \"details\": 10, \"documents\": 16, \"catalog\": 0, \"nuvola_queued_rank_0\": 1, \"nuvola_attempted_rank_0\": 1, \"nuvola_unconfirmed\": 9, \"nuvola_reject_principal_ambiguous\": 3, \"nuvola_queued_rank_1\": 2, \"nuvola_attempted_rank_1\": 2, \"nuvola_reject_not_classified\": 5, \"nuvola_queued_rank_3\": 19, \"nuvola_attempted_rank_3\": 5, \"nuvola_deferred_rank_3\": 14, \"nuvola_reject_principal_missing\": 1, \"reviewed_original_hash_match\": 1, \"reviewed_original_catalogued\": 0, \"requests\": 34}, \"limitation\": \"Known development source; exact PDF hash required for authentic checks; not independent and not open opportunity.\"}"
    ]
  },
  {
    "run_id": 49007362849,
    "status": "completed",
    "conclusion": "success",
    "summary": [
      "Ran 429 tests in 1.194s",
      "# pass 29"
    ],
    "aggregate": "  \"role\": \"known_development_portals\",\n  \"configured\": 3,\n  \"totals\": {\n    \"board_html\": 8,\n    \"old_category_links\": 0,\n    \"new_category_links\": 38,\n    \"old_row_candidates\": 0,\n    \"new_row_candidates\": 22,\n    \"pages\": 8,\n    \"details\": 7,\n    \"documents\": 10,\n    \"catalog\": 1,\n    \"queued\": 6,\n    \"requests\": 32\n  },\n  \"platforms\": {\n    \"nuvola\": {\n      \"board_html\": 7,\n      \"old_category_links\": 0,\n      \"new_category_links\": 38,\n      \"old_row_candidates\": 0,\n      \"new_row_candidates\": 22,\n      \"pages\": 7,\n      \"details\": 6,\n      \"documents\": 10,\n      \"catalog\": 0,\n      \"queued\": 6,\n      \"requests\": 24\n    },\n    \"trasparenza_pa\": {\n      \"pages\": 1,\n      \"details\": 1,\n      \"documents\": 0,\n      \"catalog\": 1,\n      \"queued\": 0,\n      \"requests\": 8,\n      \"board_html\": 1,\n      \"old_category_links\": 0,\n      \"new_category_links\": 0,\n      \"old_row_candidates\": 0,\n      \"new_row_candidates\": 0\n    }\n  },\n  \"failures\": {\n    \"acquisition_budget\": 3,\n    \"acquisition_robots_denied\": 1,\n    \"acquisition_robots_unavailable\": 1\n  },\n  \"limitation\": \"Paired parser comparison on identical HTML seen during candidate scan; not an end-to-end before/after catalog benchmark. No document text, URLs or decisions logged.\"\n}"
  },
  {
    "run_id": 49007362891,
    "status": "completed",
    "conclusion": "success",
    "summary": [
      "Ran 429 tests in 1.544s",
      "# pass 29"
    ],
    "aggregate": "  \"role\": \"bounded_public_school_development\",\n  \"eligible\": 247,\n  \"sample\": 10,\n  \"before\": {\n    \"pages\": 70,\n    \"details\": 5,\n    \"documents\": 2,\n    \"classified\": 0,\n    \"catalog\": 0,\n    \"reached\": 10,\n    \"with_details\": 1,\n    \"exhausted\": 0\n  },\n  \"after\": {\n    \"pages\": 70,\n    \"details\": 2,\n    \"documents\": 2,\n    \"classified\": 0,\n    \"catalog\": 0,\n    \"reached\": 10,\n    \"with_details\": 1,\n    \"exhausted\": 0\n  },\n  \"requests\": 129,\n  \"limitation\": \"Paired routing priority comparison with shared cache and explicit next links in both arms. Not independent; no regional scan; not proof of open opportunities.\"\n}"
  }
]
```
- Primo replay: hash originale autentico trovato, ma nessuna ammissione; correzione del confine di pagina successiva. Eventuali controlli strutturali non equivalgono a una validazione del catalogo. Non dichiarare l'originale catalogato in assenza del contatore positivo. Confronti limitati a fonti di sviluppo, non indipendenti; mantenere separato il holdout. Main `43041001e6e9e0504eec24015de3e5e23b018e42` invariato, nessuna pubblicazione o scansione regionale. Fase 12 con esito negativo già registrato; nessun rilascio 1.0.0.
