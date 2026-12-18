from datetime import date
from unittest import TestCase
from unittest.mock import patch, Mock
from institutional_audit import audit,load_audit
from institutional_careers import candidate,assessment
from scanner import Crawler

SRC={'id':'coop-test','name':'Cooperativa locale','province':'Campania','sector':'Terzo settore',
     'url':'https://example.org/lavora-con-noi/','career_local_issuer':True,
     'career_article_path':r'/avviso-selezione-personale(?:-[a-z0-9-]+)?/?'}
URL='https://example.org/avviso-selezione-personale-2/'
TITLE='Avviso selezione personale'
BODY='Avviso selezione personale. La cooperativa seleziona psicologi per servizi territoriali. Laurea magistrale in Psicologia e iscrizione all’Albo. Per candidarsi invia CV e lettera di presentazione.'

class AuditTests(TestCase):
    def test_generic_local_career_safe_and_unknown_deadline(self):
        self.assertTrue(candidate('Leggi l’annuncio',URL,SRC))
        self.assertFalse(candidate('Leggi l’annuncio','https://other.example/avviso-selezione-personale-2/',SRC))
        self.assertEqual(assessment(TITLE,BODY,SRC)[0],'Campania')
        self.assertIsNone(assessment(TITLE,BODY.replace('seleziona psicologi','seleziona educatori'),SRC))
        self.assertIsNone(assessment(TITLE,BODY+' Ricerca conclusa',SRC))
        self.assertIsNone(assessment(TITLE,'Candidatura spontanea per psicologi. Laurea in psicologia. Invia CV.',SRC))
        c=Crawler();self.addCleanup(c.session.close)
        def fake(target,**options):
            if target==SRC['url']:return ('html','Archivio', [('Leggi l’annuncio',URL)],target)
            self.assertEqual(target,URL)
            c.career_headings[URL]=TITLE
            return ('html',BODY,[],target)
        with patch.object(c,'get',side_effect=fake):
            rows,diag=c.scan(SRC)
        self.assertEqual(len(rows),1)
        self.assertTrue(rows[0]['career_workplace_unconfirmed'])
        self.assertIn('sede da confermare',rows[0]['title'])
        self.assertIsNone(rows[0]['deadline'])
        self.assertEqual(rows[0]['province'],'Campania')
    def test_comparison_and_safe_expiring_indexed_lead(self):
        snapshot=load_audit();item=snapshot['observations'][2]
        data={'notices':[],'sources':[{'id':item['source_id'],'pages':0,'acquisition':{'acquisition_robots_unavailable':1}}]}
        result,leads=audit(data,snapshot,date(2026,12,18))
        self.assertEqual(result['sample_size'],4)
        self.assertEqual(result['checks'][2]['state'],'source_unreachable')
        self.assertEqual(len(leads),1)
        self.assertEqual(leads[0]['kind'],'indexed_official')
        self.assertEqual(data['notices'],[])
        self.assertEqual(audit(data,snapshot,date(2026,12,20))[1],[])
        data['notices']=[{'url':item['url'],'deadline':'2026-12-31','status':'scadenza rilevata','deadline_document_read':True}]
        result,leads=audit(data,snapshot,date(2026,12,18))
        self.assertEqual((result['present'],result['verified'],leads),(1,1,[]))
    def test_no_indexed_lead_on_unrelated_errors(self):
        snapshot=load_audit();item=snapshot['observations'][2]
        data={'sources':[{'id':item['source_id'],'pages':0,'acquisition':{'acquisition_robots_denied':1}}]}
        self.assertEqual(audit(data,snapshot,date(2026,12,18))[1],[])

    def test_wordpress_title_inside_article_header_survives_cleanup(self):
        c=Crawler();self.addCleanup(c.session.close);c.career_mode=True;c.career_local_issuer=True;c.career_headings={}
        html=f'<main><header><h1>{TITLE}</h1></header><article><header><h2>{TITLE}</h2></header><p>{BODY}</p><aside>Altra selezione</aside></article></main>'
        response=Mock();response.status_code=200;response.is_redirect=False
        response.headers={'Content-Type':'text/html'};response.iter_content.return_value=[html.encode()]
        response.__enter__=lambda self:self;response.__exit__=lambda self,*args:None
        with patch.object(c,'allowed',return_value=True),patch.object(c,'wait_for_host',return_value=True),patch.object(c.session,'get',return_value=response):
            kind,body,links,actual=c.get(URL)
        self.assertEqual(c.career_headings[URL],TITLE)
        self.assertNotIn('Altra selezione',body)
        self.assertTrue(assessment(c.career_headings[URL],body,SRC))
