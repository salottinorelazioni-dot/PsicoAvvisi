from datetime import datetime
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from zoneinfo import ZoneInfo
from dedup import notice_id
from scanner import Crawler
from institutional_portals import INPA_SITEMAP, INPA_DISCOVERY_FEED, inpa_discovery_entries, inpa_principal_candidates, pending_entries
from institutional_review import apply_reviewed_inpa
from institutional_catalog import catalog
from positions import counted_recruitment_scope
from validity import set_status

URL='https://www.inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/?concorso_id=42311d40cccd4addbaf0f91117302aeb'
PDF='https://portale.inpa.gov.it/api/media/66ca0726-5684-41d3-b412-b4e72aeec339'
TITLE='Avviso pubblico di selezione per esami per l’assunzione di n. 4 unità di personale da destinare al Centro Famiglia'
# Independently authored regression fixture representing the official layout;
# not part of the training or independent holdout corpus.
LAYOUT='''Avviso pubblico di selezione
È indetta una procedura selettiva per l’assunzione di n. 4 unità di personale
con contratto a tempo determinato (36 mesi) e parziale (18h), nei profili professionali seguenti:
2. Funzionario psicologo;
1. Funzionario mediatore familiare;
1. Funzionario educatore professionale.
1.1 FUNZIONARIO PSICOLOGO
Interventi di sostegno psicologico.
1.2 FUNZIONARIO EDUCATORE PROFESSIONALE
Educazione.
1.3 FUNZIONARIO MEDIATORE FAMILIARE
Mediazione.
Art. 2
Requisiti specifici per ciascun profilo
A) FUNZIONARIO PSICOLOGO
Laurea magistrale in Psicologia, classe LM-51. Iscrizione all’Albo professionale degli Psicologi.
B) FUNZIONARIO EDUCATORE PROFESSIONALE
Laurea L-19.
C) FUNZIONARIO MEDIATORE FAMILIARE
Diploma specifico.
Art. 4
La domanda di partecipazione deve essere trasmessa entro il 27 dicembre 2099 alle ore 23:59.
'''
SOURCE={'id':'inpa','sector':'Enti pubblici','name':'inPA','province':'Campania','url':'https://www.inpa.gov.it/bandi-e-avvisi/','active_recheck_limit':6}

class RecoveryTests(TestCase):
    def test_selects_labelled_official_principal_not_forms_or_other_hosts(self):
        self.assertEqual(inpa_principal_candidates([
            ('Allegato A) Concorso centro famiglia.pdf',PDF),
            ('Determina approvazione bando.pdf','https://portale.inpa.gov.it/api/media/'+'a'*36),
            ('Domanda di partecipazione.pdf','https://portale.inpa.gov.it/api/media/'+'b'*36),
            ('Bando.pdf','https://unrelated.example/bando.pdf'),
        ]),[PDF])

    def test_feed_validates_region_date_and_official_id(self):
        import csv,io
        buffer=io.StringIO()
        out=csv.DictWriter(buffer,fieldnames=['id','titolo','regioni','scadenza','aggiornato_inpa','url_inpa'])
        out.writeheader()
        base={'id':URL.split('=')[-1],'titolo':TITLE,'regioni':'Campania','scadenza':'2099-12-27T23:59',
              'aggiornato_inpa':'2026-12-18T12:00:00Z','url_inpa':URL}
        out.writerow(base)
        out.writerow({**base,'id':'1'*32,'url_inpa':URL})
        out.writerow({**base,'url_inpa':'https://external.example/?concorso_id='+base['id']})
        out.writerow({**base,'regioni':'Lazio'})
        self.assertEqual(list(inpa_discovery_entries(buffer.getvalue().encode(),'2026-12-18')),[URL])

    def test_feed_recovers_missing_sitemap_url_but_not_unverified_facts(self):
        crawler=Crawler()
        self.addCleanup(crawler.session.close)
        crawler.inpa_metadata[URL]={'campania':True,'closed':False,'title':TITLE,'name':'Ente','province':'Salerno','closing':'27 Dicembre 2099 23:59'}
        crawler.document_layout[PDF]=LAYOUT
        crawler.pdf_hashes[PDF]='a'*64
        calls=[]
        def get(target,**options):
            calls.append(target)
            if target==INPA_SITEMAP:return ('inpa_sitemap','',{},target)
            if target==INPA_DISCOVERY_FEED:return ('inpa_discovery','',{URL:{'title':TITLE,'closing':'2099-12-27','revision':'1'}},target)
            if target==URL:return ('html',TITLE,[('Allegato A) Concorso centro famiglia.pdf',PDF)],target)
            raise RuntimeError('robots.txt: accesso non consentito')
        with patch.object(crawler,'get',side_effect=get):
            rows,diag=crawler.scan({**SOURCE,'discovery_feed':INPA_DISCOVERY_FEED})
        self.assertIn(URL,calls)
        self.assertFalse(rows)
        self.assertEqual(diag['inpa_unresolved'][0]['url'],URL)
        self.assertEqual(diag['acquisition']['inpa_feed_regional_leads'],1)

    def test_oldest_entries_get_reserved_slots(self):
        entries={str(i):str(100-i) for i in range(100)}
        batch,_,_=pending_entries(entries,{},12,fair=True)
        self.assertEqual(len(batch),12)
        self.assertIn('99',batch)
        self.assertIn('0',batch)

    def test_counts_are_per_role_and_not_total(self):
        roles,_=counted_recruitment_scope(PDF,LAYOUT)
        self.assertEqual(len(roles),1)
        self.assertEqual(roles[0]['document_evidence']['positions']['value'],2)
        self.assertIn('Psicologia',roles[0]['document_evidence']['degree']['value'])
        self.assertEqual(roles[0]['deadline'],'2099-12-27')
        self.assertEqual(roles[0]['notice_details']['weekly'][0]['hours'],18)
        self.assertIsNone(counted_recruitment_scope(PDF,LAYOUT.replace('n. 4 unità','n. 9 unità')))

    def scan(self, blocked=False):
        crawler=Crawler()
        self.addCleanup(crawler.session.close)
        crawler.inpa_metadata[URL]={'campania':True,'closed':False,'title':TITLE,'name':'Azienda Speciale Sele Inclusione','province':'Salerno','closing':'27 Dicembre 2099 23:59'}
        crawler.document_layout[PDF]=LAYOUT
        crawler.pdf_hashes[PDF]='a'*64
        def get(target,**options):
            if target==INPA_SITEMAP:return ('inpa_sitemap','',{URL:'1'},target)
            if target==URL:return ('html',TITLE,[('Allegato A) Concorso centro famiglia.pdf',PDF)],target)
            if blocked:raise RuntimeError('robots.txt: accesso non consentito')
            return ('pdf',' '.join(LAYOUT.split()),[],target)
        with patch.object(crawler,'get',side_effect=get):
            return crawler.scan(SOURCE)

    def test_recovers_generic_title_through_official_document(self):
        rows,diag=self.scan()
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['document_evidence']['positions']['value'],2)
        self.assertEqual(rows[0]['primary_document_url'],PDF)
        self.assertEqual(diag['acquisition']['inpa_principal_read'],1)

    def test_blocked_document_stays_pending_and_not_verified(self):
        rows,diag=self.scan(True)
        self.assertFalse(rows)
        self.assertEqual(diag['acquisition']['pending'],1)
        self.assertEqual(diag['portal_checkpoint'][URL]['failures'],1)
        self.assertEqual(diag['inpa_unresolved'][0]['url'],URL)

    def test_review_seed_is_exact_and_expires_as_expected(self):
        rows=apply_reviewed_inpa([],'2026-12-18')
        self.assertEqual(rows[0]['url'],URL)
        self.assertEqual(rows[0]['manual_review']['reviewed_on'],'2026-12-18')
        self.assertEqual(set_status(rows[0],'2026-12-18','other')['status'],'scadenza rilevata')
        self.assertEqual(set_status(rows[0],'2026-12-19','other')['status'],'da ricontrollare')
        self.assertEqual(set_status(rows[0],'2026-12-28','other')['status'],'scaduto')
        self.assertEqual(len(apply_reviewed_inpa(rows,'2026-12-18')),1)
        self.assertEqual(apply_reviewed_inpa([],'2026-12-19'),[])

    def test_catalogue_keeps_notices_without_full_diagnostics(self):
        compact=catalog({'notices':[{'id':'1'}],'sources':[{'status':'ok'},{'status':'partial','errors':['large']}],'last_scan':'2026-12-18'})
        self.assertEqual(compact['source_summary'],{'total':2,'ok':1})
        self.assertEqual(compact['sources'],[])
        self.assertEqual(compact['notices'],[{'id':'1'}])
