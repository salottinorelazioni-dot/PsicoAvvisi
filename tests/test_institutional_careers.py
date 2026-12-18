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
