"""Authentic cancellation recognition and scoped catalogue field roundtrip.
No original text, PDFs, or new catalogue persisted. Explicit public hrefs only.
"""
import json
from pathlib import Path
from scanner import Crawler
from evidence import linked_amendment,apply_amendments
from smart_validator import cancellation_fact,match_verified_cancellations,protocol_identity
from validity import set_status
from smart_discovery import failure_category
from dedup import url_key
from urllib.parse import unquote

REGISTER=Path(__file__).with_name("smartvalidator-cancellation-register-04.json")
def key(url):return url_key(url).replace("%20"," ")
def case_run(case):
    crawler=Crawler(max_requests=16)
    row={"id":case["id"],"recognition":False,"catalog_correct":0,"catalog_expected":len(case["originals"]),"baseline_catalog_correct":0}
    try:
        root=crawler.get(case["page"])
        if root[0]!="html":raise RuntimeError("root not html")
        actual={key(u):u for _,u in root[2]}
        if key(case["act"]) not in actual:raise RuntimeError("act not published in acquired links")
        def read(url):
            if key(url) not in actual:raise RuntimeError("original not linked")
            p=crawler.get(actual[key(url)])
            if p[0]!="pdf":raise RuntimeError("not pdf")
            sha=crawler.pdf_hashes.get(p[3])
            quality=crawler.pdf_quality.get(sha,[])
            if not sha or len(quality)!=1 or quality[0].get("flags"):raise RuntimeError("unresolved original")
            return p[3],p[1],sha,quality[0]
        u,b,sha,quality=read(case["act"])
        fact=cancellation_fact(case["title"],u,b)
        row.update(status="readable",act_sha256=sha,ocr_selected=sum(p["selected"]=="ocr" for p in quality["pages"]),
                   recognition=bool(fact and fact["type"]==case["expected_type"]),
                   baseline_recognition=bool(linked_amendment(case["title"],u,root[2],b)),
                   protocol_refs=fact.get("protocol_refs",[]) if fact else [])
        originals=[];records=[];results=[]
        for item in case["originals"]:
            try:
                ou,ob,os,_=read(item["url"])
                ident=protocol_identity(ob)
                results.append({"sha256":os,"identity_matches":list(ident or [])==item["protocol"],"expected_cancelled":item["expected_cancelled"]})
                originals.append((ou,ob))
                records.append({"url":ou,"source_id":"dev-school","sector":"Scuole","validity_version":2})
            except Exception as exc:
                results.append({"status":failure_category(exc),"expected_cancelled":item["expected_cancelled"]})
        if len(records)==len(case["originals"]) and records:
            updates=match_verified_cancellations([(case["title"],u,b)],originals)
            baseline=[dict(r) for r in records]
            prior=linked_amendment(case["title"],u,root[2],b)
            apply_amendments(baseline,[{"id":"dev-school","amendments":[prior] if prior else []}])
            apply_amendments(records,[{"id":"dev-school","amendments":updates}])
            for i,r in enumerate(records):
                set_status(r,"2026-12-10","now");set_status(baseline[i],"2026-12-10","now")
                expected=case["originals"][i]["expected_cancelled"]
                correct=(r["status"] in ("annullato","revocato"))==expected and results[i]["identity_matches"]
                results[i].update(actual_status=r["status"],baseline_status=baseline[i]["status"],correct=correct)
                row["catalog_correct"]+=int(correct)
                row["baseline_catalog_correct"]+=int((baseline[i]["status"] in ("annullato","revocato"))==expected)
            row["matched_updates"]=len(updates)
        row["original_results"]=results
    except Exception as exc:
        row["status"]=failure_category(exc)
    finally:
        row["requests"]=crawler.count; crawler.session.close()
    return row

def main():
    register=json.loads(REGISTER.read_text());assert register["role"]=="known_development_only"
    rows=[case_run(c) for c in register["cases"]]
    report={"role":"authentic_cancellation_development_only","cases":rows,
            "recognition":sum(r["recognition"] for r in rows),"expected_recognition":len(rows),
            "catalog_correct":sum(r["catalog_correct"] for r in rows),"catalog_expected":sum(r["catalog_expected"] for r in rows),
            "baseline_catalog_correct":sum(r["baseline_catalog_correct"] for r in rows),
            "requests":sum(r["requests"] for r in rows),"holdout_read":False,"regional_scan":False}
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
