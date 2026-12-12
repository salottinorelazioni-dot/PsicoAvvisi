# PsicoAvvisi — programma operativo (12 fasi)
Approvato il 10 dicembre 2026. Sequenziale: analisi, implementazione sperimentale, test, verifica, correzioni, checkpoint, passaggio solo dopo criterio soddisfatto. La raccolta privata del corpus può procedere separatamente, senza usarlo per sviluppo.
| Fase | Stato |
|---|---|
| 1 MultiExtractor (PIB 0.5) | completata: gate tecnico |
| 2 SmartDiscovery | completata: gate autentico di sviluppo |
| 3 AdaptiveCrawler | completata: gate autentico di sviluppo |
| 4 SourceMemory | completata: gate tecnico di sviluppo |
| 5 SmartValidator | completata: gate autentico di sviluppo |
| 6 Corpus indipendente | infrastruttura e archivio completati; gate revisione integrale 50+50 trasferito all'ingresso fase 8 per autorizzazione esplicita |
| 7 IA ibrida | completata: gate tecnico Hybrid-1 congelato, miglioramento non ancora dimostrato |
| 8 Benchmark indipendente | infrastruttura tecnica pronta; gate integrale rinviato alla fase 12 per autorizzazione esplicita, non superato |
| 9 Risorse | completata: gate tecnico circoscritto verificato |
| 10 Restyling | completata: gate tecnico browser verificato |
| 11 Assistente candidature | completata: gate tecnico funzionale e privacy verificato |
| 12 Validazione e pubblicazione | prossima: gate integrali 6/8 obbligatori, rilascio soggetto ad approvazione |

## 1 MultiExtractor
- Poppler Layout, RAW, PyPDF; Tesseract OCR condizionale; tabelle, colonne e frammentazione; integrità e completezza; confronto estrattori su sviluppo.
- Gate: test verdi e miglioramento documentato rispetto all'estrattore attuale; nessun uso del holdout per tuning.
## 2 SmartDiscovery
- Allegati automatici; collegamenti a originali; pagine intermedie; recupero mancanti; errori e restrizioni di accesso.
- Gate: aumento misurato del recupero autentico nel rispetto di robots.txt.
## 3 AdaptiveCrawler
- Strategie specifiche scuole, ASL, università, comuni/ambiti territoriali, portali istituzionali.
- Gate: misurare copertura e opportunità individuate.
## 4 SourceMemory
- Caratteristiche delle fonti, URL/hash, nuovi/modificati, evitare ripetizioni, backoff.
- Gate: ridurre richieste senza perdere opportunità.
## 5 SmartValidator
- Scadenze, proroghe/revoche/rettifiche, compensi/durata, requisiti obbligatori/preferenziali, accesso interno/esterno, distinguere selezioni da graduatorie e avvisi.
- Gate: correttezza dei campi su sviluppo.
## 6 Corpus indipendente
- Ampliare/diversificare, conservazione privata, hash/famiglie, anti-contaminazione, congelare 50 positivi + 50 negativi verificati.
- Gate tecnico fase 6: archivio privato e infrastruttura operativi. Gate integrale 100 originali verificati e congelati trasferito all'ingresso fase 8, senza riduzione dei requisiti.
## 7 IA ibrida
- Regole Python, NB, E5 e alternative locali su sviluppo; decisione ibrida, conflitti, mai esclusione solo IA; congelare configurazione e criteri prima del benchmark.
- Gate: candidato stabile predefinito.
## 8 Benchmark indipendente
- Blocco di ingresso obbligatorio: 50+50 originali verificati e congelati, ground truth per campi e criteri predefiniti; nessun scoring prima del superamento.
- Precisione/recall, FP/FN, acquisizione/OCR/estrazione separati, catalogo, confronto produzione. Obiettivi indicativi: recall 98%, precisione 95%, scadenze 98%, requisiti/compensi 95%; definire denominatori e gate prima dello scoring; 50+50 non prova certezza statistica. Dopo tuning serve nuovo corpus indipendente.
- Gate: criteri predefiniti superati.
## 9 Risorse
- Durata, Actions, richieste/download, scansione unica, costo zero.
- Gate: misurare prestazioni e consumo compatibili.
## 10 Restyling
- Identità/palette, homepage, ricerca/filtri, schede, mobile, modalità chiara/scura; qualità ispirata a Rivelio senza copiarlo.
- Gate: fruibilità e nessuna regressione.
## 11 Assistente candidature
- Profilo e requisiti, checklist, preferiti, promemoria, supporto domande, Telegram.
- Gate: test funzionali, affidabilità, privacy.
## 12 Validazione e pubblicazione
- Suite completa Python/JS, sicurezza/privacy, regressioni, verifica sperimentale, rilascio, GitHub Pages solo dopo approvazione.
- Gate: tutti i controlli superati. Stato operativo in [PHASE12-REPORT.md](PHASE12-REPORT.md). Il manifesto di classificazione privato 50+50 è congelato. Restano obbligatori l’audit dei campi, la riproducibilità E5, il benchmark indipendente e la verifica di acquisizione/catalogo. Rilascio soggetto ad approvazione.

## Vincoli
Zero euro, GitHub Actions/Pages, una scansione regionale effettiva al mattino, test e acquisizioni mirate separati, niente API AI a pagamento, rispetto robots.txt e restrizioni. Non modificare main o altri repository durante sperimentazione. Dataset supervisionato fermo alla verifica 64; negativi 59–64 separati. Non usare holdout per sviluppo; non pubblicare originali/testi con dati personali. Checkpoint aggiornato e prompt di ripresa prima del limite chat.

## Verifica fase 1 (10 dicembre 2026)
Run 48544892981 verde, commit 3c7e4d2621812eb5c906a4f1bb816392f30d5260: 232 test Python e 18 JS. Benchmark sintetico legacy 3/6, primary 5/6, tutte le viste 6/6. Gate tecnico soddisfatto, non validazione indipendente né su bandi reali. Uso delle viste a valle in fase 5; verifica autentica fase 8. Report pib/result-multiextractor-2026-12-10.json. Nessuna pubblicazione.

## Verifica fase 2 (10 dicembre 2026)
Run 48556325891 e 48556325907 verdi, commit cf4759ba7337c9f374bc2235da9ab26db458edbc: 248 Python + 18 JavaScript, sintetico 1/6 → 6/6; lotto autentico 05, 2/4 → 3/4 con originale Tivoli via pulsante WPDM verificato per contenuto, dimensione e hash, nessuna perdita e diniego robots InPA rispettato. Gate di sviluppo soddisfatto; non è validazione indipendente o regionale. PDF.js verificato solo sinteticamente, stabilità URL WPDM non dimostrata. Report pib/result-smartdiscovery-live-05-2026-12-10.json. Nessuna pubblicazione; fase 3 prossima.

## Verifica fase 3 (10 dicembre 2026)
Run 48558584589 e 48558584876 verdi, commit e6eceda5ecf5cbdc6c6aa9fd2ca8f15017cf7ef5: 254 Python + 18 JavaScript, sintetico end-to-end 5/10 -> 10/10, zero negativi. Lotto autentico mirato 01, 4/6 -> 5/6 procedure classificate con dettaglio letto, pagine elenco 4 -> 5, nessuna perdita; OPRC paginazione con concorso storico Polizia 2024, non nuova opportunità attiva. Report pib/result-adaptive-live-2026-12-10.json. Gate sviluppo soddisfatto, non prova regionale o indipendente; università verificata sinteticamente, non nel lotto autentico. Nessuna pubblicazione; fase 4 prossima.

## Verifica fase 4 (10 dicembre 2026)
Run 48561308327, 48561308338 e 48561308350 verdi, commit 01823a4db0e7d0427e63163eb4bdb27760e65e22: 260 Python +18 JS, benchmark nativo sintetico 4 giorni 14 -> 13 richieste (-7,14%), stessi cataloghi/scadenze/stati, nuovi e modificati riconosciuti, riapertura dopo TTL rilevata, Retry-After e recupero verificati. Gate tecnico soddisfatto; nessuna misura regionale o indipendente. Memoria opt-in non attivata in produzione. Report pib/result-sourcememory-2026-12-10.json. Fase 5 prossima.

## Verifica fase 5 (10 dicembre 2026)
Gate di correttezza dei campi su sviluppo soddisfatto, non benchmark indipendente. C04 Falcone–Scauda: 3 PDF autentici integrali, associazione univoca dell'annullamento all'originale e preservazione del sostitutivo, run 48618267753. D06 Merano: 17 pagine autentiche, data assente dal primario, recuperata nativamente da RAW e PyPDF concordi (24/05/2024 ore 12), stessa pagina, hash invariato e nessun conflitto, run 48626088790 gate true. D07 controllo senza regressione. Suite 48626199869: 295/295 Python e 19/19 JS, 5/5 campi estratti di sviluppo contro 2/5 baseline. Tutti e quattro i benchmark nativi precedenti superati in 48626223487. Compensi multiprofilo e scadenze contestuali verificati anche sui PDF privati tramite layer campi effettivo (non checkout integrale), 12/12 date. Report consolidato pib/result-smartvalidator-phase5-final-2026-12-10.json.
Limiti: C03 originale/sostitutivo non acquisiti; C04 dimostra trasformazione mirata, scansione integrale listing bloccata da robots indisponibile; nessuna prova indipendente o regionale, nessuna pubblicazione. Escludere tutte le famiglie di sviluppo, incluse D06/D07 e duplicati, dal futuro corpus. Fase 6 prossima, raccolta privata 50+50, non usare il corpus per sviluppo e non considerare candidati come ammessi prima della verifica integrale.

## Integrazione operativa intermedia (11 dicembre 2026)
Raccolta fase 6 sospesa su richiesta, non conclusa. Cinque componenti integrate nella configurazione del ramo pib-0.5; SourceMemory attivata nei futuri argomenti del workflow, job di produzione vincolato a main. Run 48682255034: 9/9 controlli operativi su fixture sintetiche, 304 test Python e 19 JS, cinque benchmark sviluppo verdi. Non equivale a benchmark indipendente o rilascio pubblico. Nessuna modifica di produzione senza autorizzazione. Report pib/result-operational-rehearsal-2026-12-11.json.

## Rilascio pubblico intermedio autorizzato (11 dicembre 2026)
Pubblicata 0.6.0: cinque componenti tecniche delle fasi 1–5, SourceMemory attiva dalla prossima scansione ordinaria. PR #1, commit codice dcdb97dda877f35264f70bb06506232b82ba3e6d, main a012c088a8795259079ee0f6915ef8a62b580a6b. Run candidato 48683012358 verde (280 Python, 19 JS, 9 controlli operativi), run produzione 48683165234 verde con deploy Pages confermato. Nessuna nuova scansione; catalogo version-only. Telegram non configurato secondo workflow. Non equiparare test di sviluppo a benchmark indipendente. Gate 6–12 ancora da completare; riferimento pubblico aggiornato, preservare main e dati automatici durante sperimentazione. Per fase 8 confrontare anche baseline storica 0.5.15. Nessun ulteriore rilascio automatico prima di validazione e approvazione prevista.

## Ripresa fase 6 (11 dicembre 2026)
Lotti 13–14: 20 nuovi candidati bilanciati, 18 acquisizioni riuscite; run 48686001755 e 48686396914 verdi. 102 candidati (51+51), 80 acquisizioni storiche (40+40), 21 quarantene, 22 fallimenti, nessun originale ammesso/congelato. Gate 6 non superato: archivio privato e revisione integrale/familiare, ulteriori acquisizioni. Nessuna fase successiva avviata. Audit cumulativo run 48686600593 verde, 20/20 test mirati; 71 candidati pending_family_audit senza flag metadata, nessun originale ammesso.

## Ripresa lotti 15–16 (11 dicembre 2026)
30 nuovi candidati bilanciati, 23 acquisizioni con hash (una collisione nota H129 da escludere); 132 candidati complessivi, 103 acquisizioni storiche, 102 potenzialmente ripristinabili. Run 48754255871 e 48754961480 verdi. Gate 6 non superato: archivio privato e revisione integrale/familiare obbligatori; audit cumulativo da verificare. Nessuna fase successiva avviata.

Audit lotti 15–16: run 48755285269 verde, 20/20 test mirati, 93 pending senza flag metadata; 102 restore_pending (51+51), 30 not_eligible, H129 escluso per collisione URL. 0/100 ammessi. Gate 6 aperto.

## Lotto 17 e revisione privata (11 dicembre 2026)
10/10 nuove acquisizioni, 142 candidati, 113 storiche, 112 potenzialmente ripristinabili (56+56), 25 quarantene. Nuovo assistente offline di revisione e freeze privato; run 48757624683 verde, 29/29 test mirati, di cui 9 nuovi. Manifest reale non congelato; gate fase 6 aperto. Non avviare fase 7 prima della revisione integrale e ammissione 50+50.

## PrivateFields (11 dicembre 2026)
Ground truth per campi separata e vincolata al manifest congelato, verificata con 11 test sintetici (40/40 mirati totali, run 48758489037). Nessuna annotazione reale o scoring; 142 candidati/112 restore_pending, 0/100 ammessi. La prossima attività indispensabile è il ripristino effettivo sull'archivio privato autorizzato, non ulteriori modifiche del classificatore. Fase 6 aperta.

## Archivio cloud autorizzato (11 dicembre 2026)
107 originali con testi persistiti in repository privato separato (52+55 provvisori; 84 identici binariamente, 23 snapshot HTML a testo identico). Sette workflow privati verdi. Quattro coppie incompatibili, massimo teorico 49+54 dopo sole esclusioni coppie, necessarie nuove riserve positive e revisione. PC non più necessario. Nessuna ammissione o scoring: gate 6 aperto.

## Lotto 18 e revisione (11 dicembre 2026)
9 nuovi originali nel repository privato, 116 totali. 28 note private e 9 selezioni provvisorie (2+7), due audit privati verdi, 40/40 test pubblici mirati. Nessun manifest congelato, nessuna ammissione finale o scoring. Gate 6 aperto.

Revisione PDF: 7/7 test dedicati, 36 note e 16 selezioni provvisorie (5+11), gate 6 aperto.

Lotto 19: 124 originali, 43 note e 28 selezioni provvisorie (6+22); capienza teorica 52+53. Gate 6 aperto.

## Modifica autorizzata alla sequenza (11 dicembre 2026)
L'utente autorizza esplicitamente lo spostamento del gate di validazione completa all'ingresso della fase 8. La fase 6 è chiusa soltanto per infrastruttura/archiviazione (124 originali, 28 preselezioni, 0 ammessi definitivamente); il debito di validazione resta obbligatorio e bloccante prima dello scoring. Le annotazioni e il corpus riservato sono esclusi da fase 7. Le precedenti note sequenziali rimangono storiche. Fase 7 avviata sul ramo sperimentale. Nessuna pubblicazione.


## Fase 7 — gate tecnico superato, candidato congelato (11 dicembre 2026)
- Autorizzazione utente: gate integrale fase 6 spostato all'ingresso fase 8; infrastruttura fase 6 chiusa (124 originali privati, 28 preselezioni, 0 definitivi), non corpus validato. Nessun accesso al repository privato durante fase 7.
- Hybrid-1, commit testato 33a658614d619875692d1ac7f43a331579f19559: integrazione scanner/regional opt-in, NB con priors bilanciati e pesatura famiglia, astensione su copertura insufficiente, E5 locale verificato SHA, review su segnale positivo di uno dei modelli, conflitti espliciti, nessuna autorità sul catalogo, guard documentali preesistenti. Max 48 valutazioni globali, 6 letture semantiche per fonte, 24 review output; priorità E5 nell'ordinamento finale, non garanzia di non-displacement al budget reale. Nessuna modifica alle regole di conferma. Nessuna attivazione nella produzione.
- Training immutabile: 26 esempi (24+2), 25 gruppi, blob 77dea626bfdc7eca87780c5130bf941ec2723ac1; negativi 59–64 soltanto controllo sviluppo, nessun holdout. Run 48785113491 verde: 334/334 Python e 19/19 JS; quattro regressioni supplementari verdi. E5 CPU reale, 17 valutazioni, nessun errore NB/E5. 16 estratti storici (8+8) e 6 negativi: regole 8 TP, 0 FP, 0 FN, 14 TN; ibrido stessi risultati e nessuna nuova review. NB grezzo 8 TP, 9 FP sui 22; E5 grezzo 4 TP, 1 FP. Nessun miglioramento misurato rispetto alle regole, non interpretare risultati di sviluppo come precisione reale. Modello alternativo GTE/base già confrontato storicamente nel report 048, non rieseguito ora: small/base 6 opportunità con review, GTE 8 ma peak RSS 1176 MiB vs small 495 MiB; candidato conserva small per contenere costo e risorse, da verificare fase 9. Report e dipendenze in pib/result-hybrid-development-2026-12-11.json.
- Gate fase 7 tecnico soddisfatto: candidato stabile e configurazione congelati prima di ogni scoring, in pib/hybrid-candidate.json. Fase 8 BLOCCATA al congelamento dei 100 originali (50+50) e ground truth per campi, protocollo e adapter comparativo da completare prima dello scoring. Confronti previsti 0.5.15, 0.6.0 e Hybrid-1; non cambiare candidato dopo esame risultati indipendenti. Nessuna scansione, nessun rilascio, nessuna API AI a pagamento; quota account non verificabile.


## Fase 8 — replay comparativo e metrica preliminare (11 dicembre 2026)
- Fase 8 avviata per preparazione tecnica, non scoring indipendente. Candidato Hybrid-1 e baseline 0.5.15/0.6.0 immutati. Nuovo pib/phase8_replay.py: tre checkout separati, pin verificati, stessi sei input sintetici privi di etichette (3+3), data fissa 11/12/2026 ore 09 Europe/Rome, listing e URL simulati, scanner reale di ciascuna versione, E5 CPU SHA verificati, rete scanner bloccata. Non è replay byte originali/OCR, collegamenti atti o acquisizione reale. Primo run 48798545612 fallito per path relativo dei checkout, corretto in 22f4044bc467ebca622404633d0cee3a6a1c1ba6. Run 48798720856, 48799079716, 48799825787: replay e rispettivamente 5,12,13 test mirati verdi. Nessuna suite completa precedente rieseguita.
- Risultati: sempre 2 TP, 1 FN, 0 FP, 3 TN, copertura predizioni 100% in tutte le versioni. Nei primi due run solo Hybrid-1 ha review aggiuntiva S03 (NB 0.437958, E5 0.0297); nel terzo tutte e tre hanno review S03, E5 0.0355. Stessi input SHA e pin, stesso elenco dipendenze installate; motivazione differenza non accertata. Non dichiarare vantaggio riproducibile, non scegliere il run più favorevole; mantenere gate riproducibilità aperto. Prima di scoring, acquisire fingerprint CPU/runtime, tracciare margini anche per astensioni, ripetere su stesso ambiente e runner distinti, definire protocollo di gestione della variabilità prima delle predizioni indipendenti. Nessuna variazione al candidato o soglie. S03 è fixture volutamente ambigua, non reclutamento autentico dimostrato. Report integrali dei tre run in pib/result-phase8-replay-series-2026-12-11.json.
- Nuovo comparatore puro pib/phase8_fields.py: normalizzazione decimali e testo, 24:00 assoluto -> giorno successivo 00:00, insiemi esatti profilo/unità/base/requisiti, campi mancanti/extra, spurious e ambigui separati, positivi non confermati falliscono campi professionali; atti negativi riconoscibili senza conferma del catalogo. Non genera predizioni. Protocollo preliminare pib/PHASE8-PROTOCOL.md: mapping nativo dei campi, vocabolario comune, annotazioni e denominatori definitivi, replay originali/acquisizione e adapter privato ancora necessari prima di valutare. 13/13 test mirati non significano benchmark reale.
- Corpus privato: 124 originali invariati; quattro ulteriori HTML riletti e riscontrati con fonte ufficiale, nuovo vincolo di famiglia. Audit privato verde, 47 note e 32 preselezioni (7+25), zero overlap rilevati. Nessun originale ammesso definitivamente, nessun frozen manifest o field manifest, nessuno scoring o training. Revisione assistita, non indipendente umana; titoli e settori autentici da completare per tutti gli input. Gate ingresso fase 8 resta bloccante, non avviare fase 9. Nessuna scansione regionale o modifica produzione; quota Actions non verificabile.


## Fase 8 — diagnosi E5, adapter e avanzamento corpus (11 dicembre 2026)
- Diagnosi E5: run 48820070430, tre job verdi; due CPU Intel Xeon diverse, tre inferenze per processo, due processi per profilo e runner. Report integrale in pib/result-phase8-e5-cpu-2026-12-11.json. Margini S03 nativo 0.0355, seriale 0.0265; riferimento e margini identici sui due ambienti iniziali per ciascun profilo. La causa storica 0.0297/0.0355 non è definitivamente identificata.
- Runtime controllato comune (pib/phase8_runtime.py): dipendenze E5 verificate, un thread, esecuzione sequenziale, ottimizzazioni ORT disabilitate, flag deterministico, hash riferimenti e sei sentinelle prima del replay. Solo ambiente comparativo, nessuna modifica a pesi, soglie o pin; guardia separata dal budget scanner. Native replay conservato come riferimento separato. Run 48821025928 verde per replay nativo e diagnosi; 48821629391 e 48821873554 entrambi con replay nativo verde, una replica controllata verde e una fallita per sentinelle. Nel secondo fallimento su 0.5.15, S01 0.0309 vs 0.029, S05 0.0541 vs 0.0492, S03 0.0265 invariato, engine.error=None. Non attenuare il controllo per ottenere il verde. Report pib/result-phase8-runtime-guard-2026-12-11.json; gate riproducibilità NON superato. Conservare fallimenti e non selezionare solo risultati favorevoli.
- Adapter nativo comune pib/phase8_adapter.py implementato: atti espliciti/collegati, scadenze assolute con ora e scope, accesso esplicito, requisiti preferenziali espliciti, compensi dichiarati e durata. Non attribuisce obblighi a indizi generici, non inventa somme, non legge etichette; output mancanti restano mancanti. Replay ora traccia input e margini/astensioni e salva predizioni normalizzate. 17/17 test mirati verdi; replay reale scanner sintetico nativo verde. Restano incompleti schema/normalizzazione di requisiti obbligatori e alternative, scadenze relative, basi retributive e tetti, tipologie negative senza riga catalogo, unità e collegamenti complessi; corpus privato e protocollo finale non congelati. Nessun benchmark reale.
- Corpus privato: 124 originali invariati, due ulteriori documenti HTML riletti per intero e riscontrati con fonte ufficiale; nuovo vincolo di famiglia (61,91% Jaccard cinque parole). Audit privato 48821765580 verde; 49 note, 34 preselezioni (9 positivi +25 negativi), zero overlap rilevati; 0 ammessi definitivamente, nessuno scoring/training. Restano almeno 41 positivi e 25 negativi per target 50+50. Revisione assistita, non indipendente umana. Non pubblicare contenuto o etichette private. Fase 8 non chiusa e fasi 9–12 non avviate; produzione invariata, nessuna scansione regionale, nessuna API a pagamento; quota Actions privata non verificabile.


## Fase 8 — ingresso del benchmark privato e ulteriori revisioni (11 dicembre 2026)
- Refactor phase8_replay.py: core riutilizzabile con schema input cieco, CLI pubblico ancora esclusivamente sintetico; nessuna modifica a scanner, pesi, soglie, training o pin. Run 48822820569: 3/3 job verdi (nativo + due controllati), 17/17 test mirati in ciascun job. Non annulla fallimenti precedenti, variabilità E5 nativa/controllata non definitivamente risolta.
- Driver nel repository privato autorizzato: preflight 50+50 manifest frozen e campi frozen, hash, audit anti-overlap, titoli/settori autentici, vincoli familiari e pin harness. Confronto testuale nativo appaiato proposto: tre repliche intercalate su un runner, processi separati e stessi input ciechi, minimi metriche, instabilità catalogo/review, nessuna selezione del run favorevole. Protocollo da congelare. Il driver è implementato ma non è stato eseguito sui documenti autentici, non misura acquisizione/byte originali/collegamenti. Preflight reale privato 48823095050 verde: rifiuto corretto per manifest mancante. Il gate resta aperto, nessuna equivalenza dimostrata con ambiente controllato.
- Corpus privato: due ulteriori PDF positivi integralmente letti, 10 pagine fonte ufficiale verificate visivamente, testo archiviato confrontato, identità binaria web non attestata; audit 48823250461 verde. 51 note, 36 preselezioni (11+25), zero overlap rilevati, 124 originali invariati, 0 definitivi. Restano 39 positivi e 25 negativi da preselezionare, poi ground truth e freeze. Nessun uso holdout per tuning. Fase 8 non chiusa, fase 9 non avviata. Nessuna produzione o nuova scansione; quota Actions privata non verificabile.


## Sequenza autorizzata — fase 9
L'utente ha risposto «Procedi» alla proposta esplicita di trasferire il gate integrale della fase 8 alla fase 12. Chiusura esclusivamente tecnica/organizzativa della fase 8; non è una validazione positiva. Restano obbligatori 50+50, annotazioni e protocollo congelati, audit, riproducibilità e benchmark autentico con soglie invariate prima di pubblicare. Nessuna predizione privata per sviluppo, nessun rilascio anticipato. Fase 9 autorizzata.


## Fase 9 — gate tecnico superato (11 dicembre 2026)
Run 48826425825, job 150128764942, commit 3d34f08a99f3527513192ab81788392bcfe9654c: 356/356 Python, 19/19 JS, sintassi e workflow YAML verdi. Primo run 48826101641 fallito solo al checkout di pin storico non disponibile; corretto con baseline 0a3999d602b4aa61a024de7fea1f99d703051a92 verificata prima degli interventi. Report pib/result-phase9-resources-2026-12-11.json. Archivio reale produzione 0.6.0: 9891 richieste crawler, 867.3 s, 2869 fonti, 99 avvisi; 1182 senza sito, 904 errori, 764 parziali e 19 ok. Prova circoscritta su tre portali, sei riferimenti esistenti: robots HTTP 6 -> 3 (-50%), 2.472 -> 0.831 s, stesse sei decisioni e crawl-delay; Argo e Spaggiari restano negati, Nuvola consentita, nessuna pagina scaricata. Cache per run, TTL 300 s positivo/30 s 403 o HTML anomalo; nessun errore transitorio condiviso, nessuna sessione autenticata/cookie condivisa; il breve riuso di un rifiuto può ritardarne la nuova verifica. Parser nativo su tabella sintetica 500 righe, mediana 3.187982 -> 0.116355 s, 501 link e associazioni identici. Push solo UI/versione: selezione backfill su archivio reale 1 -> 0, push misti conservano percorso originario e suite. Telemetria aggregata byte decodificati (non rete/billing), OCR, tempo estrazione, robots e conteggi. Pacchetti nativi installati solo se mancanti. Gate fase 9 tecnico soddisfatto tramite benchmark circoscritto e regressioni; non è A/B regionale e non misura copertura né risparmio mensile effettivo. Non stimare il miglioramento totale senza prima misurare il prossimo run ordinario dopo rilascio autorizzato; non avviare una seconda scansione regionale. Nessun uso holdout, training, modifica main o pubblicazione. Gate fase 8 resta integralmente obbligatorio nella fase 12. Prossima fase 10: restyling.


## Fase 10 — restyling in verifica (11 dicembre 2026)
Interfaccia sperimentale ridisegnata senza dipendenze esterne o modifica al catalogo/classificatore: palette indaco e lilla, sfondo ardesia nella modalità scura, icona PWA coerente, ricerca con provincia e settore subito visibili, sei filtri rapidi inclusa la coda da verificare, filtri avanzati preservati, ordinamento facoltativo per scadenza verificata o data di prima rilevazione (rilevanza resta il default), schede con stato semanticamente distinto e azione sul documento originale, tema chiaro/scuro/sistema locale persistente, aggiornamento cache asset. Nessuna risorsa di rete aggiuntiva lato interfaccia. Collaudo Playwright Chromium con archivio di produzione 0.6.0 e fixture UI isolate: confronto otto ricerche, quattro viewport x due temi, overflow/contrasto, preferiti, calendario, collegamenti ufficiali, modalità tema e notifiche. Run 48827759747 in corso, primo run 48827697867 cancellato per correzione selettore del test (non fallimento UI). Non dichiarare gate superato finché non verificati log e artefatti. Nessuna pubblicazione.


## Fase 10 — gate tecnico superato (11 dicembre 2026)
Run finale 48828401269, job 150135836866, commit bbaf23189581aef677512ac44e798fbe7e9c56aa: 356/356 Python, 19/19 JavaScript, sintassi e Chromium verdi. Primo run cancellato per selettore test, secondo run 48827759747 ha rilevato overflow a 768 px (23 px), corretto breakpoint 850 px; run 48828127657 verde. Ultimo miglioramento mobile dopo ispezione schermate reali, hero più compatto, campi meno pesanti; run finale verde. Otto combinazioni di ricerca sull'identico archivio produzione 0.6.0 (99 avvisi) con gli stessi ID e conteggi della baseline; 320/390/768/1280 px in chiaro/scuro, zero overflow rilevato, target principali >=43 px e contrasto minimo dei token testati 5.62:1 chiaro / 7.65:1 scuro. Interazioni fixture: ricerca, provincia, stato, ordinamenti, preferiti, dettagli, link originale, download calendario, persistenza tema e notifica configurazione. Zero errori JS e richieste esterne nel collaudo; nessuna modifica catalogo o main. Report pib/result-phase10-browser-2026-12-11.json; artifact screenshot 16547215632 (7 giorni) del run finale. Limiti: Chromium emulato, non prova fisica iPhone/Android né audit accessibilità completo, service worker bloccato nei test browser; nessun deploy. Gate tecnico 10 superato, fase 11 prossima. Gate integrale fase 8 resta obbligatorio alla fase 12; nessuna pubblicazione senza approvazione.


## Fase 11 — gate tecnico superato (11 dicembre 2026)
Assistente candidatura effettivo implementato in site/applications.js, app.js, index.html, style.css, opportunities.js e SW v35. Profilo personale locale (6 qualifiche a tre stati), solo evidenze con fonte, qualifiche autodichiarate non equivalenti ad ammissione; requisiti supervisionati obbligatori/preferenziali/a punteggio distinti, niente trasferimento arbitrario di requisiti tra incarichi. Checklist generica a 6 controlli, stato preparazione/invio autodichiarato, gestione separata per singolo incarico, revoche e modifiche documento/termine invalidano spunte e stato precedente. Dashboard nei salvati, promemoria in-app entro 7 giorni per candidature in preparazione e termini verificati, ICS opzionale con VALARM -P1D, niente allarmi per termine non confermato o documento modificato prima di ricontrollo. Bozza TXT da adattare al modello ufficiale, nessun invio automatico; Telegram condivisione esplicita solo URL/titolo pubblico, digest esistente generale non personalizzato. Nessun server/nuovo account né identificativi personali nel profilo; cancellazione locale preserva preferiti, nessuna sincronizzazione tra dispositivi. Storage browser non cifrato, non per dati sensibili o allegati personali. Aggiornati percorsi di pubblicazione e cache PWA. Run 48830583817, job 150143592908, commit 8570b371390481ad6b7d1ba445c5b6e30c82ca67: 356/356 Python, 28/28 JS, sintassi e fase 10 browser/parità ricerca verdi; nuovo collaudo Chromium fase 11 verde: archivio pubblico 99 avvisi, isolamento multi-incarico, persistenza, invalidazione modifiche, download bozza/ICS, link Telegram con soli campi pubblici, rimozione profilo, preferiti preservati, tema chiaro/scuro 320px, shell SW cache verificata; 0 richieste esterne, 0 POST, 0 errori JS nel collaudo. Report pib/result-phase11-applications-2026-12-11.json, artifact 16546378428 (7 giorni). Nessun uso holdout, nessun costo API, nessuna scansione regionale nuova né pubblicazione. main verificato identico al pin a012c088a8795259079ee0f6915ef8a62b580a6b. Limiti: prove browser emulato, nessun import reale ICS o invio Telegram, checklist non certifica requisiti/allegati e promemoria in-app non push; profilo locale non sicuro per documenti/dati sensibili. Gate tecnico 11 superato. Fase 12 prossima: chiudere TUTTI i gate rinviati 6/8 (50+50 congelati, campi, protocollo, verifica riproducibilità, benchmark autentico con soglie invariate), audit sicurezza/privacy e prestazioni, approvazione esplicita prima di pubblicare. Non dichiarare completamento integrale o accuratezza indipendente finché non verificate.

### Fase 12 — aggiornamento del 12 dicembre 2026

- Fase 6. Manifesti, annotazioni e protocollo congelati e controllati privatamente su 50+50 originali e 100 famiglie distinte. Primo benchmark eseguito senza usare il campione come dato di sviluppo.
- Fase 8. Confronto indipendente completato per il caso d’uso del replay offline. Sul documento originale il candidato ha precisione e recall al 92%, con 4 FP e 4 FN. Soglie mancate anche per i tre campi obbligatori. Restano da verificare separatamente allegati, OCR, stato e collegamento degli atti e affidabilità del catalogo reale. Il rapporto dettagliato indica quali misure derivano dal comparatore esatto.
- Fasi 9–11. Le regressioni restano verdi in Chromium e WebKit. Identificati cinque siti scolastici istituzionali mancanti e quattro albi raggiunti. In sperimentazione la distinzione dei titoli a punteggio nell’assistente candidature.
- Fase 12. 0.6.0 in produzione. Rilascio 1.0.0 sospeso. Consolidare le correzioni con soli documenti di sviluppo, completare un nuovo campione indipendente a partire dalla riserva privata e rieseguire tutti i gate con soglie immutate. Il report aggiornato è in [PHASE12-REPORT.md](PHASE12-REPORT.md).

### Piano di miglioramento dopo il primo benchmark

Il ramo sperimentale contiene cinque siti scolastici istituzionali aggiunti, quattro ingressi agli albi raggiunti e una migliore distinzione dei titoli a punteggio nella candidatura. Le regressioni correnti sono 359 Python e 29 JavaScript. Chromium e WebKit hanno verificato anche la migrazione da cache v35 simulata a v36. Il benchmark indipendente fissa la baseline del candidato valutato, che precede queste correzioni. [Collaudo GitHub Actions](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48901049234).

1. **Acquisizione e pertinenza.** Creare una baseline ripetibile su documenti di sviluppo. Tracciare dove si perde un avviso tra pagina ufficiale, allegato, estrazione, decisione e catalogo. Dare priorità ad avvisi con titolo generico e allegati decisivi, scuole, ASL e aziende ospedaliere. Controllare separatamente graduatorie, esiti, avvisi senza reclutamento, riserve interne, precedenze e atti collegati. Misurare richieste e avvisi recuperati prima e dopo sui medesimi ingressi.
2. **Campi strutturati con evidenze.** Rappresentare scadenze assolute e relative, destinatari, requisiti alternativi, titoli valutabili, compensi e profili distinti. Conservare pagina o sezione e testo a supporto. Misurare separatamente fatto non estratto, ambiguità reale del documento e fatto estratto ma non rappresentato dall'adapter. Verificare anche catalogo, proroghe, revoche e sostitutivi.
3. **IA locale e budget.** Confrontare regole, regole con NB/E5 e un eventuale modello generativo locale solo se giustificato da errori osservati sullo sviluppo. Registrare quante volte il modello interviene, quali casi cambia, errori, latenza e memoria. L'IA segnala i casi ambigui e affianca l'estrazione con evidenze verificabili. Le decisioni di esclusione richiedono riscontri documentali e regole verificabili. Il profilo QEMU è una diagnostica di riproducibilità.
4. **Secondo campione indipendente.** Partire dai dieci originali di riserva, ancora provvisori. Completare 50 bandi e 50 negativi con un insieme nuovo e disgiunto per famiglie. Includere avvisi correnti, originali scansionati, allegati e atti collegati. Usare il primo benchmark esclusivamente come confronto aggregato. Congelare classificazioni, campi, normalizzazione, criteri, soglie e candidato prima del nuovo scoring. Conservare le soglie del 98% recall e scadenze e del 95% precisione, requisiti e compensi.

Le modifiche restano sperimentali fino al superamento delle verifiche obbligatorie e all'approvazione esplicita per `main` e la pubblicazione.


### Stato dopo le ulteriori correzioni del 12 dicembre

Candidato funzionale `c34a9754d9da4315ccf0f1771a2f60650da6c618`, [Actions 48958455106](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48958455106): 382 Python e 29 JS verdi, Chromium e WebKit verdi. Recupero bounded dei wrapper dei titoli generici; miglioramento compensi complessivi, requisiti scolastici espliciti con ancoraggi, separazione della pubblicazione inPA dalle altre date e guard dei moduli autonomi. Prove autentiche isolate di sviluppo, non benchmark indipendente. Terzo holdout ancora in quarantena (26 candidati, 0 ammessi). Gate di accettazione fase 12 non superato. Conservare tutti i pin e le soglie; nessuna promozione prima di terza validazione completa e approvazione esplicita.


### Fase 12 — copertura, ultimo aggiornamento

Candidato funzionale `fcdad20e001639cfce07bc0f2d43ac1d83d5179b`. [Regressione 48962139815](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48962139815): 384 Python, 29 JS, Chromium e WebKit verdi. [Replay autentico di sviluppo 48961930857](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48961930857): 4/4 originali hash-verificati, 0→2 avvisi nel catalogo simulato con titolo generico. inPA slice 48→96 con arresto prudenziale; fixture 100 schede 52→4 pendenti, nessuna scansione reale. Terzo holdout ancora 0/100 ammessi. Gate 12 non superato, nessuna promozione. Vedere CHECKPOINT.md e result-phase12-coverage-2026-12-12.json.


### Fase 12 — ulteriore verifica indizione e fonti

Candidato funzionale `57c58567762eefbaadbf63722576375fc022aaea`: [Actions 48969818932](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48969818932) 386 Python/29 JS e due browser verdi. Replay autentico a righe ricostruite 2→3/4, finale 3→3/4; due home scolastiche aggiunte, un albo raggiunto e uno robots non verificabile, 1.174 gruppi senza URL su 2.864 fonti configurate. Terzo archivio privato incompleto (15/80 parti presenti, nessuna ammissione certificata). Gate 12 non superato. Report e checkpoint aggiornati, nessuna promozione.
