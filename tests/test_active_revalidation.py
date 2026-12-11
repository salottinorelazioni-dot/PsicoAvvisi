import hashlib
import unittest
from unittest.mock import Mock, patch

from bs4 import BeautifulSoup

from dedup import notice_id
from institutional_portals import INPA_SITEMAP, inpa_metadata, pending_entries
from scanner import Crawler, FILTER_VERSION, SMART_VALIDATOR_VERSION
from validity import set_status


class ActiveRevalidationTests(unittest.TestCase):
    def setUp(self):
        self.base='https://ente.example.it/albo'
        self.pdf='https://ente.example.it/documento'
        self.title='Concorso pubblico per psicologo'
        self.source={'id':'ente','name':'Ente','province':'Salerno','sector':'Sanità',
                     'url':self.base,'revalidate_pdf':True}
        self.body=b'%PDF-1.6 original'
        self.sha=hashlib.sha256(self.body).hexdigest()
        self.id=notice_id(self.source['id'],self.pdf)
        self.row={'id':self.id,'source_id':'ente','url':self.pdf,'title':self.title,
                  'documents':[self.pdf],'primary_document_url':self.pdf,'primary_hashes':[self.sha],
                  'validity_version':2,'filter_version':FILTER_VERSION,'positions_version':1,'smart_validator_version':SMART_VALIDATOR_VERSION,
                  'deadline':'2099-12-16','deadline_evidence':'Candidature entro 16 dicembre 2099',
                  'deadline_source':self.pdf}

    def crawler(self):
        crawler=Crawler()
        self.addCleanup(crawler.session.close)
        return crawler

    def test_hash_revalidates_current_document_without_ocr(self):
        crawl=self.crawler()
        response=Mock(status_code=200,is_redirect=False,headers={'Content-Type':'application/pdf'})
        response.iter_content.return_value=iter([self.body])
        with patch.object(crawl,'allowed',return_value=True), patch.object(crawl,'wait_for_host',return_value=True), \
             patch.object(crawl.session,'get') as request, patch('scanner.extract_document') as extract:
            request.return_value.__enter__.return_value=response
            self.assertEqual(crawl.get(self.pdf,expected_hash=self.sha)[0],'unchanged')
            extract.assert_not_called()
            response.iter_content.return_value=iter([self.body+b'changed'])
            extract.return_value=('pdf','contenuto cambiato')
            self.assertEqual(crawl.get(self.pdf,expected_hash=self.sha)[1],'contenuto cambiato')
            extract.assert_called_once()

    def test_refresh_uses_listing_title_and_carries_only_matching_evidence(self):
        crawl=self.crawler()
        def fetch(url,**options):
            if url==self.base:
                return ('html','',[(self.title,self.pdf)],url)
            self.assertEqual(options,{'expected_hash':self.sha})
            return ('unchanged','',[],url)
        with patch.object(crawl,'get',side_effect=fetch):
            rows,diag=crawl.scan(self.source,{self.id:self.row})
        self.assertEqual(rows,[self.row])
        self.assertEqual(diag['acquisition']['reverified_pdf'],1)
        with patch.object(crawl,'get',return_value=('html','',[],self.base)) as get:
            rows,diag=crawl.scan(self.source,{self.id:self.row})
        self.assertEqual(rows,[])
        get.assert_called_once_with(self.base)

    def test_cached_specialty_preserves_extended_ocr_for_next_document(self):
        base='https://www.aslsalerno.it/albo'
        old_url='https://www.aslsalerno.it/files/first.pdf'
        new_url='https://www.aslsalerno.it/files/next.pdf'
        old_title='Avviso pubblicazione incarichi specialistica ambulatoriale'
        new_title=old_title+' nuovi'
        source={**self.source,'id':'asl-salerno','url':base}
        identifier=notice_id('asl-salerno',old_url)
        prior={**self.row,'id':identifier,'source_id':'asl-salerno','title':old_title,'url':old_url,
               'documents':[old_url],'primary_document_url':old_url,'deadline_source':old_url}
        crawl=self.crawler()

        def fetch(url,**options):
            if url==base:
                return ('html','',[(new_title,new_url),(old_title,old_url)],url)
            if url==old_url:
                return ('unchanged','',[],url)
            self.assertEqual(crawl.extended_ocr_url,new_url)
            return ('pdf','',[],url)

        with patch.object(crawl,'get',side_effect=fetch):
            _,diag=crawl.scan(source,{identifier:prior})
        self.assertEqual(diag['acquisition']['reverified_pdf'],1)
        self.assertEqual(crawl.extended_ocr_url,new_url)

    def test_inpa_budget_preserves_new_entries_and_retries(self):
        entries=dict.fromkeys(('known','new','attempt','waiting'),'1')
        saved={'known':{'revision':'1','failures':0},'attempt':{'revision':'1','failures':1}}
        batch,_,pending=pending_entries(entries,saved,3,priority=['known','not-in-sitemap'])
        self.assertEqual(batch,['known','new','attempt'])
        self.assertEqual(pending,3)

    def test_inpa_rechecks_active_schemata_and_keeps_confirmed_closure(self):
        base='https://www.inpa.gov.it/bandi-e-avvisi/'
        item=base+'dettaglio-bando-avviso/?concorso_id=0000111122223333'
        source={'id':'inpa','name':'inPA','province':'Campania','sector':'Enti pubblici','url':base,
                'active_recheck_limit':6}
        crawl=self.crawler()
        identifier=notice_id('inpa',item)
        saved={**self.row,'id':identifier,'source_id':'inpa','url':item}
        markup=f'''<article><h1>{self.title}</h1>
          <p><span class="concorso-label">Area geografica:</span><span class="concorso-content">Campania</span></p>
          <p><span class="concorso-status">Sospesa</span></p></article>'''
        crawl.inpa_metadata[item]=inpa_metadata(BeautifulSoup(markup,'html.parser'))
        pages={INPA_SITEMAP:('inpa_sitemap','',{item:'1'},INPA_SITEMAP),item:('html','',[],item)}
        with patch.object(crawl,'get',side_effect=pages.__getitem__):
            rows,diag=crawl.scan(source,{identifier:saved},{item:{'revision':'1','failures':0}})
        self.assertEqual(diag['acquisition']['active_rechecked'],1)
        self.assertEqual(diag['acquisition']['pending'],0)
        self.assertEqual(set_status(rows[0],'2026-12-09','now')['status'],'sospeso')


    def test_old_validator_version_forces_full_revalidation(self):
        old={**self.row}
        old.pop("smart_validator_version")
        crawl=self.crawler()
        calls=[]
        def fetch(url,**options):
            calls.append((url,options))
            if url==self.base:return ("html","",[(self.title,self.pdf)],url)
            return ("pdf","Presentare domanda entro il 16 dicembre 2099.",[],url)
        with patch.object(crawl,"get",side_effect=fetch):
            rows,_=crawl.scan(self.source,{self.id:old})
        self.assertEqual(calls[-1],(self.pdf,{}))
        self.assertEqual(rows[0]["smart_validator_version"],SMART_VALIDATOR_VERSION)
