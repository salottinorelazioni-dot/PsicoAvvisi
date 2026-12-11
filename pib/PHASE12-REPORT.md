# PsicoAvvisi, validazione di fase 12

Aggiornamento dell’11 dicembre 2026. La produzione pubblica verificata è 0.6.0; i 99 avvisi, le 2.869 fonti diagnosticate e il file pubblicato sono quelli di `a012c088a8795259079ee0f6915ef8a62b580a6b`. Il ramo `phase12-integration` deriva da quel commit e da `7b6a89fb8dd6726e2391919a7d06a00bc37bb1c5`. Non è stata inviata alcuna notifica Telegram e non è stata avviata una scansione regionale.

## Stato delle fasi

| Fase | Stato |
| --- | --- |
| 1 MultiExtractor | Gate di sviluppo superato. OCR e acquisizione indipendente ancora da misurare. |
| 2 SmartDiscovery | Gate di sviluppo superato. Recupero degli allegati indipendente da misurare. |
| 3 AdaptiveCrawler | Gate di sviluppo superato. Copertura regionale da misurare su scansione ordinaria. |
| 4 SourceMemory | Gate di sviluppo superato. |
| 5 SmartValidator | Gate di sviluppo superato. Accuratezza dei campi indipendente in attesa. |
| 6 Corpus indipendente | Manifesto di classificazione privato congelato con 50+50 originali e 100 famiglie. Annotazioni dei campi in corso. |
| 7 IA ibrida | Candidato Hybrid-1 congelato. Variabilità E5 su CPU distinte riprodotta. |
| 8 Benchmark indipendente | Nessuno scoring. Mancano il congelamento dei campi, l’ultima verifica di completezza del protocollo e le prove end-to-end di acquisizione e collegamento atti. |
| 9 Risorse | Gate tecnico superato. Nessun risparmio dichiarato per l’intera regione. |
| 10 Restyling | Regressioni su Chromium e WebKit superate. |
| 11 Assistente candidature | Regressioni su Chromium e WebKit superate, inclusi profilo locale, cancellazione, tastiera e cache della shell. |
| 12 Validazione e pubblicazione | In lavorazione. La 1.0.0 richiede il superamento dei gate e l’approvazione esplicita. |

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

## Ultimi passaggi verificati

- [E5 con CPU virtuale fissa](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48870421829). Entrambi i job verdi, su host Intel Xeon 6975P-C e AMD EPYC 7763. Il profilo QEMU Haswell-v4, a pacchetto e binario verificati per SHA-256, ha riprodotto il digest dei vettori e tutti i margini delle sei sentinelle nelle tre inferenze per job. Due repliche locali su AMD hanno prodotto gli stessi risultati. La riproducibilità vale per questa prova sintetica nel profilo emulato. La variabilità del profilo nativo rimane documentata e l’equivalenza fra i profili non è stabilita.
- [Replay dopo il consolidamento dell’adapter](https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/runs/48869691269). Replay nativo del candidato verde. Entrambe le repliche seriali senza emulazione sono state bloccate dalle sentinelle. Il comparatore adesso rappresenta compensi massimi senza inventare un minimo, basi lorde distinte e titoli a punteggio. Suite locale 358 Python e 28 JavaScript superata.
- Bozza privata dei campi. Tipologia annotata per 100 documenti. Nei 50 avvisi pertinenti, 48 scadenze determinabili, una assente e una ambigua. Compenso numerico documentato in 42 e assente in 8. Le annotazioni sono ancora da controllare e completare per requisiti, accesso e durata, inclusi profili multipli e atti collegati. Il preflight verifica il manifesto di classe e si ferma correttamente in assenza del file congelato dei campi. Nessuno scoring indipendente.
