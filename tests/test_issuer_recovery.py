from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
from institutional_portals import inpa_metadata, INPA_SITEMAP
from institutional_recovery import recover_principal, title_match, issuer_routes
from scanner import Crawler

URL='https://www.inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/?concorso_id=42311d40cccd4addbaf0f91117302aeb'
LIST='https://ente.example/avvisi/'
PAGE='https://ente.example/avviso-centro-famiglia/'
BOARD='https://ente-board.example/concorso/42'
PDF='https://ente-board.example/documento/42.pdf'
BLOCKED='https://portale.inpa.gov.it/api/media/66ca0726-5684-41d3-b412-b4e72aeec339'
TITLE='Avviso pubblico di selezione per esami per 4 unità da destinare al Centro Famiglia con rapporto a tempo parziale e determinato'
META={'title':TITLE,'name':'Azienda Speciale Sociale Esempio - Azienda territoriale','province':'Salerno','campania':True,'open':True,'closed':False,'closing':'27 Dicembre 2099 23:59','issuer_url':'https://ente.example/'}
REG=[{'name':'Azienda Speciale Sociale Esempio','url':LIST,'issuer_board_hosts':['ente-board.example']}]
BODY=TITLE+'\nScadenza: 27 dicembre 2099, ore 23:59.'
LAYOUT=TITLE+'''\nÈ indetta una procedura selettiva per l’assunzione di n. 4 unità di personale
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

class IssuerRecoveryTests(TestCase):
    def fixture(self):
        return {LIST:('html','Archivio',[(TITLE,PAGE)],LIST),
                PAGE:('html',BODY,[('Bando e domanda al link',BOARD)],PAGE),
                BOARD:('html',BODY,[('Bando originale',PDF),('Modulo domanda','https://ente-board.example/domanda.pdf')],BOARD),
                PDF:('pdf',' '.join(LAYOUT.split()),[],PDF)}

    def test_reads_an_independent_official_chain(self):
        calls=[]; fixture=self.fixture()
        def read(url):calls.append(url);return fixture.get(url)
        result=recover_principal(META,REG,read)
        self.assertEqual(result[3],PDF)
        self.assertEqual(calls,[LIST,PAGE,BOARD,PDF])

    def test_rejects_mismatched_title_date_board_and_ambiguous_documents(self):
        for change in ('date','title','board','ambiguous','redirect'):
            with self.subTest(change=change):
                fixture=self.fixture(); registry=REG
                if change=='date':fixture[PDF]=('pdf',LAYOUT.replace('27 dicembre','28 dicembre'),[],PDF)
                if change=='title':fixture[PDF]=('pdf',LAYOUT.replace('Centro Famiglia','Sportello Giovani').replace('destinare','riservare'),[],PDF)
                if change=='board':registry=[{**REG[0],'issuer_board_hosts':[]}]
                if change=='ambiguous':fixture[BOARD]=('html',BODY,[('Bando originale',PDF),('Bando alternativo','https://ente-board.example/alt.pdf')],BOARD)
                if change=='redirect':fixture[PDF]=('pdf',LAYOUT,[],'https://unrelated.example/bando.pdf')
                self.assertIsNone(recover_principal(META,registry,fixture.get))

    def test_honors_budgets_and_never_uses_unrelated_registry(self):
        fixture=self.fixture()
        self.assertIsNone(recover_principal(META,REG,fixture.get,limit=3))
        self.assertIsNone(recover_principal(META,REG,fixture.get,available=lambda:False))
        self.assertEqual(issuer_routes(META,[{'name':'Altro Ente Pubblico','url':'https://unrelated.example/'}])[0],[META['issuer_url']])
        self.assertFalse(title_match('Avviso pubblico di selezione','Avviso pubblico di selezione'))

    def test_inpa_reads_the_actual_labelled_link(self):
        html='<article><h1>Avviso</h1><div class="concorso-label">Area geografica</div><div class="concorso-content">Campania</div><div class="concorso-label">Link al sito della PA:</div><div class="concorso-content"><a href="https://ente.example/">Visita il sito</a></div></article>'
        self.assertEqual(inpa_metadata(BeautifulSoup(html,'html.parser'))['issuer_url'],META['issuer_url'])

    def test_scanner_uses_original_recovered_pdf_and_scoped_count(self):
        crawler=Crawler();self.addCleanup(crawler.session.close)
        crawler.inpa_metadata[URL]=META
        crawler.document_layout[PDF]=LAYOUT
        crawler.pdf_hashes[PDF]='b'*64
        fixture=self.fixture()
        def get(target,**options):
            if target==INPA_SITEMAP:return ('inpa_sitemap','',{URL:'1'},target)
            if target==URL:return ('html',TITLE,[('Bando originale.pdf',BLOCKED)],target)
            if target==BLOCKED:raise RuntimeError('robots.txt: accesso non consentito')
            return fixture.get(target) or (_ for _ in ()).throw(RuntimeError('Unavailable'))
        source={'id':'inpa','sector':'Enti pubblici','name':'inPA','province':'Campania','url':'https://www.inpa.gov.it/bandi-e-avvisi/','issuer_recovery':True,'issuer_registry':REG}
        with patch.object(crawler,'get',side_effect=get):rows,diag=crawler.scan(source)
        self.assertEqual(diag['acquisition'].get('inpa_issuer_recovered'),1)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['primary_document_url'],PDF)
        self.assertEqual(rows[0]['document_evidence']['positions']['value'],2)
        self.assertEqual(rows[0]['deadline'],'2099-12-27')
