import unittest
from unittest.mock import Mock, patch

from scanner import Crawler, notice_id
from validity import semantic_review_current, set_status


class DeadlineSourceGuardTests(unittest.TestCase):
    def setUp(self):
        self.base='https://scuola.example.it/albo'
        self.page='https://scuola.example.it/bandi/selezione'
        self.pdf='https://scuola.example.it/public/avviso.pdf'
        self.src={'id':'test','name':'Scuola','province':'Napoli','sector':'Scuole',
                  'url':self.base,'semantic_pilot':True}
        self.title='Avviso di selezione per psicologo'
        self.generic='Concorso pubblico per il Centro Famiglia'
        self.expired='Candidature entro e non oltre le ore 12,00 del 03/03/2026.'

    def crawler(self, model=None):
        crawl=Crawler(10,semantic=model)
        self.addCleanup(crawl.session.close)
        return crawl

    def test_denied_pdf_is_not_mistaken_for_reviewable_deadline(self):
        model=Mock()
        crawler=self.crawler(model)

        def get(url):
            if url==self.base:
                return ('html','',[(self.title,self.pdf)],url)
            raise RuntimeError('robots.txt: accesso non consentito')

        with patch.object(crawler,'get',side_effect=get):
            rows,diag=crawler.scan(self.src)
        self.assertEqual(len(rows),1)
        self.assertEqual(set_status(rows[0],'2026-12-09','now')['status'],'documento da acquisire')
        self.assertEqual(diag['acquisition']['detail_errors'],1)
        model.assess.assert_not_called()

    def test_known_expired_notice_does_not_return_to_review_when_pdf_becomes_unavailable(self):
        crawl=self.crawler()
        identifier=notice_id(self.src['id'],self.pdf)
        prior={'id':identifier,'validity_version':2,'deadline':'2026-03-03',
               'deadline_source':self.pdf,'deadline_evidence':self.expired,
               'notice_details':{'deadline_time':'12:00'}}

        def get(url):
            if url==self.base:
                return ('html','',[(self.title,self.pdf)],url)
            raise RuntimeError('PDF temporaneamente indisponibile')

        with patch.object(crawl,'get',side_effect=get):
            rows,_=crawl.scan(self.src,{identifier:prior})
        self.assertEqual(set_status(rows[0],'2026-12-09','now')['status'],'scaduto')
        self.assertEqual(rows[0]['notice_details']['deadline_time'],'12:00')

    def test_official_linked_notice_page_can_establish_deadline_with_inaccessible_pdf(self):
        crawl=self.crawler()
        html=f'<article><h1>{self.title}</h1><p>{self.expired}</p><a href="{self.pdf}">Bando</a></article>'

        def requests(url,**kwargs):
            if url==self.pdf:
                raise RuntimeError('robots.txt: accesso non consentito')
            body=html if url==self.page else f'<main><a href="{self.page}">{self.title}</a></main>'
            response=Mock(status_code=200,is_redirect=False,headers={'Content-Type':'text/html'})
            response.iter_content.return_value=iter([body.encode()])
            ctx=Mock()
            ctx.__enter__=Mock(return_value=response)
            ctx.__exit__=Mock(return_value=False)
            return ctx

        with patch.object(crawl,'allowed',return_value=True), patch.object(crawl,'wait_for_host',return_value=True), \
             patch.object(crawl.session,'get',side_effect=requests):
            rows,_=crawl.scan(self.src)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['deadline_source'],self.page)
        self.assertEqual(rows[0]['primary_document_url'],self.pdf)
        self.assertEqual(set_status(rows[0],'2026-12-09','now')['status'],'scaduto')

    def test_expired_evidence_blocks_ai_even_when_another_authoritative_part_has_no_date(self):
        model=Mock()
        crawl=self.crawler(model)
        responses={
            self.base:('html','',[(self.generic,self.page)],self.base),
            self.page:('html','Requisiti di accesso: colloqui di ascolto e sostegno relazionale.',
                       [('Bando',self.pdf)],self.page),
            self.pdf:('pdf',self.expired,[],self.pdf),
        }
        with patch.object(crawl,'get',side_effect=responses.__getitem__):
            _,diag=crawl.scan(self.src)
        self.assertNotIn('semantic_reviews',diag)
        self.assertFalse(semantic_review_current({'deadline_document_read':True,
                         'deadline_conflicts':[{'date':'2026-03-03'},{'date':'2026-03-05'}]},'2026-12-09'))
        self.assertFalse(semantic_review_current({'deadline':'2027-01-03'},'2026-12-09'))
        model.assess.assert_not_called()
