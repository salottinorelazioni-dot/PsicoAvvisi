import unittest
from scanner import Crawler, generic_fallback, GENERIC_LIMIT


class GenericReserve(unittest.TestCase):
    def run_listing(self, titles, body, sector='Sanità', adaptive=True):
        root='https://ente.example/'
        crawler=Crawler(40,adaptive=adaptive)
        links=[(t,root+str(i)) for i,t in enumerate(titles)]
        def get(url,**kwargs):
            self.assertTrue(url.startswith(root))
            crawler.count+=1
            if url==root:
                result=('html','Elenco',links,url)
            elif url.endswith('.pdf'):
                result=('pdf',body,[],url)
            else:
                result=('html','Scheda',[('Bando integrale',url+'.pdf')],url)
            crawler.cache[url]=result
            return result
        crawler.get=get
        return crawler.scan(dict(id='dev',url=root,name='Ente',sector=sector,province='NA'))

    def test_attachment_required(self):
        title='Avviso di mobilità in ambito nazionale'
        body='Avviso pubblico per la copertura di posti di dirigente sanitario psicologo. Requisito laurea in psicologia.'
        self.assertFalse(self.run_listing([title],body,adaptive=False)[0])
        self.assertFalse(self.run_listing([title],'Mobilità per infermieri')[0])
        rows,diag=self.run_listing([title],body)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['primary_document_url'],'https://ente.example/0.pdf')
        self.assertEqual(diag['acquisition']['documents_read'],1)

    def test_budget(self):
        rows,diag=self.run_listing(['Avviso di mobilità volontaria']*9,'Solo infermieri')
        self.assertEqual(diag['details'],GENERIC_LIMIT)
        self.assertFalse(rows)

    def test_sector_and_outcomes(self):
        self.assertTrue(generic_fallback('local','Selezione per esami per l’assunzione di n. 4 unità'))
        self.assertTrue(generic_fallback('university','Concorso pubblico per esami'))
        self.assertTrue(generic_fallback('school','Selezione per titoli per supporto alle famiglie'))
        self.assertFalse(generic_fallback('school','Concorso pubblico per esami'))
        self.assertFalse(generic_fallback('health','Graduatoria avviso di mobilità volontaria'))


    def test_generic_public_download_wrapper(self):
        root='https://ente.example/'
        page=root+'scheda'
        wrapper=root+'download'
        pdf=root+'bando.pdf'
        c=Crawler(40)
        requests=[]
        def get(url,**kwargs):
            requests.append(url)
            c.count+=1
            if url==root:
                result=('html','Elenco',[('Avviso di mobilità in ambito nazionale',page)],url)
            elif url==page:
                result=('html','Scheda',[],url)
                c.discovery_links[url]=[(0,'Bando integrale',wrapper)]
                c.content_link_count[url]=1
            elif url==wrapper:
                result=('html','Scarica',[],url)
                c.discovery_links[url]=[(0,'Bando integrale',pdf)]
                c.content_link_count[url]=1
            elif url==pdf:
                result=('pdf','Avviso pubblico per la copertura di posti di dirigente sanitario psicologo. Requisito laurea in psicologia.',[],url)
            else:
                self.fail(url)
            c.cache[url]=result
            return result
        c.get=get
        rows,diag=c.scan(dict(id='dev',url=root,name='Ente',sector='Sanità',province='NA'))
        self.assertEqual(requests,[root,page,wrapper,pdf])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['primary_document_url'],pdf)
        self.assertEqual(diag['acquisition']['smart_discovery_attempts'],2)


    def test_application_forms_are_not_new_calls(self):
        from scanner import classify_detail
        title='Avviso pubblico per la selezione di uno psicologo'
        form=('ALLEGATO 1 FAC SIMILE DI DOMANDA DI PARTECIPAZIONE '
              'Avviso pubblico per selezione psicologo. Il/La sottoscritto/a ______________ CHIEDE '
              'di essere ammesso alla selezione. DICHIARA di possedere la laurea in Psicologia.')
        notice='È indetto avviso pubblico per selezione psicologo. Le domande devono pervenire entro il 20/12/2026. '
        self.assertIsNone(classify_detail('Allegato A - Modello di domanda per avviso pubblico psicologo',form))
        self.assertIsNone(classify_detail(title,form))
        self.assertIsNotNone(classify_detail(title,notice+form))
        self.assertIsNotNone(classify_detail('Allegato A) Concorso pubblico per psicologo',notice))
