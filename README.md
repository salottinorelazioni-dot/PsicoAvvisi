# PsicoAvvisi 0.1.1 — beta indipendente

Osservatorio gratuito per psicologi e psicoterapeuti. Interfaccia statica, crawler Python e archivio JSON. Nessuna chiave API o servizio a pagamento. Le 11 fonti iniziali non equivalgono a copertura completa degli enti. I risultati iniziali sono intenzionalmente vuoti.

## Pubblicazione su GitHub Pages

Repository pubblico dedicato, branch main. Settings → Pages → Build and deployment → Source: GitHub Actions. Actions → PsicoAvvisi - scansione e pubblicazione → Run workflow (main). Il workflow esegue i test, cerca i bandi, aggiorna l'archivio e pubblica il sito. Se una policy impedisce il commit o il deploy, verificare Settings → Actions → General e Pages.

Scansione ogni giorno alle 08:00 Europe/Rome. GitHub può ritardare i job o disattivare workflow programmati di repository pubblici inattivi. Nessun runner a pagamento previsto; utilizzare esclusivamente runner standard. Non caricare dati privati o credenziali.

## Esecuzione locale (Python 3.12)

- python -m pip install -r requirements.txt
- python -m unittest discover -s tests -v
- python scanner.py --max-requests 180
- python -m http.server 8080 --directory site

Aprire http://localhost:8080. I preferiti sono locali al browser.

## Limiti

180 richieste nominali per scansione, massimo 4 pagine di elenco, 12 avvisi e 10 allegati per fonte. Timeout del job 18 minuti. Le pagine bloccate da robots.txt non vengono aggirate. Analisi HTML e PDF testuali (12 MB/80 pagine max); OCR, rendering JavaScript, form di ricerca, paginazione specifica, inPA/BURC e censimento automatico delle scuole sono da integrare. I turni vacanti generici richiedono un estrattore tabellare dedicato. Le date sono estratte solo da formule esplicite di scadenza della domanda; verificare sempre il documento originale. I risultati non ritrovati restano in archivio come da ricontrollare. Duplicati tra enti diversi possono persistere. I PDF non sono archiviati, solo link e metadati. Non pubblicare informazioni personali. ASL Caserta potrebbe non rendere pubblici i bandi senza autenticazione. Il parsing dal vivo e la copertura devono essere validati. Notifiche ed estrazione strutturata di compenso/requisiti sono fasi successive.
