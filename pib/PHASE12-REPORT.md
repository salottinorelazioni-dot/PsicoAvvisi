# PsicoAvvisi, validazione di fase 12

Aggiornamento del 12 dicembre 2026. **Versione 1.0.0 non approvabile.** Tutte e quattro le configurazioni mancano le soglie del benchmark documentale. La produzione pubblica verificata è 0.6.0; i 99 avvisi, le 2.869 fonti diagnosticate e il file pubblicato sono quelli di `a012c088a8795259079ee0f6915ef8a62b580a6b`. Il ramo `phase12-integration` deriva da quel commit e da `7b6a89fb8dd6726e2391919a7d06a00bc37bb1c5`. Non è stata inviata alcuna notifica Telegram e non è stata avviata una scansione regionale.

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
