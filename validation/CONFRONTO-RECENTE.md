# Confronto PsicoAvvisi e Rivelio

Rilevazione del 9 dicembre 2026 alle 20:00 (Europe/Rome), con [cinque
riferimenti recenti](campania-recente-2026-12-09.json) e due controlli
negativi. Il campione comprende tre schede già osservate su Rivelio in
precedenza, l'avviso ASL Salerno e il concorso del Centro Famiglia di Sele
Inclusione, verificato sui documenti originali. Per due casi la presenza
su Rivelio rimane indeterminata attraverso le sole schede pubbliche.

| Misura | Esito |
| --- | ---: |
| Bandi pertinenti presenti nell’archivio | 4 su 5 |
| Riscontri condivisi su schede pubblicamente osservate su Rivelio | 3 su 3 |
| Controlli negativi segnalati | 0 su 2 |
| Duplicati sui riferimenti ritrovati | 0 su 4 |
| Scadenze univoche corrette tra i riferimenti ritrovati | 2 su 2 |
| Conflitti di data documentati e conservati | 2 su 2 |
| Compensi corretti tra i casi misurabili | 2 su 3 |
| Candidature verificate e ancora aperte alle 20:00 | 0 |

Il campione mirato permette di riprodurre le verifiche sui singoli casi.
La copertura stimata dipende dalla selezione: la [serie storica](RIFERIMENTI.md)
continua a misurare un insieme indipendente e più ampio. Tre schede comuni
sono insufficienti per una conclusione sulla parità tra le piattaforme.

Il concorso per due funzionari psicologi di Sele Inclusione era aperto
fino al 27 dicembre alle 23:59 su inPA. I requisiti comparivano soltanto
nel PDF. Il portale allegati di inPA vieta la scansione con il proprio
robots.txt e la fonte locale usava un altro albo con accesso negato al
crawler. La scheda inPA di questo concorso era ancora fuori dalle pagine
lette dal crawler. L’avviso ASL Salerno era nell’archivio con la scadenza
corretta e con stato «da ricontrollare» dopo l’ultimo passaggio.

L'ultimo aggiornamento mirato ha consultato sei fonti, con 78 richieste
in 57,3 secondi. L'archivio contiene 636 fonti con almeno una pagina letta
su 2.875. La durata dell’ultima scansione regionale completa non era
registrata. La prova è stata pubblicata con runner GitHub pubblici
standard e costo operativo di 0 €.

```sh
python benchmark.py site/data.json validation/campania-riferimenti-2026-12-09.json > /tmp/psico-storico.json
python compare_coverage.py site/data.json validation/campania-recente-2026-12-09.json --historical /tmp/psico-storico.json
```
