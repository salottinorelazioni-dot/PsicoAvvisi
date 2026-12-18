from unittest import TestCase
from unittest.mock import patch, Mock
from school_recovery import configure,select_probe,summarize
from scanner import Crawler


def source(id,code,province,primary,kind='statali'):
    return {'id':id,'name':id,'sector':'Scuole','province':province,'url':primary,
            'schools':[{'code':code,'institution_code':code,'kind':kind}]}


class RecoveryTests(TestCase):
    def setUp(self):
        self.camp=source('camp','NAIC000001','Napoli','https://old.edu.it/')
        self.lazio=source('lazio','RMIC000002','Roma','')
        self.directory={'groups':[self.camp,self.lazio],
                        'ipa':{'sites':{'NAIC000001':'https://new.edu.it/','RMIC000002':'https://roma.edu.it/'}}}
    def test_exact_code_secondary_and_restoration(self):
        rows=configure([dict(self.camp),dict(self.lazio)],self.directory)
        self.assertEqual(rows[0]['alternate_start_urls'],['https://new.edu.it/'])
        self.assertEqual(rows[1]['url'],'https://roma.edu.it/')
        self.assertEqual(rows[1]['ipa_recovery']['kind'],'restored')
        self.assertEqual(rows[0]['ipa_recovery']['institution_code'],'NAIC000001')
        # Independent district source with same hostname invalidates link.
        stranger=source('stranger','SAIC000003','Salerno','https://new.edu.it/')
        self.assertNotIn('ipa_recovery',configure([dict(self.camp),stranger],self.directory)[0])
    def test_ambiguous_stale_wrong_region_and_shared_host(self):
        for sites in [
            {'NAIC000001':'https://new.edu.it/','SAIC000009':'https://new.edu.it/'},
            {'NAIC000001':'https://new.edu.it/other-school/'},
            {'NAIC000001':'https://old.gov.it/'},
            {'NAIC000001':'http://new.edu.it/'},
            {'NAIC000001':'https://www.old.edu.it/'},
        ]:
            self.assertNotIn('ipa_recovery',configure([dict(self.camp)],{**self.directory,'ipa':{'sites':sites}})[0])
        self.assertNotIn('ipa_recovery',configure([dict(self.camp,province='Roma')],self.directory)[0])
        self.assertNotIn('ipa_recovery',configure([dict(self.camp)],{**self.directory,'ipa':{'error':'unavailable'}})[0])
        private=source('camp','NAIC000001','Napoli','https://old.edu.it/',kind='paritarie')
        self.assertNotIn('ipa_recovery',configure([dict(private)],{**self.directory,'groups':[private]})[0])
    def test_bounded_probe_and_metrics(self):
        rows=configure([dict(self.camp),dict(self.lazio)],self.directory)
        self.assertEqual({s['id'] for s in select_probe(rows,[],2)},{'camp','lazio'})
        diagnostics=[{'id':'camp','ipa_recovery':rows[0]['ipa_recovery'],'acquisition':{'ipa_route_attempted':1,'ipa_route_reached':1},'matches':2}]
        self.assertEqual([s['id'] for s in select_probe(rows,diagnostics,2)],['lazio'])
        self.assertEqual(summarize(rows,diagnostics)['Campania'],{'configured':1,'restored_urls':0,'attempted':1,'reached':1,'source_recovered':1,'source_matches':2})
        self.assertEqual(summarize(rows,diagnostics)['Lazio']['attempted'],0)
    def test_scanner_alternate_and_unrelated_redirect(self):
        row=configure([dict(self.camp)],self.directory)[0]
        for redirect in (False,True):
            c=Crawler();self.addCleanup(c.session.close)
            def fake(url,**kwargs):
                if url==row['url']:raise RuntimeError('primary unavailable')
                self.assertEqual(url,row['ipa_recovery']['url'])
                return ('html','Pagina istituzionale',[],'https://other.example/' if redirect else 'https://www.new.edu.it/')
            with patch.object(c,'get',side_effect=fake):
                matches,diag=c.scan(row)
            self.assertEqual(matches,[])
            self.assertEqual(diag['acquisition'].get('ipa_route_attempted'),1)
            self.assertEqual(diag['acquisition'].get('ipa_route_reached',0),0 if redirect else 1)
    def test_school_elementor_current_notice_only(self):
        c=Crawler();self.addCleanup(c.session.close);c.school_mode=True
        url='https://test.edu.it/selezione'
        body=b"""<div class="elementor-location-single"><article><h3>Altra selezione</h3><a href="/other.pdf">Bando</a></article>
          <div class="elementor-widget-theme-post-title"><h1>Avviso selezione psicologo</h1></div>
          <div class="elementor-widget-theme-post-content"><p>Candidature entro 31/12/2099</p><a href="/bando.pdf">Bando</a>
          <aside><a href="/related.pdf">Bando</a></aside></div></div>"""
        response=Mock();response.status_code=200;response.is_redirect=False
        response.headers={'Content-Type':'text/html'};response.iter_content.return_value=[body]
        response.__enter__=lambda self:self;response.__exit__=lambda self,*args:None
        with patch.object(c,'allowed',return_value=True),patch.object(c,'wait_for_host',return_value=True),patch.object(c.session,'get',return_value=response):
            kind,text,links,actual=c.get(url)
        self.assertIn('Avviso selezione psicologo',text)
        self.assertNotIn('Altra selezione',text)
        self.assertEqual(links,[('Bando','https://test.edu.it/bando.pdf')])
        self.assertEqual(c.principal_links[url],{'https://test.edu.it/bando.pdf'})
