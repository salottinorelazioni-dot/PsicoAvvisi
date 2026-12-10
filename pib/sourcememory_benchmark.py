"""Offline multi-day end-to-end benchmark; no real source, holdout or publication."""
import json
from datetime import datetime,timezone,timedelta
from email.utils import formatdate
from io import BytesIO
from unittest.mock import patch,Mock
from pypdf import PdfWriter, PdfReader
import requests
from pypdf.generic import DecodedStreamObject,DictionaryObject,NameObject
from scanner import Crawler
from source_memory import SourceMemory
from validity import set_status

BASE="https://memory.example.it"
SRC={"id":"memory-demo","name":"Ente demo","sector":"Scuole","province":"Napoli","url":BASE+"/listing"}
START=datetime(2026,12,10,8,tzinfo=timezone.utc)
def pdf(deadline):
    w=PdfWriter()
    p=w.add_blank_page(width=595,height=842)
    p[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({
        NameObject("/F1"):DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})})})
    stream=DecodedStreamObject()
    stream.set_data(("BT /F1 12 Tf 50 700 Td (Avviso pubblico selezione psicologo professionista esterno.) Tj 0 -25 Td (Presentare domanda entro il "+deadline+".) Tj ET").encode())
    p[NameObject("/Contents")]=w._add_object(stream)
    out=BytesIO();w.write(out);return out.getvalue()

def fixtures():
    # The origin promises historical PDF freshness for 48 h; changes only
    # after that window. Active PDF changes on day 1 and must be fetched daily.
    archive0=pdf("01/12/2026")
    archive2=pdf("20/12/2026")
    active0=pdf("20/12/2026")
    active1=pdf("27/12/2026")
    new=pdf("28/12/2026")
    for day in range(4):
        docs={"archive.pdf":(archive0,'"arch0"',True) if day<2 else (archive2,'"arch2"',True),
              "active.pdf":(active0,'"act0"',False) if day==0 else (active1,'"act1"',False)}
        if day>=1:docs["new.pdf"]=(new,'"new"',False)
        if day>=3:docs.pop("new.pdf")
        # Distinct titles ensure notice identity; the listing is read daily.
        links=[f'<a href="/{name}">Avviso pubblico selezione psicologo {name[:-4]}</a>' for name in docs]
        yield day,docs,("<main>"+"".join(links)+"</main>").encode()

def run(enabled):
    previous={}
    state=None
    days=[]
    total=0
    confirmed=[]
    catalogs=[]
    for day,docs,listing in fixtures():
        now=START+timedelta(days=day)
        date=now.date().isoformat()
        clock=Mock(wraps=datetime)
        clock.now.return_value=now
        memory=SourceMemory(SRC,state,now=now.timestamp()) if enabled else None
        crawler=Crawler(max_requests=16,source_memory=memory)
        calls=[]
        def network(url,**kwargs):
            calls.append(url)
            response=Mock()
            response.is_redirect=False
            response.status_code=200
            if url==SRC["url"]:
                body=listing
                headers={"Content-Type":"text/html","Date":formatdate(now.timestamp(),usegmt=True)}
            else:
                body,etag,immutable=docs[url.rsplit("/",1)[-1]]
                headers={"Content-Type":"application/pdf","Date":formatdate(now.timestamp(),usegmt=True),"ETag":etag,
                         "Cache-Control":"public, max-age=172800, immutable" if immutable else "no-cache"}
                if (kwargs.get("headers") or {}).get("If-None-Match")==etag:
                    response.status_code=304
                    body=b""
            response.headers=headers
            response.iter_content.return_value=[body]
            response.__enter__=lambda self:self
            response.__exit__=lambda self,*args:None
            return response
        def reserve(url):
            crawler.count+=1
            return True
        try:
            with patch("scanner.datetime",clock),patch.object(crawler,"allowed",return_value=True),patch.object(crawler,"wait_for_host",side_effect=reserve),patch.object(crawler.session,"get",side_effect=network):
                rows,diag=crawler.scan(SRC,previous)
        finally:crawler.session.close()
        if enabled:
            state=json.loads(json.dumps(diag.pop("source_memory_checkpoint")))
        # Same preservation of historical rows used by regional.py; no false
        # last_seen update for memory-reused originals.
        found={}
        for row in rows:
            reused=row.pop("_source_memory_reused",False)
            row["last_seen"]=previous.get(row["id"],{}).get("last_seen",date) if reused else date
            set_status(row,date,date)
            found[row["id"]]=row
        for key,row in previous.items():
            found.setdefault(key,dict(row))
        for row in found.values():set_status(row,date,date)
        previous=found
        values=sorted([row["url"].rsplit("/",1)[-1],row.get("deadline"),row.get("status")] for row in found.values())
        current=sorted([row["url"].rsplit("/",1)[-1],row.get("deadline")] for row in rows if row.get("deadline_document_read") and row.get("recruitment_evidence"))
        confirmed.append(current)
        catalogs.append(values)
        total+=len(calls)
        # Metadata-only diagnostics for synthetic fixtures, no original text.
        receipt=crawler.pdf_receipts.get(BASE+"/archive.pdf",{})
        quality=crawler.pdf_quality.get(receipt.get("sha256"),[])
        days.append({"day":day+1,"requests":len(calls),"reused":diag["acquisition"].get("source_memory_reused",0),
                     "memory_records":len(state.get("records",{})) if enabled else 0,
                     "archive_quality_flags":quality[0]["flags"] if quality else [],
                     "confirmed":len(current),"catalog":len(values),"archived_requested":BASE+"/archive.pdf" in calls,
                     "active_requested":BASE+"/active.pdf" in calls,"listing_requested":SRC["url"] in calls})
    return {"requests":total,"days":days,"confirmed":confirmed,"catalog":catalogs}

def fixture_poppler(path,mode):
    """Deterministic view for unit tests only; CLI benchmark uses real Poppler."""
    return [p.extract_text() or "" for p in PdfReader(path).pages]


def retry_recovery():
    """End-to-end explicit 429 Retry-After across separate scanner instances."""
    previous={}
    state=None
    days=[]
    url=BASE+"/retry.pdf"
    other=BASE+"/other.pdf"
    for day in range(4):
        now=START+timedelta(days=day)
        date=now.date().isoformat()
        clock=Mock(wraps=datetime)
        clock.now.return_value=now
        memory=SourceMemory(SRC,state,now=now.timestamp())
        crawler=Crawler(max_requests=16,source_memory=memory)
        calls=[]
        def network(target,**kwargs):
            calls.append(target)
            response=Mock()
            response.is_redirect=False
            response.status_code=200
            if target==SRC["url"]:
                links='<a href="/retry.pdf">Avviso pubblico selezione psicologo</a>'
                if day>=2:
                    links+='<a href="/other.pdf">Avviso pubblico selezione psicoterapeuta</a>'
                body=("<main>"+links+"</main>").encode()
                headers={"Content-Type":"text/html"}
            elif target==url and day in (1,2):
                response.status_code=429
                response.raise_for_status.side_effect=requests.HTTPError("429",response=response)
                body=b""
                headers={"Retry-After":"90000"}
            else:
                body=pdf("29/12/2026" if target==other else "20/12/2026" if day==0 else "27/12/2026")
                headers={"Content-Type":"application/pdf","Cache-Control":"no-cache","ETag":'"other"' if target==other else f'"retry{day}"'}
            response.headers={**headers,"Date":formatdate(now.timestamp(),usegmt=True)}
            response.iter_content.return_value=[body]
            response.__enter__=lambda self:self
            response.__exit__=lambda self,*args:None
            return response
        def reserve(target):
            crawler.count+=1
            return True
        try:
            with patch("scanner.datetime",clock),patch.object(crawler,"allowed",return_value=True),patch.object(crawler,"wait_for_host",side_effect=reserve),patch.object(crawler.session,"get",side_effect=network):
                rows,diag=crawler.scan(SRC,previous)
        finally:crawler.session.close()
        state=json.loads(json.dumps(diag.pop("source_memory_checkpoint")))
        found={}
        for row in rows:
            row["last_seen"]=date
            found[row["id"]]=row
        for key,row in previous.items():
            found.setdefault(key,dict(row))
        for row in found.values():
            set_status(row,date,date)
        previous=found
        row=next((r for r in found.values() if r["url"]==url),{})
        second=next((r for r in found.values() if r["url"]==other),{})
        days.append({"day":day+1,"retry_requested":url in calls,"other_requested":other in calls,
                     "deadline":row.get("deadline"),"status":row.get("status"),
                     "deadline_document_read":row.get("deadline_document_read"),
                     "other_deadline":second.get("deadline"),"source_status":diag["status"],
                     "deferred":diag["acquisition"].get("acquisition_source_memory_retry_after",0)})
    passed=(
        [x["retry_requested"] for x in days]==[True,True,False,True]
        and [x["deadline"] for x in days]==["2026-12-20","2026-12-20","2026-12-20","2026-12-27"]
        and [x["status"] for x in days]==["scadenza rilevata","da ricontrollare","da ricontrollare","scadenza rilevata"]
        and all(x["deadline_document_read"] for x in days)
        and days[1]["source_status"]=="partial" and days[2]["source_status"]=="partial"
        and days[2]["deferred"]==1 and days[2]["other_requested"] and days[2]["other_deadline"]=="2026-12-29")
    return {"days":days,"passed":passed}

def compare():
    old,new=run(False),run(True)
    expected=[
        [["active.pdf","2026-12-20"],["archive.pdf","2026-12-01"]],
        [["active.pdf","2026-12-27"],["archive.pdf","2026-12-01"],["new.pdf","2026-12-28"]],
        [["active.pdf","2026-12-27"],["archive.pdf","2026-12-20"],["new.pdf","2026-12-28"]],
        [["active.pdf","2026-12-27"],["archive.pdf","2026-12-20"]],
    ]
    passed=(old["confirmed"]==new["confirmed"]==expected and old["catalog"]==new["catalog"]
            and new["requests"]<old["requests"] and new["days"][1]["reused"]==1
            and new["days"][2]["archived_requested"] and new["days"][3]["archived_requested"]
            and all(x["active_requested"] and x["listing_requested"] for x in new["days"]))
    retry=retry_recovery()
    return {"role":"synthetic_development_only","baseline":old,"memory":new,"retry_recovery":retry,"gate_passed":passed and retry["passed"],
            "holdout_read":False,"regional_scan":False,"production_enabled":False,
            "limitations":["Synthetic compliant HTTP cache contract, no real-world savings estimate. Archive changes only after freshness window. Removed listing retained by existing archive policy."]}
if __name__=="__main__":
    report=compare()
    print(json.dumps(report,indent=2))
    assert report["gate_passed"]
