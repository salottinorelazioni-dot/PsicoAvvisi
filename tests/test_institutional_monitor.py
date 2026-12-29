from unittest import TestCase
from institutional_monitor import carry_retries, collect, compare, links, scoped, detail_urls, DETAIL, ARI, PSI

INPA='https://www.inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/?concorso_id=1234567890123456'
SCHOOL='https://www.istitutotest.edu.it/avviso/'
JOB='https://www.cooperativa.example/lavora-con-noi/'
DETAIL_URL=PSI+'/bandi/concorso/81ee4bb7-2690-489a-b4ec-1c1ba1e7d1f3'
REG=[{'id':'coop','url':JOB,'province':'Campania','sector':'Terzo settore'}]
def card(url,title='Psicologo',place='Salerno',label='Fonte ufficiale'):
    return f'<article><h3>{title}</h3><span>{place}</span><a href="{url}">{label}</a></article>'

class Reader:
    requests=0
    def get(self,url):
        self.requests+=1
        if url==ARI+'/?region=Campania':return card(INPA)+card(JOB)+card('https://example.net/fuori/',place='Milano')
        if url==ARI+'/?region=Lazio':return card(SCHOOL,place='Roma')+card('https://universita.example/avviso/',place='Roma')
        if url==PSI+'/bandi/campania':return f'<a href="{DETAIL_URL}">Vedi dettagli</a>'
        if url==DETAIL_URL:return '<main><h1>Psicologo</h1><p>Campania</p><a href="'+INPA+'">Vai al bando ufficiale</a></main>'
        raise RuntimeError('robots_non_consentito')

class MonitorTests(TestCase):
    def test_collection_exact_links_and_scope(self):
        result=collect(Reader(),REG,'2026-12-18')
        rows={r['url']:r for r in result['observations']}
        self.assertEqual(set(rows),{INPA,JOB,SCHOOL})
        self.assertEqual(rows[INPA]['observed_in'],['Filo di Arianna','PsiGo'])
        self.assertTrue(rows[JOB]['issuer_listing'])
        self.assertEqual(result['reports'][3]['status'],'robots_non_consentito')
    def test_comparison_uses_exact_link_and_never_promotes_listing(self):
        snapshot=collect(Reader(),REG,'2026-12-18')
        data={'notices':[{'url':'https://example.net/other','alternate_urls':[INPA],
              'deadline':'2026-12-27','status':'scadenza rilevata','deadline_document_read':True},
              {'url':JOB,'deadline':'2026-12-27','status':'scadenza rilevata','deadline_document_read':True}]}
        result=compare(data,snapshot,'2026-12-18')
        self.assertEqual((result['matched'],result['missing'],result['issuer_only']),(1,1,1))
        self.assertEqual(data['notices'][0]['url'],'https://example.net/other')
    def test_scope_and_links(self):
        self.assertFalse(scoped('https://universita.example/avviso','Università Roma','Lazio',REG))
        self.assertFalse(scoped('https://other.example/','Milano','Campania',REG))
        self.assertEqual(list(links(card('https://psigo.it/bandi/abc'),ARI)),[])
        self.assertEqual(detail_urls(f'<a href="{DETAIL_URL}">x</a><a href="https://else.example/bandi/concorso/81ee4bb7-2690-489a-b4ec-1c1ba1e7d1f3">x</a>',PSI,DETAIL),[DETAIL_URL])

    def test_rendered_fallback_only_for_unreadable_listing(self):
        class Dynamic(Reader):
            def get(self,url):
                if url==ARI+'/?region=Campania':return '<main>Caricamento</main>'
                return super().get(url)
            def rendered(self,url):return card(INPA)
            def public_jobs(self,region):
                if region=='Campania':
                    return [(PSI+'/lavoro-psicologi/0b0ff12c-e22f-4995-8803-49021dd6b8a7',
                             card(JOB,place='Campania',label='Fonte ufficiale'))],False
                return None
        result=collect(Dynamic(),REG,'2026-12-18')
        rows={r['url']:r for r in result['observations']}
        self.assertIn('Filo di Arianna',rows[INPA]['observed_in'])
        self.assertIn('PsiGo – proposte di lavoro',rows[JOB]['observed_in'])
        self.assertTrue(rows[JOB]['issuer_listing'])

    def test_retention_is_separate_and_never_renews_a_missing_link(self):
        original={'url':INPA,'source_id':'inpa','issuer_listing':False}
        old={'observed_on':'2026-12-18','observations':[original]}
        current={'observed_on':'2026-12-20','observations':[]}
        queue=carry_retries(current,old)
        self.assertEqual(queue,[{**original,'observed_on':'2026-12-18','retry':True}])
        self.assertEqual(current['observations'],[])
        self.assertEqual(carry_retries({'observed_on':'2026-12-26','observations':[]},{**current,'retry_observations':queue}),[])
        self.assertEqual(carry_retries({'observed_on':'2026-12-20','observations':[original]},old),[])

    def test_public_job_listing_fallback_reports_partial_not_zero(self):
        from institutional_monitor import PublicReader
        from unittest.mock import patch
        with patch.object(PublicReader,'get',return_value=card(JOB,place='Campania',label='Informazioni e candidatura presso la fonte')):
            r=PublicReader()
            try:
                result=r.public_jobs('Campania')
                self.assertTrue(result[1])
                self.assertEqual(list(links(result[0][0][1],PSI))[0][0],JOB)
            finally:r.close()

    def test_aliases_keep_distinct_procedures(self):
        from institutional_monitor import comparison_key
        a='https://sangiovannieruggi.patisweb.it/page/75/details/39012/name.html'
        self.assertEqual(comparison_key(a),comparison_key(a.replace('/75/','/5/')))
        self.assertNotEqual(comparison_key(a),comparison_key(a.replace('39012','39027')))
        job='https://demo.teamtailor.com/jobs/123-title'
        self.assertEqual(comparison_key(job),comparison_key(job.replace('title','new')))
        self.assertNotEqual(comparison_key(job),comparison_key(job.replace('demo','other')))
    def test_unscoped_jobs_do_not_report_success(self):
        class Jobs(Reader):
            def public_jobs(self,region):return [(PSI+'/lavoro-psicologi',card(JOB,place='Milano'))],False
        self.assertEqual(collect(Jobs(),REG,'2026-12-21')['reports'][-1]['status'],'risultati_non_leggibili')

    def test_public_regional_listing_excludes_clinics_and_other_regions(self):
        class Jobs(Reader):
            def public_jobs(self,region):
                html=card('https://clinic.example/job',place='Regione: Lazio')+card('https://else.edu.it/job',place='Regione: Toscana')
                return [(PSI+'/lavoro-psicologi',html)],True
        data=collect(Jobs(),REG,'2026-12-21')
        self.assertEqual(data['reports'][-1]['status'],'parziale_elenco')
        self.assertFalse(any('clinic.example' in r['url'] or 'else.edu.it' in r['url'] for r in data['observations']))

    def test_psigo_explicit_empty_catalog(self):
        class Regional(Reader):
            def get(self,url):
                if url==PSI+'/bandi/campania':return page
                return super().get(url)
        empty=('<h1>Bandi e concorsi per psicologi — Campania</h1>'
               '<h2>Bandi pubblicati</h2><p><strong>0</strong>&nbsp;bandi nel catalogo.</p>'
               '<p>Nessun bando disponibile in questa categoria.</p>')
        for page in (empty,empty.replace('Campania','Lazio'),empty.replace('>0<','>10<'),
                     empty.split('<p>Nessun')[0],'<main>Caricamento</main>',
                     '<template>'+empty+'</template>',empty+'<a href="/bandi/concorso/nuovo">Scheda</a>',
                     empty+'<p>1 bando nel catalogo</p>'):
            with self.subTest(page=page):
                snapshot=collect(Regional(),REG,'2026-12-29')
                report=snapshot['reports'][1]
                expected='catalogo_vuoto' if page==empty else 'risultati_non_leggibili'
                self.assertEqual(report['status'],expected)
                self.assertEqual(report['links_read'],0)
                self.assertEqual(snapshot['reports'][3]['status'],'robots_non_consentito')
                self.assertFalse(any('PsiGo' in row['observed_in'] for row in snapshot['observations']))
