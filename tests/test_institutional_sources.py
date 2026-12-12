from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup
from openpyxl import Workbook

from dedup import notice_id
from institutional_portals import (
    GOV_HOST, INPA_SITEMAP, burc_links, burc_notices, gazzetta_page, inpa_metadata,
    inpa_sitemap_entries, pending_entries, record_read,
)
from institutional_registry import ipa_school_sites
from regional import build_sources
from scanner import Crawler
from schools import group_schools, site_url


def html(markup):
    return BeautifulSoup(markup, 'html.parser')


class InstitutionalRegistryTests(TestCase):
    def test_exact_school_codes_discard_ambiguous_and_outside_region(self):
        book = Workbook()
        sheet = book.active
        sheet.append(['Codice_Categoria', 'Codice_MIUR', 'Codice_comune_ISTAT', 'Sito_istituzionale'])
        sheet.append(['L33', 'NAIC000001, NAIC000002', '063049', 'www.istituto.edu.it'])
        sheet.append(['L33', 'NAIC000002', '063049', 'https://other.example.it'])
        sheet.append(['L33', 'RMIC000001', '058091', 'https://roma.example.it'])
        sheet.append(['L6', 'NAIC000003', '063049', 'https://comune.example.it'])
        raw = BytesIO()
        book.save(raw)
        book.close()
        self.assertEqual(ipa_school_sites(raw.getvalue(), site_url),
                         {'NAIC000001': 'https://www.istituto.edu.it/'})

    def test_mim_site_has_priority_and_only_statali_use_ipa(self):
        base = dict(kind='statali', institution_code='NAIC000001', institution_name='Istituto',
                    code='NAMM000001', province='Napoli', municipality='Napoli', grade='Media', name='Plesso')
        sites = {'NAIC000001': 'https://ipa.example.it/'}
        missing = dict(base, url='')
        group = group_schools([missing], sites)[0]
        self.assertEqual((group['url'], group['url_origin']), (sites['NAIC000001'], 'IPA'))
        existing = dict(base, url='https://mim.example.it/')
        self.assertEqual(group_schools([existing, missing], sites)[0]['url'], existing['url'])
        self.assertFalse(group_schools([dict(missing, kind='paritarie')], sites)[0]['url'])

    def test_curated_school_collects_its_mim_homepage_without_a_duplicate(self):
        hosted = dict(id='school-a', name='Scuola A', sector='Scuole', province='Napoli',
                      url='https://istituto.edu.it/', schools=[])
        manual = dict(id='curated', name='Scuola A', sector='Scuole', province='Napoli',
                      url='https://www.istituto.edu.it/albo')
        sources = build_sources([manual], {'groups': [hosted]})
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]['school_registry_id'], 'school-a')
        self.assertEqual(sources[0]['alternate_start_urls'], [hosted['url']])

    def test_verified_school_migration_preserves_source_id_and_new_registry(self):
        stale = dict(id='school-a', name='Siani', sector='Scuole', province='Caserta',
                     url='https://www.liceosianiaversa.gov.it/',
                     schools=[{'institution_code':'CEPS14000X'}])
        correct, = build_sources([], {'groups':[stale]})
        self.assertEqual(correct['id'], stale['id'])
        self.assertEqual(correct['url'], 'https://www.liceosianiaversa.edu.it/')
        self.assertEqual(correct['alternate_start_urls'], ['https://www.liceosianiaversa.edu.it/servizio/albo-online/'])
        refreshed = {**stale, 'url':'https://siani.example.edu.it/'}
        current, = build_sources([], {'groups':[refreshed]})
        self.assertEqual(current['url'], refreshed['url'])
        self.assertNotIn('alternate_start_urls',current)
        existing = {**stale, 'id':'school-b', 'url':correct['url']}
        primary, = build_sources([], {'groups':[stale,existing]})
        self.assertEqual(primary['id'],'school-b')
        self.assertEqual([s['id'] for s in primary['shared_school_sources']],['school-a'])
        self.assertEqual(primary['alternate_start_urls'],correct['alternate_start_urls'])


    def test_new_school_codes_only_fill_missing_urls(self):
        for code,home in [('NAIC8JA00B','https://www.ic1capoluogodonmilani.edu.it/'),
                          ('NAIC8HZ008','https://www.scuolapoerioriviera.edu.it/')]:
            group=dict(id=code,name='Scuola',sector='Scuole',province='Napoli',url='',
                       schools=[{'institution_code':code}])
            found,=build_sources([],{'groups':[group]})
            self.assertEqual(found['url'],home)
            self.assertEqual(found['id'],code)
            group['url']='https://new.example.edu.it/'
            found,=build_sources([],{'groups':[group]})
            self.assertEqual(found['url'],group['url'])


class InstitutionalPortalTests(TestCase):
    def test_gazzetta_latest_issues_first_and_only_official_links(self):
        url = f'https://{GOV_HOST}/30giorni/concorsi'
        links, _ = gazzetta_page(html('''
            <a class="elenco_ugazzette" href="/gazzetta/concorsi/caricaDettaglio?n=2">2</a>
            <a class="elenco_ugazzette" href="/gazzetta/concorsi/caricaDettaglio?n=3">3</a>
            <a class="elenco_ugazzette" href="https://elsewhere.it/">4</a>
        '''), url)
        self.assertEqual([link.rsplit('=', 1)[-1] for _, link in links], ['3','2'])

    def test_gazzetta_filters_by_issuer_and_uses_original_notice_text(self):
        host = f'https://{GOV_HOST}'
        start = host+'/30giorni/concorsi'
        issue = host+'/gazzetta/concorsi/caricaDettaglio?n=94'
        notice = host+'/atto/concorsi/caricaDettaglioAtto/originario?code=1'
        article = host+'/atto/concorsi/caricaArticoloDefault/originario?code=1'
        listings, metadata = gazzetta_page(html('''
            <div id="elenco_hp">
              <span class="emettitore">ASL NAPOLI 2 NORD</span>
              <span class="risultato">
                <a href="/atto/concorsi/caricaDettaglioAtto/originario?code=1"><span class="data">CONCORSO<font>(scad. 01/01/2027)</font></span></a>
                <a href="/atto/concorsi/caricaDettaglioAtto/originario?code=1">Dirigente psicologo<span>Pag. 2</span></a>
              </span>
              <span class="emettitore">AZIENDA SANITARIA DI ROMA</span>
              <span class="risultato">
                <a href="/atto/concorsi/caricaDettaglioAtto/originario?code=2"><span class="data">CONCORSO</span></a>
                <a href="/atto/concorsi/caricaDettaglioAtto/originario?code=2">Dirigente psicologo</a>
              </span>
            </div>
        '''), issue)
        self.assertEqual(listings, [('CONCORSO – Dirigente psicologo', notice)])
        crawler = Crawler()
        self.addCleanup(crawler.session.close)
        crawler.listing_entries[issue] = metadata
        pages = {
            start: ('html', '', [('Sommario Gazzetta', issue)], start),
            issue: ('html', '', listings, issue),
            notice: ('html', '', [('Testo ufficiale Gazzetta', article)], notice),
            article: ('html', 'Presentare la domanda entro il 08/01/2027.', [], article),
        }
        source = dict(id='gazzetta', name='Gazzetta Ufficiale', province='Campania', sector='Enti pubblici', url=start)
        with patch.object(crawler, 'get', side_effect=pages.__getitem__):
            rows, diagnostic = crawler.scan(source)
        self.assertEqual(diagnostic['matches'], 1)
        self.assertEqual((rows[0]['province'], rows[0]['entity']), ('Napoli', 'ASL NAPOLI 2 NORD'))
        self.assertEqual((rows[0]['deadline'], rows[0]['deadline_source']), ('2027-01-08', article))

    def test_burc_normalizes_a_public_pdf_and_preserves_page_identity(self):
        host = 'https://burc.regione.campania.it'
        url = host+'/eBurcWeb/BurcPdfOutput/Burc_2026_12_7_16_19.pdf'
        links = burc_links(html(f'<a href="{url};jsessionid=abc"><img alt="PDF"></a>'), host)
        self.assertEqual(list(links), [('Fascicolo BURC', url)])
        pages = [
            'n. 68 del 7 Dicembre 2026\nASL Napoli\nAVVISO PUBBLICO DI SELEZIONE\nper psicologo.\nLa domanda va presentata entro il 10/01/2027.',
            'n. 68 del 7 Dicembre 2026\nRegione Campania\nNorme sul servizio di psicologia.',
        ]
        notices = list(burc_notices(pages))
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0][:2], (1, 'AVVISO PUBBLICO DI SELEZIONE per psicologo.'))
        self.assertNotEqual(notice_id('burc', url+'#page=1'), notice_id('burc', url+'#page=2'))

    def test_inpa_backlog_slice_and_server_backpressure(self):
        import requests
        source=dict(id='inpa',name='inPA',province='Campania',sector='Enti pubblici',
                    url='https://www.inpa.gov.it/bandi-e-avvisi/')
        root='https://www.inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/?concorso_id='
        links={root+f'{i:032d}':'2026-12-09' for i in range(100)}
        def run(adaptive=True, refusal=None):
            crawler=Crawler(110,adaptive=adaptive)
            attempted=[]
            def get(url,**kwargs):
                crawler.count+=1
                if url==INPA_SITEMAP:
                    return ('inpa_sitemap','',links,INPA_SITEMAP)
                attempted.append(url)
                if refusal is not None and len(attempted)==refusal:
                    response=requests.Response()
                    response.status_code=429
                    raise requests.HTTPError('429',response=response)
                crawler.inpa_metadata[url]={'campania':False}
                return ('html','',[],url)
            crawler.get=get
            try:
                rows,diag=crawler.scan(source)
                self.assertFalse(rows)
                return diag,len(attempted),crawler.count
            finally:
                crawler.session.close()
        old,n_old,_=run(False)
        new,n_new,requests_used=run()
        self.assertEqual((n_old,n_new),(48,96))
        self.assertEqual((old['acquisition']['pending'],new['acquisition']['pending']),(52,4))
        self.assertLessEqual(requests_used,110)
        limited,n_limited,_=run(refusal=4)
        self.assertEqual(n_limited,4)
        self.assertEqual(limited['acquisition']['inpa_backpressure'],1)
        self.assertEqual(limited['acquisition']['pending'],97)

    def test_inpa_sitemap_restricts_official_urls_and_orders_by_lastmod(self):
        older='0000111122223333'
        newer='4444555566667777'
        url='https://inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/'
        raw=f'''<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>{url}?concorso_id={older}</loc><lastmod>2026-12-01T10:00:00Z</lastmod></url>
          <url><loc>https://unrelated.it/?concorso_id={newer}</loc></url>
          <url><loc>{url}?concorso_id={newer}</loc><lastmod>2026-12-02T10:00:00Z</lastmod></url>
        </urlset>'''.encode()
        entries=inpa_sitemap_entries(raw)
        self.assertEqual([link.split('=')[-1] for link in entries],[newer,older])
        self.assertEqual(next(iter(entries.values())),'2026-12-02T10:00:00Z')

    def test_inpa_uses_public_html_geography_and_official_closing_field(self):
        url='https://www.inpa.gov.it/bandi-e-avvisi/'
        item=url+'dettaglio-bando-avviso/?concorso_id=0000111122223333'
        markup='''<article>
          <h1>Concorso pubblico per dirigente psicologo</h1>
          <p><span class="concorso-label">Area geografica:</span><span class="concorso-content">Campania</span></p>
          <p><span class="concorso-label">Ente di riferimento:</span><span class="concorso-content">ASL Salerno</span></p>
          <p><span class="concorso-label">Data chiusura candidature:</span><span class="concorso-content">9 Gennaio 2027 18:00</span></p>
          <p><span class="concorso-status">Aperto</span></p>
        </article>'''
        self.assertIsNone(inpa_metadata(html(markup.replace('Campania','Lazio'))))
        self.assertTrue(inpa_metadata(html(markup.replace('Aperto','Chiuso')))['closed'])
        crawler=Crawler()
        self.addCleanup(crawler.session.close)
        crawler.inpa_metadata[item]=inpa_metadata(html(markup))
        pages={
            INPA_SITEMAP:('inpa_sitemap','',{item:'2026-12-09'},INPA_SITEMAP),
            item:('html','Selezione pubblica per dirigente psicologo.',[],item),
        }
        source=dict(id='inpa',name='inPA',province='Campania',sector='Enti pubblici',url=url)
        with patch.object(crawler,'get',side_effect=pages.__getitem__):
            rows, diagnostic=crawler.scan(source)
        self.assertEqual(diagnostic['matches'],1)
        self.assertEqual((rows[0]['entity'],rows[0]['deadline'],rows[0]['deadline_source']),
                         ('ASL Salerno','2027-01-09',item))
        self.assertEqual(rows[0]['notice_details']['deadline_time'],'18:00')
        self.assertEqual(diagnostic['portal_checkpoint'][item]['failures'],0)
        with patch.object(crawler,'get',side_effect=pages.__getitem__) as read:
            rows, next_diagnostic=crawler.scan(source,progress=diagnostic['portal_checkpoint'])
        self.assertFalse(rows)
        read.assert_called_once_with(INPA_SITEMAP)
        self.assertEqual(next_diagnostic['acquisition']['reused'],1)

    def test_change_retries_and_obsolete_entries(self):
        saved={}
        record_read(saved,'same','1',True)
        record_read(saved,'changed','1',True)
        record_read(saved,'failed','1',False)
        record_read(saved,'removed','1',True)
        batch,checkpoint,pending=pending_entries({'new':'1','changed':'2','same':'1','failed':'1'},saved,2)
        self.assertEqual(batch,['new','failed'])
        self.assertEqual(pending,3)
        self.assertEqual(set(checkpoint),{'same','failed'})

    def test_burc_reads_distinct_issues_and_keeps_failures_pending(self):
        start='https://burc.regione.campania.it/eBurcWeb/publicContent/home/index.iface'
        root='https://burc.regione.campania.it/eBurcWeb/BurcPdfOutput/'
        first=root+'Burc_2026_12_7_16_19.pdf'
        second=root+'Burc_2026_11_30_17_7.pdf'
        listing=[('Fascicolo BURC',url) for url in (first,first,second)]
        results={start:('html','',listing,start),first:('gazette_pdf',[],[],first)}
        crawler=Crawler()
        self.addCleanup(crawler.session.close)
        source=dict(id='burc',name='BURC',province='Campania',sector='Enti pubblici',url=start)
        with patch.object(crawler,'get',side_effect=results.__getitem__):
            _, diagnostic=crawler.scan(source)
        self.assertEqual(diagnostic['acquisition']['documents_read'],1)
        self.assertEqual(diagnostic['acquisition']['document_errors'],1)
        self.assertEqual(diagnostic['acquisition']['pending'],1)
        self.assertEqual(diagnostic['portal_checkpoint'][second]['failures'],1)
        results[second]=('gazette_pdf',[],[],second)
        with patch.object(crawler,'get',side_effect=results.__getitem__) as read:
            _, retried=crawler.scan(source,progress=diagnostic['portal_checkpoint'])
        self.assertEqual([call.args[0] for call in read.call_args_list],[start,second])
        self.assertEqual(retried['acquisition']['pending'],0)


class BurcReferenceTests(TestCase):
    def test_exact_and_documented_alias_only(self):
        from school_burc import apply_school_references, audit
        groups=[dict(id='new',name='School',province='Napoli',sector='Scuole',url='',
                     schools=[dict(code='NEW',institution_code='NEW')])]
        directory={'groups':groups}
        refs=dict(references=[dict(code='OLD'),dict(code='NEW'),dict(code='UNKNOWN')],
                  aliases={'OLD':dict(current_codes=['NEW'],evidence='official')},
                  verified_sites=[dict(code='NEW',name='School',province='Napoli',
                                      url='https://school.example.it/',evidence='official')])
        sources=build_sources([],directory,refs)
        self.assertEqual(len(sources),1)
        self.assertEqual(sources[0]['id'],'new')
        self.assertEqual(sources[0]['url'],'https://school.example.it/')
        self.assertEqual(sources[0]['burc_reference_codes'],['NEW','OLD'])
        self.assertEqual(audit(sources,directory,refs)['not_linked'],1)
        self.assertEqual(directory['groups'][0]['url'],'')
    def test_no_duplicate_homepage_and_no_guessed_ambiguous_source(self):
        from school_burc import apply_school_references
        directory={'groups':[dict(id='a',schools=[dict(code='X')]),dict(id='b',schools=[dict(code='X')])]}
        sources=[dict(id='a',name='A',province='Napoli',sector='Scuole',url='https://school.example.it/'),
                 dict(id='b',name='B',province='Napoli',sector='Scuole',url='https://other.example.it/')]
        refs=dict(references=[dict(code='X')],aliases={},verified_sites=[])
        result=apply_school_references(sources,directory,refs)
        self.assertFalse(any(s.get('burc_reference_codes') for s in result))
        refs['verified_sites']=[dict(code='X',name='School',province='Napoli',
                                    url='https://www.school.example.it/',evidence='official')]
        result=apply_school_references(sources,directory,refs)
        self.assertEqual(len(result),2)
        self.assertEqual(result[0]['burc_reference_codes'],['X'])
        self.assertNotIn('burc_reference_codes',result[1])
    def test_uploaded_burc_register_complete(self):
        from school_burc import load_references
        refs=load_references()
        self.assertEqual(len(refs['references']),453)
        self.assertEqual(len({r['code'] for r in refs['references']}),453)
        self.assertTrue(all(r['name'] for r in refs['references']))
        self.assertEqual(len(refs['verified_sites']),20)
        self.assertEqual(refs['aliases']['NAI14300X']['current_codes'],['NAIS14300X'])


class BurcIpaResolutionTests(TestCase):
    def group(self, id, url, code='NAIC000001', school_code=None):
        return dict(id=id,name=id,province='Napoli',sector='Scuole',url=url,
                    schools=[dict(code=school_code or code,institution_code=code,kind='statali',name='Istituto')])
    def refs(self, url):
        return dict(references=[dict(code='NAIC000001')],aliases={},verified_sites=[],
                    ipa_registry=dict(dataset='https://indicepa.gov.it/example',sites={'NAIC000001':url}))
    def test_exact_ipa_url_resolves_multiple_mim_groups_without_new_source(self):
        directory={'groups':[self.group('a','https://old.gov.it/'),
                             self.group('b','https://new.edu.it/',school_code='NAMM000001')]}
        found=build_sources([],directory,self.refs('https://www.new.edu.it/'))
        self.assertEqual(len(found),2)
        self.assertEqual(next(s for s in found if s['id']=='b')['burc_ipa_reference_codes'],['NAIC000001'])
        self.assertNotIn('burc_reference_codes',next(s for s in found if s['id']=='a'))
    def test_new_official_url_requires_current_parent_and_no_host_conflict(self):
        directory={'groups':[self.group('a','https://old.gov.it/'),
                             self.group('b','https://old.it/',school_code='NAMM000001')]}
        refs=self.refs('https://new.edu.it/')
        found=build_sources([],directory,refs)
        self.assertEqual(len(found),3)
        self.assertEqual(next(s for s in found if s['id'].startswith('burc-ipa-'))['burc_reference_codes'],['NAIC000001'])
        directory['groups'].append(self.group('other','https://new.edu.it/other',code='NAIC000002'))
        found=build_sources([],directory,refs)
        self.assertEqual(len(found),3)
        self.assertFalse(any(s.get('burc_ipa_reference_codes') for s in found))
        directory['groups'].pop()
        found=build_sources([],directory,self.refs('https://new.edu.it/news/'))
        self.assertEqual(len(found),2)
        self.assertFalse(any(s.get('burc_ipa_reference_codes') for s in found))
    def test_fresh_ipa_supersedes_snapshot_and_campus_does_not_create_source(self):
        directory={'groups':[self.group('a','https://old.gov.it/'),
                             self.group('b','https://old.it/',school_code='NAMM000001')],
                   'ipa':{'sites':{'NAIC000001':'https://current.edu.it/'}}}
        found=build_sources([],directory,self.refs('https://obsolete.edu.it/'))
        self.assertEqual(next(s for s in found if s['id'].startswith('burc-ipa-'))['url'],'https://current.edu.it/')
        directory['groups'][0]['schools'][0]['institution_code']='NAIC000002'
        found=build_sources([],directory,self.refs('https://obsolete.edu.it/'))
        self.assertEqual(len(found),2)
        self.assertFalse(any(s.get('burc_ipa_reference_codes') for s in found))
    def test_new_url_fills_missing_source_preserving_id(self):
        directory={'groups':[self.group('a','')]}
        found=build_sources([],directory,self.refs('https://new.edu.it/'))
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]['id'],'a')
        self.assertEqual(found[0]['url'],'https://new.edu.it/')
    def test_unrelated_or_obsolete_domains_are_not_added(self):
        directory={'groups':[self.group('a','https://old.gov.it/'),
                             self.group('b','https://old.it/',school_code='NAMM000001')]}
        for url in ('https://new.gov.it/','http://new.edu.it/','https://user@new.edu.it/'):
            found=build_sources([],directory,self.refs(url))
            self.assertEqual(len(found),2)
            self.assertFalse(any(s.get('burc_ipa_reference_codes') for s in found))


    def test_documented_raw_codes_are_preserved(self):
        from school_burc import load_references
        refs=load_references()
        for raw,code in [('NAIC8D00D','NAIC8BD00D'),('NAMMOAXOOB','NAMM0AX00B'),
                         ('CEEE04500P','CEIC8BK00X'),('SAIC8BJOOC','SAIC8BJ00C')]:
            self.assertIn(raw,{r['code'] for r in refs['references']})
            self.assertEqual(refs['aliases'][raw]['current_codes'],[code])
            self.assertTrue(refs['aliases'][raw]['evidence'])
