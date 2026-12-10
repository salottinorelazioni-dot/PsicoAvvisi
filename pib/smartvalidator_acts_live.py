"""Targeted authentic development. No original text or PDF retained.
Gold is pre-registered; same bytes for baseline and candidate.
"""
import json
from pathlib import Path
from copy import deepcopy
from scanner import Crawler
from dedup import url_key
from evidence import linked_amendment
from validity import deadline,application_time
from smart_validator import validate,amendment_document,co_published_amendment
from pib.smartvalidator_live import baseline,values
from smart_discovery import failure_category

REGISTER=Path(__file__).with_name("smartvalidator-development-register-03.json")

def published_key(url):
    # Compare only literal space vs %20 representation. Preserve original href
    # for fetching; do not decode reserved URL characters or invent endpoints.
    return url_key(url).replace("%20"," ")

def run(case):
    crawler=Crawler(max_requests=16)
    row={"id":case["id"],"kind":case["kind"],"expected":case["expected"],"baseline_correct":[],"smart_correct":[]}
    try:
        # Page linkage is tested using actual published hrefs, not supplied to
        # the algorithm as fabricated anchor labels. Never fetch the original
        # from a separately identified external page if absent from the source.
        links=[];page=None
        if case.get("page"):
            page=crawler.get(case["page"])
            if page[0]!="html":raise RuntimeError("listing not HTML")
            links=page[2]
            actual={published_key(u):u for _,u in links}
            row["published_document"]=published_key(case["document"]) in actual
            row["published_original"]=published_key(case["original"]) in actual
            if not row["published_document"]:raise RuntimeError("registered document not linked")
        document=actual[published_key(case["document"])] if page else case["document"]
        obj=crawler.get(document)
        if obj[0]!="pdf" or not crawler.pdf_hashes.get(obj[3]):raise RuntimeError("unreadable document")
        u=obj[3];body=obj[1];sha=crawler.pdf_hashes[u]
        groups=crawler.pdf_alternatives.get(sha,[])
        reports=crawler.pdf_quality.get(sha,[])
        row.update(status="readable",sha256=sha,alternative_views=len(groups[0]) if len(groups)==1 else 0)
        if case["kind"] in ("proroga","revoca","rettifica"):
            prev=linked_amendment(case["title"],u,links,body) or {}
            fact=amendment_document(case["title"],u,body) or {}
            old={"type":prev.get("type"),"deadline":prev.get("deadline"),"time":application_time(prev.get("deadline_evidence")),"scope":prev.get("scope")}
            new={"type":fact.get("type"),"deadline":fact.get("deadline"),"time":fact.get("deadline_time"),"scope":fact.get("scope")}
            # No scoring of an absent date if the act itself wasn't recognized.
            if not prev:old={}
            if not fact:new={}
            if case["kind"]=="revoca" and row.get("published_original"):
                try:
                    original=crawler.get(actual[published_key(case["original"])])
                    if original[0]=="pdf":
                        co=co_published_amendment(case["title"],page[3],links,[(u,body),(document,body),(original[3],original[1]),(actual[published_key(case["original"])],original[1])])
                        row["automatic_identity_verified"]=bool(co and co.get("identity_verified"))
                        row["original_readable"]=True
                except Exception as exc:
                    row["original_error"]=failure_category(exc)
        else:
            before=baseline(u,body,case["title"]);after=deepcopy(before)
            validate(after,[(u,body)],original=u,views=groups[0] if len(groups)==1 and len(reports)==1 else [],
                     report=reports[0] if len(groups)==1 and len(reports)==1 else None)
            old=values(before);new=values(after)
            allocation=after.get("smart_validation",{}).get("role_allocations",[])
            new["allocation"]=sorted([r["role"],r["hours"]] for r in allocation)
            new["computed"]=sorted([r["role"],r["calculated_eur"]] for r in allocation if "calculated_eur" in r)
            row["alternative_deadline_recovered"]=bool(after.get("smart_validation",{}).get("deadline_recovered"))
            row["alternative_deadline_review"]=bool(after.get("smart_validation",{}).get("deadline_review_required"))
        gold=case["expected"]
        row.update(baseline_values={k:old.get(k) for k in gold},smart_values={k:new.get(k) for k in gold},
                   baseline_correct=[k for k,v in gold.items() if k in old and old[k]==v],
                   smart_correct=[k for k,v in gold.items() if k in new and new[k]==v])
    except Exception as exc:
        row["status"]=failure_category(exc)
    finally:
        row["requests"]=crawler.count
        crawler.session.close()
    return row

def main():
    register=json.loads(REGISTER.read_text())
    assert register["role"]=="known_development_only" and len(register["cases"])<=6
    rows=[run(case) for case in register["cases"]]
    report={"role":"authentic_smartvalidator_development_second","cases":rows,
            "expected_fields":sum(len(r["expected"]) for r in rows),
            "baseline_correct":sum(len(r["baseline_correct"]) for r in rows),
            "smart_correct":sum(len(r["smart_correct"]) for r in rows),
            "requests":sum(r["requests"] for r in rows),
            "readable_documents":sum(r["status"]=="readable" for r in rows),
            "alternative_recoveries":sum(bool(r.get("alternative_deadline_recovered")) for r in rows),
            "holdout_read":False,"regional_scan":False,"training":False,
            "limitations":["Known targeted development, not independent. Act recognition and actual automatic identity verification separate. Calculated pay is not declared total. Missing originals remain in denominator. No text persisted."]}
    report["field_gate"]=report["smart_correct"]>report["baseline_correct"] and all(set(r["baseline_correct"])<=set(r["smart_correct"]) for r in rows)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
