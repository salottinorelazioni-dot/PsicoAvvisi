# PIB 0.4 — primo lotto candidati holdout

12 candidati (6 positivi e 6 negativi provvisori), 4 documenti in quarantena. Le fonti sono state consultate il 10 dicembre 2026. Non sono esempi di addestramento e non sono ancora il test finale. Non eseguire alcun classificatore sul lotto.

La cattura mirata legge solo gli URL espliciti del registro e i redirect legittimi, rispettando robots.txt e crawl-delay come il crawler esistente. Limite 20 documenti e 80 richieste, nessuna ricerca regionale, nessuna pubblicazione. Conserva soltanto metadati e hash nei risultati CI. I PDF di graduatorie contengono dati personali: non ripubblicare originali o testo integrale.

Le famiglie universitarie e regionali sono provvisorie: verificare somiglianze con il corpus storico e tra candidati prima di ammetterli. La mobilità è un caso distinto, non un falso bando. Il manifest finale rimane separato e non congelato. Per materializzare i documenti in un ambiente privato: python -m pib.capture_candidates --local-corpus /percorso/privato. Verificare che gli hash non siano cambiati rispetto alla prima acquisizione.
