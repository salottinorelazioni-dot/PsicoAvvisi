from unittest import TestCase
from institutional_careers import candidate,assessment
from scanner import Crawler
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch

SRC={'id':'private-test','name':'Associazione test','province':'Salerno','sector':'Sanità',
     'url':'https://example.org/chi-siamo/lavora-con-noi','career_locations':{"Cava de' Tirreni":"Salerno"},
     'career_article_path':r'/lavora-con-noi/\d+-[a-z0-9-]+/?'}
SITE='https://example.org/lavora-con-noi/123-ricerca-di-uno-psicologo-cava-de-tirreni'
TITLE='Ricerca di uno psicologo – Cava de’ Tirreni'
BODY=TITLE+' Il centro cerca uno psicologo a Cava de’ Tirreni. Laurea in Psicologia e iscrizione all’Albo. Inviare la propria candidatura entro il 31/12/2099. Compenso orario: 20 euro all’ora.'

class CareerTests(TestCase):
    def test_scoped_discovery(self):
        self.assertTrue(candidate(TITLE,SITE,SRC))
        self.assertTrue(candidate('Leggi di più',SITE,SRC))
        self.assertIsNone(candidate('Ricerca di psicologo Roma','https://example.org/lavora-con-noi/321-ricerca-psicologo-roma',SRC))
        self.assertIsNone(candidate(TITLE,'https://other.example/lavora-con-noi/321-ricerca-psicologo-cava-de-tirreni',SRC))
        self.assertEqual(assessment(TITLE,BODY,SRC)[0],'Salerno')
        self.assertIsNone(assessment(TITLE,'Servizio psicologico in città, prenotare una visita',SRC))
        self.assertIsNone(assessment(TITLE,BODY+' Ricerca conclusa',SRC))
        self.assertIsNone(assessment('Ricerca di uno psicologo Roma',BODY,SRC))
    def test_integration_only_local_article(self):
        c=Crawler()
        def fake(url,**kwargs):
            if url==SRC['url']:
                return ('html','Pagina nazionale',[(TITLE,SITE),('Ricerca di psicologo Roma','https://example.org/lavora-con-noi/900-ricerca-psicologo-roma')],url)
            self.assertEqual(url,SITE)
            c.career_headings[url]=TITLE
            return ('html',BODY,[],url)
        with patch.object(c,'get',side_effect=fake):
            rows,diag=c.scan(SRC)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['province'],'Salerno')
        self.assertEqual(rows[0]['deadline'],'2099-12-31')
        self.assertEqual(rows[0]['recruitment_evidence']['kind'],'document')

class StructuredVacancyTests(TestCase):
    def test_scoped_table_and_integration(self):
        from institutional_careers import vacancy_table, vacancy_scope
        from bs4 import BeautifulSoup
        src={'id':'less-test','name':'Ente','province':'Napoli','sector':'Enti pubblici','url':'https://www.less.example/category/avvisi/','vacancy_article_path':r'/20\d{2}/\d{2}/\d{2}/[a-z0-9-]+/?'}
        url='https://www.less.example/2099/12/16/selezione-psicologo/'
        title='Selezione comparativa per il conferimento di un incarico di Psicologo/a per il progetto Genitori'
        html='<article><h1>'+title+'</h1><table><tr><th>Ruolo</th><td>Psicologa/o</td></tr><tr><th>Sede di lavoro</th><td>Giugliano in Campania (NA)</td></tr><tr><th>Contratto di lavoro</th><td>Contratto di collaborazione autonoma professionale</td></tr><tr><th>Costo orario</th><td>25,00 euro l’ora</td></tr><tr><th>Scadenza candidature</th><td>30/12/2099</td></tr></table><h2>Modalità di presentazione della domanda</h2><p>Per candidarsi inviare il curriculum vitae. Laurea Magistrale in Psicologia (LM-51).</p></article>'
        entry=vacancy_table(BeautifulSoup(html,'html.parser').article,url,src)
        self.assertEqual(entry['province'],'Napoli')
        # Real Elementor layout: the first article is a related preview, not
        # the substantive vacancy. A separate post-title/post-content wrapper
        # supplies the exact current notice, without sidebar dates/requirements.
        elementor=BeautifulSoup('<div class="elementor-location-single"><div class="elementor-widget-theme-post-title"><h1>'+title+'</h1></div><div class="elementor-widget-theme-post-content">'+html.split('</h1>')[1].replace('</article>','')+'</div><article><h3>Altra selezione</h3>Scadenza 10/01/2099</article></div>','html.parser')
        body,heading=vacancy_scope(elementor,elementor.select_one('article'))
        self.assertEqual(vacancy_table(body,url,src,heading),entry)
        self.assertNotIn('Altra selezione',body.get_text())
        for invalid in (html.replace('(NA)','(RM)'),html.replace('30/12/2099','31/02/2099'),html.replace('Psicologa/o','Educatore'),html.replace('Scadenza candidature','Fine progetto')):
            self.assertIsNone(vacancy_table(BeautifulSoup(invalid,'html.parser').article,url,src))
        c=Crawler();self.addCleanup(c.session.close)
        def fake(target,**options):
            if target==src['url']:return ('html','Archivio',[(title,url)],target)
            self.assertEqual(target,url)
            c.vacancy_entries[url]=entry
            return ('html',' '.join(BeautifulSoup(html,'html.parser').stripped_strings),[],url)
        with patch.object(c,'get',side_effect=fake):rows,diag=c.scan(src)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['deadline'],'2099-12-30')
        self.assertTrue(any(x['amount']==25 for x in rows[0]['hourly_rates']))
        self.assertEqual(rows[0]['province'],'Napoli')


class TeamtailorCareerTests(TestCase):
    def test_role_location_and_application_from_original(self):
        from institutional_careers import career_pagination
        src={'url':'https://irfid.example/jobs','career_teamtailor':True,'career_locations':{'Ottaviano (NA)':'Napoli'},'career_article_path':r'/jobs/\d+-[a-z0-9-]+/?'}
        url='https://irfid.example/jobs/123-docente-formatore-psicoterapeuta'
        title='DOCENTE/FORMATORE PSICOTERAPEUTA'
        body='Candidati per questo ruolo. Siamo alla ricerca di 1 DOCENTE/FORMATORE. Sede: Ottaviano (NA).'
        self.assertEqual(candidate(title,url,src),title)
        self.assertTrue(candidate('Leggi',url,src))
        self.assertEqual(assessment(title,body,src)[0],'Napoli')
        self.assertIsNone(assessment(title,body.replace('Ottaviano (NA)','Roma'),src))
        self.assertIsNone(assessment(title,body.replace('Candidati per questo ruolo','Contattaci'),src))
        self.assertIsNone(assessment(title,body+' Posizione chiusa',src))
        self.assertIsNone(candidate(title,url.replace('irfid.example','other.example'),src))
        self.assertIsNone(candidate('Fisioterapista','https://irfid.example/jobs/123-fisioterapista',src))
        self.assertTrue(career_pagination('https://irfid.example/jobs/show_more?page=2',src))
        self.assertFalse(career_pagination('https://irfid.example/jobs?page=99',src))
        self.assertFalse(career_pagination('https://evil.example/jobs?page=2',src))

    def test_seed_references_are_bounded_and_same_host(self):
        from institutional_careers import career_seed_urls
        src={'url':'https://irfid.example/jobs','career_teamtailor':True,'career_article_path':r'/jobs/\d+-[a-z0-9-]+/?',
             'career_seed_references':[{'url':'https://irfid.example/jobs/123-psicologo','observed_on':'2026-12-21'},
                                       {'url':'https://other.example/jobs/123-psicologo','observed_on':'2026-12-21'},
                                       {'url':'https://irfid.example/jobs/456-psicologo','observed_on':'2026-12-01'}]}
        self.assertEqual(career_seed_urls(src,'2026-12-22'),['https://irfid.example/jobs/123-psicologo'])
        self.assertEqual(career_seed_urls(src,'2027-01-06'),[])

    def test_irfid_last_page_and_requirements(self):
        from institutional_careers import career_page_url
        base='https://irfid.example/jobs'
        src=dict(SRC,url=base,career_teamtailor=True,career_locations={'Ottaviano':'Napoli'},
                 career_article_path=r'/jobs/\d+-[a-z0-9-]+/?')
        more=base+'/show_more?page=3&page=4'
        self.assertEqual(career_page_url(more,src),base+'?page=4')
        for bad in ('?page=3&page=6','?page=3&page=4&next=x','?page=4&page=3'):
            self.assertIsNone(career_page_url(base+'/show_more'+bad,src))
        roles={
            '7246773':('Docente esperto in psicoterapia corporea','Siano psicoterapeuti'),
            '7050255':('Docente psicoterapia del sonno','Specializzazione in psicoterapia'),
            '6819094':('Docente/Formatore corso M-CHAT','Siano psicologi'),
            '6649077':('Docente psicologo dipendenze digitali','Siano psicologi'),
            '6496476':('Docente psicoterapeuta','Siano psicoterapeuti'),
        }
        body='Candidati subito! Siamo alla ricerca di 1 docente. Requisiti: {}. Sede: Ottaviano (NA)'
        self.assertIsNone(assessment('Docente di psicoterapia',body.format('Corso destinato a psicologi'),src))
        jobs={base+'/'+key+'-docente':value for key,value in roles.items()}
        links=[(v[0],k) for k,v in jobs.items()]
        def fake(url,**kwargs):
            if url in jobs:
                title,qualification=jobs[url]
                c.career_headings[url]=title
                return 'html',body.format(qualification),[],url
            pages={base:[('Mostra ancora',base+'?page=3')]+links[:1],
                   base+'?page=3':links[:1]+continuation,base+'?page=4':links[1:]}
            return 'html','5 offerte (di 5)',pages[url],url
        for continuation,expected,status in [([('Mostra ancora',more)],5,'ok'),([],1,'partial')]:
            c=Crawler()
            with patch.object(c,'get',side_effect=fake):
                rows,diag=c.scan(src)
            self.assertEqual(diag['status'],status,diag)
            self.assertEqual(diag['acquisition']['career_listed'],expected)
            self.assertEqual({row['url'] for row in rows},set(list(jobs)[:expected]))
            self.assertTrue(all(not row.get('deadline') for row in rows))
