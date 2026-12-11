"""Operational rehearsal through regional.run_group, with synthetic fixtures only.

All network calls stubbed; actual PDF extraction, scanner, discovery,
adaptive routing, validation and source memory. No holdout, external scan,
data/state writes, Telegram or Pages.
"""
from datetime import datetime, timezone, timedelta
from email.utils import formatdate
import json
from unittest.mock import Mock, patch
from scanner import Crawler
from regional import run_group
from source_memory import SourceMemory, STATE_KEY
from validity import set_status
from pib.sourcememory_benchmark import pdf
from evidence import apply_amendments
from dedup import deduplicate
from smart_validator import VERSION

BASE="https://integration.example.it"
SRC={"id":"integration-demo","name":"Scuola demo","sector":"Scuole",
     "province":"Napoli","url":BASE+"/listing"}
START=datetime(2026,12,10,8,tzinfo=timezone.utc)

def run(memory_enabled):
    prior={}
    progress={}
    days=[]
    archived=pdf("01/12/2026")
    for day in range(2):
        now=START+timedelta(days=day)
        date=now.date().isoformat()
        active=pdf("20/12/2026" if day==0 else "27/12/2026")
        nested=pdf("29/12/2026")
        listing=('<main><a href="/archive.pdf">Avviso pubblico selezione psicologo archivio</a>'
                 '<a href="/active.pdf">Avviso pubblico selezione psicologo attivo</a>'
                 '<a href="/section">Scuola viva</a>'
                 '<a href="/negative">Graduatoria definitiva selezione psicologo</a></main>')
        pages={
            BASE+"/listing":listing.encode(),
            BASE+"/section":b'<main><a href="/hidden">Avviso di selezione psicoterapeuta</a></main>',
            BASE+"/hidden":b'<main><h1>Avviso di selezione psicoterapeuta</h1><a href="/download/1">Scarica</a></main>',
            BASE+"/download/1":b'<main><a href="/bando-psicologo.pdf">Bando</a></main>',
            BASE+"/negative":b'<main>Graduatoria definitiva.</main>',
            BASE+"/archive.pdf":archived,
            BASE+"/active.pdf":active,
            BASE+"/bando-psicologo.pdf":nested,
        }
        calls=[]
        unknown=[]
        instances=[]
        def network(session,url,**kwargs):
            calls.append(url)
            if url not in pages:
                unknown.append(url)
                raise AssertionError("Unexpected synthetic request")
            body=pages[url]
            response=Mock()
            response.is_redirect=False
            response.status_code=200
            headers={"Content-Type":"application/pdf" if body.startswith(b"%PDF-") else "text/html",
                     "Date":formatdate(now.timestamp(),usegmt=True)}
            if url.endswith("/archive.pdf"):
                headers.update({"Cache-Control":"public, max-age=172800, immutable","ETag":'"archive"'})
            response.headers=headers
            response.iter_content.return_value=[body]
            response.__enter__=lambda self:self
            response.__exit__=lambda self,*args:None
            return response
        def reserve(crawler,url,*args):
            crawler.count+=1
            return True
        def create(*args,**kwargs):
            instance=Crawler(*args,**kwargs)
            instances.append(instance)
            return instance
        clock=Mock(wraps=datetime)
        clock.now.return_value=now
        with patch("regional.Crawler",side_effect=create), \
             patch("regional.SourceMemory",side_effect=lambda source,state:SourceMemory(source,state,now=now.timestamp())), \
             patch("scanner.datetime",clock), \
             patch.object(Crawler,"allowed",return_value=True), \
             patch.object(Crawler,"wait_for_host",reserve), \
             patch("requests.Session.get",network), \
             patch("requests.Session.request",side_effect=AssertionError("External network forbidden")):
            rows,diagnostics,requests=run_group([SRC],previous=prior,progress=progress,
                                               source_memory_enabled=memory_enabled)
        diag=diagnostics[0]
        if memory_enabled:
            checkpoint=diag.pop("source_memory_checkpoint")
            progress={STATE_KEY:{SRC["id"]:json.loads(json.dumps(checkpoint))}}
        found={}
        for row in rows:
            reused=row.pop("_source_memory_reused",False)
            row["first_seen"]=prior.get(row["id"],{}).get("first_seen",date)
            row["last_seen"]=prior.get(row["id"],{}).get("last_seen",date) if reused else date
            found[row["id"]]=row
        for key,row in prior.items():
            found.setdefault(key,dict(row))
        apply_amendments(found.values(),diagnostics)
        merged=deduplicate(found.values())
        for row in merged:
            set_status(row,date,date)
        prior={row["id"]:row for row in merged}
        expected={BASE+"/archive.pdf":"2026-12-01",
                  BASE+"/active.pdf":"2026-12-20" if day==0 else "2026-12-27",
                  BASE+"/hidden":"2026-12-29"}
        actual={row["url"]:row.get("deadline") for row in merged}
        quality=sum(len(reports) for reports in instances[0].pdf_quality.values())
        metrics=diag.get("acquisition",{})
        report={"day":day+1,"requests":requests,"catalog_matches":len(merged),
                "correct_catalog":actual==expected,"unknown_requests":len(unknown),
                "adaptive_section_read":BASE+"/section" in calls,
                "nested_pdf_read":BASE+"/bando-psicologo.pdf" in calls,
                "discovery_recovered":metrics.get("smart_discovery_recovered",0),
                "pdf_quality_reports":quality,"smart_validated":sum(row.get("smart_validator_version")==VERSION for row in merged),
                "memory_reused":metrics.get("source_memory_reused",0),
                "archive_requested":BASE+"/archive.pdf" in calls,
                "active_requested":BASE+"/active.pdf" in calls,
                "listing_requested":SRC["url"] in calls,
                "negative_in_catalog":BASE+"/negative" in actual,
                "source_status":diag["status"],
                "catalog":[[row["url"].replace(BASE,""),row.get("deadline"),row.get("status")] for row in sorted(merged,key=lambda r:r["url"])]}
        days.append(report)
    return days

def main():
    old,new=run(False),run(True)
    checks={
        "catalog_correct_and_equal":all(x["correct_catalog"] and y["correct_catalog"] and x["catalog"]==y["catalog"] for x,y in zip(old,new)),
        "adaptive_navigation":all(x["adaptive_section_read"] for x in new),
        "nested_attachment_recovery":all(x["nested_pdf_read"] and x["discovery_recovered"]>=1 for x in new),
        "native_pdf_extraction":all(x["pdf_quality_reports"]>=2 for x in new),
        "smart_validator_connected":all(x["smart_validated"]==3 for x in new),
        "memory_saves_one_request":new[1]["memory_reused"]==1 and not new[1]["archive_requested"] and sum(x["requests"] for x in new)<sum(x["requests"] for x in old),
        "active_and_listing_always_read":all(x["active_requested"] and x["listing_requested"] for x in new),
        "negative_not_promoted":all(not x["negative_in_catalog"] for x in old+new),
        "no_unknown_requests":all(not x["unknown_requests"] for x in old+new),
    }
    report={"role":"operational_rehearsal_synthetic_development_only",
            "checks":checks,"without_memory":old,"with_memory":new,
            "gate_passed":all(checks.values()),"holdout_read":False,"regional_scan":False,
            "production_enabled":False,"external_requests":0,
            "limitations":["Synthetic HTTP fixtures, not real coverage or independent accuracy.",
                           "Actual regional.run_group and catalogue transformation, not regional.main orchestration."]}
    print(json.dumps(report,indent=2))
    assert report["gate_passed"]

if __name__=="__main__":
    main()
