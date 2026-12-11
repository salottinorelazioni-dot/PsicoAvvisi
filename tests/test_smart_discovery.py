import unittest
from bs4 import BeautifulSoup
from scanner import canonical
from smart_discovery import scoped_links,recover,legacy_links

ROOT="https://ente.example.it/avviso/1"
def u(path): return canonical(ROOT,path)
def parse(html,url=ROOT):
    soup=BeautifulSoup(html,"html.parser")
    return scoped_links(soup.select_one("main"),url,canonical)
def html(url): return ("html","pagina intermedia",[],url)
def pdf(url): return ("pdf","Avviso pubblico per psicologo",[],url)

class SmartDiscoveryTests(unittest.TestCase):
    def test_scoped_unlabelled_pdf_and_embed(self):
        links=parse('<main><a href="/bando.pdf"><img src="icon.png"></a><object data="/avviso.pdf" type="application/pdf"></object><aside><a href="/other.pdf">Bando</a></aside><a href="https://evil.example/x.pdf">Bando</a><a href="/archivio">Tutti i bandi</a></main>')
        self.assertEqual({x[2] for x in links},{u("/bando.pdf"),u("/avviso.pdf")})

    def test_wrapper_chain_and_no_html_evidence(self):
        a,b,c=u("/download/1"),u("/file/1"),u("/bando.pdf")
        graph={ROOT:parse('<main><a href="/download/1">Scarica</a></main>'),
               a:parse('<main><a href="/file/1">Download</a></main>',a),
               b:parse('<main><a href="/bando.pdf">Bando</a></main>',b)}
        fetched=[]
        def fetch(url):
            fetched.append(url)
            return pdf(url) if url==c else html(url)
        result,extra=recover(ROOT,[],lambda x:graph.get(x,[]),fetch,available=lambda x:True)
        self.assertEqual([x[0] for x in result],[c])
        self.assertEqual(fetched,[a,b,c])
        self.assertEqual(extra,3)

    def test_robots_denial_not_bypassed_and_no_external_branch(self):
        a=u("/download/1")
        calls=[]
        result,_=recover(ROOT,[],lambda x:[(0,"Scarica",a),(0,"Bando","https://elsewhere.test/bando.pdf")],
                         lambda x:calls.append(x),available=lambda x:True)
        self.assertEqual(calls,[a])
        self.assertEqual(result,[])

    def test_limits_and_cycles(self):
        links=[(0,"Bando",u("/file/"+str(n))) for n in range(20)]
        calls=[]
        def fetch(x):
            calls.append(x)
            return html(x)
        result,extra=recover(ROOT,[],lambda x:links,fetch,available=lambda x:True,max_extra=3)
        self.assertEqual(len(calls),3)
        self.assertEqual(extra,3)
        self.assertEqual(result,[])

    def test_legacy_preserved_and_global_budget(self):
        a,b=u("/existing.pdf"),u("/new.pdf")
        calls=[]
        def fetch(x):
            calls.append(x)
            return pdf(x)
        result,_=recover(ROOT,[a],lambda x:[(0,"Bando",b)],fetch,available=lambda x:x!=b)
        self.assertEqual(calls,[a])
        self.assertEqual([x[0] for x in result],[a])
        self.assertEqual(legacy_links([("Bando",a)]),[("Bando",a)])

    def test_related_and_forms_excluded(self):
        self.assertEqual(parse('<main><div class="related"><a href="/other.pdf">Bando</a></div><form><a href="/form.pdf">Scarica</a></form></main>'),[])

    def test_generic_document_listing_not_new_link(self):
        self.assertEqual(parse('<main><a href="/news">Documenti</a><a href="/archivio">Tutti i bandi</a></main>'),[])


    def test_contextual_file_type_single_card_only(self):
        links=parse('<main><div><a href="/id/1">Apri</a><span>PDF - 750 kb</span></div><div><a href="/news/1">Apri</a><a href="/news/2">Apri</a><span>PDF - 750 kb</span></div></main>')
        self.assertEqual([x[2] for x in links],[u("/id/1")])

    def test_alias_deduplication_by_final(self):
        a,b,c=u("/first.pdf"),u("/second.pdf"),u("/original.pdf")
        rows,_=recover(ROOT,[a,b],lambda x:[],lambda x:pdf(c),available=lambda x:True)
        self.assertEqual([x[0] for x in rows],[a])

    def test_failure_diagnostics(self):
        import requests
        from smart_discovery import failure_category,access_challenge
        response=requests.Response()
        response.status_code=403
        self.assertEqual(failure_category(requests.HTTPError("secret",response=response)),"http_403")
        self.assertEqual(failure_category(requests.Timeout("secret")),"timeout")
        self.assertEqual(failure_category(RuntimeError("robots.txt: accesso non consentito")),"robots_denied")
        self.assertEqual(failure_category(RuntimeError("robots.txt HTTP 503")),"robots_unavailable")
        self.assertTrue(access_challenge(BeautifulSoup("<title>Just a moment...</title>","html.parser")))
        self.assertFalse(access_challenge(BeautifulSoup("<title>Avviso pubblico</title>","html.parser")))

    def test_end_to_end_scan_preserves_original(self):
        from scanner import Crawler
        from unittest.mock import patch,Mock
        from pib.smartdiscovery_benchmark import pdf_bytes
        crawler=Crawler(max_requests=16)
        self.addCleanup(crawler.session.close)
        listing=u("/listing")
        detail=u("/detail")
        wrapper=u("/download/1")
        original=u("/bando.pdf")
        title="Avviso pubblico selezione psicologo"
        bodies={listing:('<main><a href="/detail">'+title+'</a></main>').encode(),
                detail:('<main><h1>'+title+'</h1><a href="/download/1">Scarica</a></main>').encode(),
                wrapper:b'<main><div><a href="/bando.pdf">Bando</a><span>PDF - 15 kb</span></div></main>',
                original:pdf_bytes()}
        calls=[]
        def network(url,**kwargs):
            calls.append(url)
            body=bodies[url]
            r=Mock()
            r.status_code=200;r.is_redirect=False
            r.headers={"Content-Type":"application/pdf" if body.startswith(b"%PDF-") else "text/html"}
            r.iter_content.return_value=[body]
            r.__enter__=lambda self:self
            r.__exit__=lambda self,*args:None
            return r
        def reserve(url):
            crawler.count+=1
            return True
        src={"id":"test","name":"Ente test","province":"Napoli","sector":"Scuole","url":listing}
        with patch.object(crawler,"allowed",return_value=True),patch.object(crawler,"wait_for_host",side_effect=reserve),patch.object(crawler.session,"get",side_effect=network):
            rows,_=crawler.scan(src)
        self.assertIn(original,calls)
        self.assertTrue(any(original in row.get("documents",[]) for row in rows))
        row=next(row for row in rows if original in row.get("documents",[]))
        self.assertEqual(row.get("primary_document_url"),original)
        self.assertNotIn(wrapper,row["documents"])


    def test_published_base_preserves_origin(self):
        from smart_discovery import document_base
        url=u("/home/bandi")
        soup=BeautifulSoup('<head><base href="/"></head><main><a href="uploads/bando.pdf">Bando</a></main>',"html.parser")
        base=document_base(soup,url,canonical)
        self.assertEqual(base,u("/"))
        self.assertEqual(scoped_links(soup.main,url,canonical,resolution_base=base)[0][2],u("/uploads/bando.pdf"))
        bad=BeautifulSoup('<head><base href="https://elsewhere.test/"></head>',"html.parser")
        self.assertEqual(document_base(bad,url,canonical),url)

    def test_base_link_comparison_keeps_baseline_unmodified(self):
        from scanner import Crawler
        from unittest.mock import patch,Mock
        from pib.smartdiscovery_benchmark import pdf_bytes
        crawler=Crawler(max_requests=16)
        self.addCleanup(crawler.session.close)
        detail=u("/home/bandi")
        original=u("/uploads/bando.pdf")
        wrong=u("/home/uploads/bando.pdf")
        bodies={detail:b'<html><head><base href="/"></head><main><a href="uploads/bando.pdf">Bando</a></main></html>',
                original:pdf_bytes()}
        calls=[]
        def network(url,**kwargs):
            calls.append(url)
            if url not in bodies:
                raise RuntimeError("unavailable")
            body=bodies[url]
            r=Mock()
            r.status_code=200;r.is_redirect=False
            r.headers={"Content-Type":"application/pdf" if body.startswith(b"%PDF-") else "text/html"}
            r.iter_content.return_value=[body]
            r.__enter__=lambda self:self
            r.__exit__=lambda self,*args:None
            return r
        def fetch(url):
            try:return crawler.get(url)
            except RuntimeError:return None
        def reserve(url):
            crawler.count+=1
            return True
        with patch.object(crawler,"allowed",return_value=True),patch.object(crawler,"wait_for_host",side_effect=reserve),patch.object(crawler.session,"get",side_effect=network):
            root=fetch(detail)
            initial=[target for _,target in legacy_links(root[2])]
            self.assertEqual(initial,[wrong])
            rows,_=crawler.discover_attachments(detail,initial,fetch,available=lambda x:True)
        self.assertEqual([x[0] for x in rows],[original])
        self.assertTrue(crawler.discovery_bases[detail])


    def test_receipt_is_not_readability(self):
        from scanner import Crawler
        from unittest.mock import patch,Mock
        from pypdf import PdfWriter
        from io import BytesIO
        writer=PdfWriter()
        writer.add_blank_page(width=595,height=842)
        buffer=BytesIO();writer.write(buffer);data=buffer.getvalue()
        crawler=Crawler(max_requests=8)
        self.addCleanup(crawler.session.close)
        url=u("/blank.pdf")
        r=Mock()
        r.status_code=200;r.is_redirect=False;r.headers={"Content-Type":"application/pdf"}
        r.iter_content.return_value=[data]
        r.__enter__=lambda self:self
        r.__exit__=lambda self,*args:None
        with patch.object(crawler,"allowed",return_value=True),patch.object(crawler,"wait_for_host",return_value=True),patch.object(crawler.session,"get",return_value=r),patch("scanner.ocr_pdf_pages",return_value={}):
            with self.assertRaises(RuntimeError):
                crawler.get(url)
        receipt=crawler.pdf_receipts[url]
        self.assertEqual(receipt["declared_pages"],1)
        self.assertFalse(receipt["readable"])
        self.assertNotIn(url,crawler.pdf_hashes)


    def test_literal_public_download_button_and_denials(self):
        target=u("/download/notice/?wpdmdl=123&refresh=456")
        links=parse('<main><a href="#" class="wpdm-download-link download-on-click" data-downloadurl="/download/notice/?wpdmdl=123&amp;refresh=456">Scarica</a></main>')
        self.assertEqual([x[2] for x in links],[target])
        for markup in [
            '<main><a href="#" class="wpdm-download-link" data-downloadurl="https://elsewhere.test/?wpdmdl=123">Scarica</a></main>',
            '<main><a href="#" class="wpdm-download-link" data-downloadurl="/download/?wpdmdl=123&amp;password=secret">Scarica</a></main>',
            '<main><a href="#" class="wpdm-download-link" data-lock="1" data-downloadurl="/download/?wpdmdl=123">Scarica</a></main>',
            '<main><form><a href="#" class="wpdm-download-link" data-downloadurl="/download/?wpdmdl=123">Scarica</a></form></main>',
            '<main><a href="#" class="other" data-downloadurl="/download/?wpdmdl=123">Scarica</a></main>',
        ]:
            self.assertEqual(parse(markup),[])

    def test_pdfjs_viewer_uses_only_declared_file(self):
        links=parse('<main><iframe src="/pdfjs/web/viewer.html?file=%2Fnotice%2Fbando.pdf"></iframe></main>')
        self.assertEqual([x[2] for x in links],[u("/notice/bando.pdf")])
        self.assertEqual(parse('<main><iframe src="/pdfjs/web/viewer.html?file=https%3A%2F%2Felsewhere.test%2Fbando.pdf"></iframe></main>'),[])
