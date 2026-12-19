from datetime import date
from unittest import TestCase
from institutional_hints import fresh_hints

URL='https://example.org/lavora-con-noi/123-ricerca-psicologo-cava-de-tirreni'
SOURCE={'id':'career','url':'https://example.org/chi-siamo/lavora-con-noi','career_locations':{'Cava de Tirreni':'Salerno'},'career_article_path':r'/lavora-con-noi/\d+-[a-z0-9-]+/?'}
TODAY=date(2026,12,18)
def snapshot(*rows,observed='2026-12-18'):
    return {'observed_on':observed,'observations':[{'url':row,'source_id':'career'} for row in rows]}

class HintsTests(TestCase):
    def test_exact_registered_route_only(self):
        observed=snapshot(URL,URL.replace('example.org','unknown.org'),URL.replace('ricerca-psicologo','esito-selezione'))
        self.assertEqual(fresh_hints([observed],[SOURCE],{},TODAY),{'career':[URL]})
    def test_archive_and_age(self):
        self.assertEqual(fresh_hints([snapshot(URL)],[SOURCE],{'notices':[{'documents':[URL]}]},TODAY),{})
        self.assertEqual(fresh_hints([snapshot(URL,observed='2026-12-15')],[SOURCE],{},TODAY),{})
    def test_generic_page_and_expired_reference_rejected(self):
        snap=snapshot(URL);snap['observations'][0]['issuer_listing']=True
        self.assertEqual(fresh_hints([snap],[SOURCE],{},TODAY),{})
        snap['observations'][0].update(issuer_listing=False,deadline='2026-12-17')
        self.assertEqual(fresh_hints([snap],[SOURCE],{},TODAY),{})

    def test_seed_reads_original_even_when_listing_omits_link(self):
        from scanner import Crawler
        from unittest.mock import patch
        source={'id':'coop-test','name':'Cooperativa locale','province':'Campania','sector':'Terzo settore',
          'url':'https://example.org/lavora-con-noi/','career_local_issuer':True,
          'career_article_path':r'/avviso-selezione-personale(?:-[a-z0-9-]+)?/?',
          'comparison_seed_urls':['https://example.org/avviso-selezione-personale-2/']}
        title='Avviso selezione personale'
        body='Avviso selezione personale. La cooperativa seleziona psicologi per servizi territoriali. Laurea magistrale in Psicologia e iscrizione all’Albo. Per candidarsi invia CV e lettera di presentazione.'
        cursor=Crawler();self.addCleanup(cursor.session.close)
        def read(url,**kwargs):
            if url==source['url']:return ('html','Archivio',[],url)
            self.assertIn(url,source['comparison_seed_urls'])
            cursor.career_headings[url]=title
            return ('html',body,[],url)
        with patch.object(cursor,'get',side_effect=read):
            rows,diag=cursor.scan(source)
        self.assertEqual(len(rows),1)
        self.assertIsNone(rows[0]['deadline'])
        self.assertEqual(diag['acquisition']['comparison_priority_attempts'],1)

    def test_incomplete_documents_are_retried_but_closed_are_not(self):
        for state in ('documento da acquisire','scadenza da verificare','da ricontrollare','scadenze in conflitto'):
            self.assertEqual(fresh_hints([snapshot(URL)],[SOURCE],{'notices':[{'url':URL,'status':state}]},TODAY),{'career':[URL]})
        for state in ('scaduto','revocato','annullato','scadenza rilevata','riservato agli interni'):
            self.assertEqual(fresh_hints([snapshot(URL)],[SOURCE],{'notices':[{'url':URL,'status':state}]},TODAY),{})

    def test_retries_preserve_age_and_canonical_keys(self):
        old={'url':URL,'source_id':'career','observed_on':'2026-12-13','retry':True}
        snap={'observed_on':'2026-12-18','retry_observations':[old]}
        self.assertEqual(fresh_hints([snap],[SOURCE],{},TODAY),{'career':[URL]})
        self.assertEqual(fresh_hints([snap],[SOURCE],{},date(2026,12,22)),{})
        self.assertEqual(len(fresh_hints([snapshot(URL,URL+'/')],[SOURCE],{},TODAY)['career']),1)

    def test_corroborated_lead_is_prioritized_within_same_budget(self):
        urls=[URL.replace('123-',str(i)+'-') for i in range(1,5)]
        snap=snapshot(*urls)
        snap['observations'][-1]['observed_in']=['Filo di Arianna','PsiGo']
        hints=fresh_hints([snap],[SOURCE],{},TODAY)['career']
        self.assertEqual(hints[0],urls[-1])
        self.assertEqual(len(hints),3)
