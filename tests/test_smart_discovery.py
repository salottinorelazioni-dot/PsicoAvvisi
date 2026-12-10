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
