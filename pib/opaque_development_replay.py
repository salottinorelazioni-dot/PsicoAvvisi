"""Paired opaque-label routing on known development originals only.

Fetch each official page/PDF once using Crawler.get (robots and budgets).
Replay both versions on identical readable originals and reconstructed board rows.
No document text or individual predictions outside process memory.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CASES=[
    ("02","B02","Scuole","cd477145cc7ae7091b2b1756c1dc00ccf2a846951b3b5d0499bfdd2979bec115"),
    ("02","B04","Scuole","ecf49ae6d5eb5e94301d51ed27911839455ebb03e16010c09bd7a716deb08104"),
    ("04","D01","Sanità","09ed684c6cac6e56c8ef1b21838355d23c3c15009dd3bc31033f9cecebfed1ec"),
    ("04","D02","Sanità","a6d8799335edafd8206d753bf11df049838f909e006de611565adc762ccb4b0e"),
]

def replay(checkout):
    sys.path.insert(0,str(checkout.resolve()))
    from scanner import (Crawler, retain_notice, classify_detail, norm, hit, ISSUED_CALL, PROFESSIONAL_APPLICATION, REQUIREMENT, BODYROLE, ROLE, EXCLUSIVE_INTERNAL, MANDATORY_INTERNAL, application_form_only, recruitment_signal)
    from dedup import deduplicate
    result=[]
    for item in json.load(sys.stdin):
        root="https://dev.example/"
        page=root+"scheda"
        pdf=root+"bando.pdf"
        companion=root+"documento.pdf"
        companion_text=item.get("companion")
        c=Crawler(40)
        def get(url,**kwargs):
            c.count+=1
            if url==root:
                response=("html","Elenco",[("Bando",page)],url)
                files=[pdf] if companion_text is None else [pdf,companion]
                c.institutional_attachments[root]={page:(pdf,files)}
            elif url==page:
                links=[] if companion_text is None else [("Bando integrale",companion)]
                response=("html","Scheda",links,url)
            elif url==pdf:
                response=("pdf",item["text"],[],url)
            elif url==companion and companion_text is not None:
                response=("pdf",companion_text,[],url)
            else:
                raise RuntimeError("Unexpected replay URL")
            c.cache[url]=response
            return response
        c.get=get
        try:
            rows,diag=c.scan(dict(id="dev",url=root,name="Ente",sector=item["sector"],province="NA"))
            b=norm(item["text"])
            flags=dict(indiction=bool(ISSUED_CALL.search(b)), application=hit(PROFESSIONAL_APPLICATION,b),
                       profile=hit(REQUIREMENT,b) or hit(BODYROLE+r'(?:'+ROLE+')',b),
                       internal=hit(EXCLUSIVE_INTERNAL,b) or bool(MANDATORY_INTERNAL.search(b)),
                       form=application_form_only(b), recruitment=bool(recruitment_signal("Bando",b)))
            result.append(dict(flags=flags,listing=diag["pages"],detail=diag["details"],read=diag["acquisition"].get("documents_read",0),
                               pdf_found=int(pdf in c.cache),pdf_readable=int(bool(c.cache.get(pdf,('', ''))[1].strip())),requests=c.count,
                               classified=len(rows),catalog=len(deduplicate(row for row in rows if retain_notice(row)))))
        finally:
            c.session.close()
    print(json.dumps(result))

def capture():
    sys.path.insert(0,str(ROOT))
    from scanner import Crawler
    from smart_discovery import failure_category
    from dedup import url_key
    crawler=Crawler(max_requests=24)
    inputs=[]
    stages=dict(configured=len(CASES),page_reached=0,attachment_linked=0,readable=0,hash_verified=0)
    failures={}
    def fail(code):
        failures[code]=failures.get(code,0)+1
    try:
        for batch,case_id,sector,expected_hash in CASES:
            register=json.loads((ROOT/"pib"/f"smartdiscovery-development-register-{batch}.json").read_text())
            assert register["role"]=="known_development_only"
            case=next(x for x in register["cases"] if x["id"]==case_id)
            expected=case["expected"][0]
            crawler.ocr_count=0
            try:
                page=crawler.get(case["page"])
                if page[0]!="html":
                    fail("not_html"); continue
                stages["page_reached"]+=1
                links=[url for _,url in page[2]]+[url for _,_,url in crawler.discovery_links.get(page[3],[])]
                if not any(url_key(url)==url_key(expected) for url in links):
                    fail("attachment_not_linked"); continue
                stages["attachment_linked"]+=1
                doc=crawler.get(expected)
                if doc[0]!="pdf" or not doc[1].strip():
                    fail("not_readable_pdf"); continue
                stages["readable"]+=1
                if crawler.pdf_hashes.get(doc[3])!=expected_hash:
                    fail("changed_original"); continue
                stages["hash_verified"]+=1
                inputs.append(dict(text=doc[1],sector=sector))
            except Exception as exc:
                fail(failure_category(exc))
    finally:
        crawler.session.close()
    return inputs,stages,failures,crawler.count

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--baseline",type=Path)
    parser.add_argument("--mixed-principal",action="store_true")
    parser.add_argument("--replay",type=Path)
    args=parser.parse_args()
    if args.replay:
        replay(args.replay); return
    if not args.baseline:
        parser.error("--baseline required")
    inputs,stages,failures,requests=capture()
    def run(checkout,cases):
        proc=subprocess.run([sys.executable,__file__,"--replay",str(checkout)],
                            input=json.dumps(cases),text=True,capture_output=True,timeout=120)
        if proc.returncode:
            raise RuntimeError("Replay subprocess failed; document text not logged")
        return json.loads(proc.stdout)
    old,new=run(args.baseline,inputs),run(ROOT,inputs)
    assert len(old)==len(new)==len(inputs)
    def totals(rows):
        keys=("listing","detail","pdf_found","pdf_readable","read","classified","catalog","requests")
        return {key:sum(row[key] for row in rows) for key in keys}
    missed=[row for row in new if not row["classified"]]
    flag_counts={key:sum(row["flags"][key] for row in missed) for key in ("indiction","application","profile","internal","form","recruitment")}
    baseline=subprocess.check_output(["git","-C",str(args.baseline),"rev-parse","HEAD"],text=True).strip()
    report=dict(role="known_development_only",baseline=baseline,
        missed_count=len(missed),missed_evidence_counts=flag_counts,
        acquisition=stages,network_failures=failures,requests=requests,
        before=totals(old),after=totals(new),
        no_catalog_loss=all(a["catalog"]>=b["catalog"] for a,b in zip(new,old)),
        measured_gain=sum(x["catalog"] for x in new)-sum(x["catalog"] for x in old),
        regional_scan=False,production=False,holdout=False,
        limitation="Authentic hash-verified PDFs; reconstructed board labels, not live coverage or field accuracy.")
    if args.mixed_principal:
        mixed=[{**entry,"companion":"Graduatoria definitiva della selezione."} for entry in inputs]
        mixed_old,mixed_new=run(args.baseline,mixed),run(ROOT,mixed)
        report["mixed_principal"]=dict(before=totals(mixed_old),after=totals(mixed_new),
            matches_single_principal=all(row["catalog"]==reference["catalog"] for row,reference in zip(mixed_new,new)),
            limitation="Synthetic outcome attachment. Official primary PDFs and request budgets are identical in both replays.")
    print(json.dumps(report,indent=2))
if __name__=="__main__":
    main()
