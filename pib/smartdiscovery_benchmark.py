"""Development-only discovery comparison, synthetic HTML + actual synthetic PDF bytes."""
import json
from io import BytesIO
from unittest.mock import patch,Mock
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject,DictionaryObject,NameObject
from bs4 import BeautifulSoup
from scanner import Crawler,canonical
from smart_discovery import recover,legacy_links
from hashlib import sha256
from acquisition import public_links

ROOT="https://ente.example.it/avviso"
def u(path): return canonical(ROOT,path)
def pdf_bytes():
    w=PdfWriter()
    p=w.add_blank_page(width=595,height=842)
    p[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({
        NameObject("/F1"):DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})})})
    stream=DecodedStreamObject()
    stream.set_data(b"BT /F1 14 Tf 50 700 Td (Avviso pubblico selezione psicologo professionista esterno. Domanda entro 20/01/2027.) Tj ET")
    p[NameObject("/Contents")]=w._add_object(stream)
    out=BytesIO();w.write(out);return out.getvalue()

def fixtures():
    return [
        ("S01",'<main><a href="/bando.pdf">Bando</a></main>',{},["/bando.pdf"]),
        ("S02",'<main><a href="/bando.pdf"><img src="icon.png"></a></main>',{},["/bando.pdf"]),
        ("S03",'<main><a href="/download/1">Scarica</a></main>',{"/download/1":'<main><a href="/bando.pdf">Bando</a></main>'},["/bando.pdf"]),
        ("S04",'<main><a href="/download/1">Scarica</a></main>',{"/download/1":'<main><a href="/file/1">Download</a></main>',"/file/1":'<main><object data="/bando.pdf" type="application/pdf"></object></main>'},["/bando.pdf"]),
        ("S05",'<main><a href="/download/1">Scarica</a><div class="related"><a href="/other.pdf"><img src="icon.png"></a></div></main>',{"/download/1":'<main><a href="/bando.pdf">Bando</a></main>'},["/bando.pdf"]),
        ("S06",'<main><a href="/download/blocked">Scarica</a></main>',{},[]),
        ("S07",'<main><a href="/download/1">Scarica</a></main>',{"/download/1":'<main><a href="/download/1">Scarica</a></main>'},[]),
        ("S08",'<main><a href="/file/notice" download aria-label="Scarica bando"></a></main>',{},["/file/notice"]),
    ]

def run_case(markup,pages,expected,smart):
    data=pdf_bytes()
    target_hash=sha256(data).hexdigest()
    bodies={u(ROOT):markup.encode(),**{u(k):v.encode() for k,v in pages.items()}}
    for path in expected+["/other.pdf"]:
        bodies[u(path)]=data
    crawler=Crawler(max_requests=16)
    calls=[]
    def network(url,**kwargs):
        calls.append(url)
        body=bodies[url]
        response=Mock()
        response.status_code=200;response.is_redirect=False
        response.headers={"Content-Type":"application/pdf" if body.startswith(b"%PDF-") else "text/html"}
        response.iter_content.return_value=[body]
        response.__enter__=lambda self:self
        response.__exit__=lambda self,*args:None
        return response
    def allowed(url):
        return url!=u("/download/blocked")
    def reserve(url):
        crawler.count+=1
        return True
    failed=[]
    def fetch(url):
        try:return crawler.get(url)
        except Exception:
            failed.append(url);return None
    with patch.object(crawler,"allowed",side_effect=allowed),patch.object(crawler,"wait_for_host",side_effect=reserve),patch.object(crawler.session,"get",side_effect=network):
        root=fetch(ROOT)
        initial=[url for _,url in legacy_links(root[2])]
        used=set()
        def available(url):
            if url in used or len(used)>=16:return False
            used.add(url);return True
        if smart:
            rows,extra=recover(ROOT,initial,lambda x:crawler.discovery_links.get(x,[]),fetch,available=available)
        else:
            rows=[]
            for url in initial:
                if available(url):
                    row=fetch(url)
                    if row and row[0] in ("pdf","docx","zip"):rows.append((url,row))
            extra=0
    crawler.session.close()
    authentic={url for url,row in rows if row[0]=="pdf" and crawler.pdf_hashes.get(row[3])==target_hash}
    expected_urls={u(p) for p in expected}
    return {"found":len(authentic&expected_urls),"unexpected":len(authentic-expected_urls),
            "requests":len(calls),"extra_attempts":extra,"blocked_not_fetched":u("/download/blocked") not in calls}

def main():
    rows=[]
    for cid,markup,pages,expected in fixtures():
        old=run_case(markup,pages,expected,False)
        new=run_case(markup,pages,expected,True)
        rows.append({"id":cid,"expected":len(expected),"legacy":old,"smart":new})
    report={"role":"synthetic_development_only","cases":rows,
            "expected":sum(x["expected"] for x in rows),
            "legacy_found":sum(x["legacy"]["found"] for x in rows),
            "smart_found":sum(x["smart"]["found"] for x in rows),
            "legacy_requests":sum(x["legacy"]["requests"] for x in rows),
            "smart_requests":sum(x["smart"]["requests"] for x in rows),
            "holdout_read":False,"regional_scan":False,"production_enabled":False}
    print(json.dumps(report,indent=2))
    assert report["smart_found"]>report["legacy_found"]
    assert report["smart_found"]==report["expected"]
    assert all(x["smart"]["found"]>=x["legacy"]["found"] and not x["smart"]["unexpected"] and x["smart"]["blocked_not_fetched"] for x in rows)

if __name__=="__main__":
    main()
