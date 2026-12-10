"""Known reviewed development PDFs only. Compare both engines on same bytes.
No holdout, training, regional scan, publication or original text in reports.
"""
import json
from copy import deepcopy
from pathlib import Path
from scanner import Crawler
from evidence import extract_evidence
from validity import verify
from compensation import collect_hourly
from notice_details import extract_details
from smart_validator import validate
from smart_discovery import failure_category

ROOT=Path(__file__).resolve().parents[1]
def baseline(url,body,title):
    parts=[(url,body)]
    row={"url":url,"primary_document_url":url,"documents":[url],"title":title,"sector":"Scuole"}
    verify(row,parts)
    row["document_evidence"]=extract_evidence(parts)
    row["notice_details"]=extract_details(parts,row.get("deadline_evidence"))
    row["hourly_rates"]=collect_hourly(parts)
    return row

def values(row):
    fields=row.get("document_evidence",{})
    sv=row.get("smart_validation",{})
    logic=sv.get("access_list_logic",[])
    preferred=fields.get("preferred_experience",{})
    exp=fields.get("experience",{})
    duplicate=bool(exp and preferred and exp.get("source")==preferred.get("source") and exp.get("evidence","").casefold() in preferred.get("evidence","").casefold())
    hours={d["hours"] for d in row.get("notice_details",{}).get("durations",[])}
    return {"deadline":row.get("deadline"),"hourly":sorted({r["amount"] for r in row.get("hourly_rates",[])}),
            "hours":next(iter(hours)) if len(hours)==1 else None,
            "access":fields.get("external_access",{}).get("value"),
            "preferred_separated":bool(preferred) and not duplicate,
            "registration_seniority":bool(fields.get("registration_seniority")),
            "logic_minimum":logic[0]["value"]["minimum"] if len(logic)==1 else None}

def score(expected,old,new):
    a=values(old);b=values(new)
    return {"baseline_correct":[k for k,v in expected.items() if a.get(k)==v],
            "smart_correct":[k for k,v in expected.items() if b.get(k)==v],
            "baseline_values":{k:a.get(k) for k in expected},
            "smart_values":{k:b.get(k) for k in expected}}

def main():
    register=json.loads((ROOT/"pib/smartvalidator-development-register-01.json").read_text())
    assert register["role"]=="known_development_only" and len(register["cases"])<=6
    data=json.loads((ROOT/"supervised/reviews.json").read_text())
    allowed={"review-031","review-032","review-034","review-035","review-039","review-040"}
    requested={case["id"] for case in register["cases"]}
    if requested!=allowed:
        raise ValueError("Unexpected development register")
    reviews={r["id"]:r for r in data["reviews"] if r["id"] in allowed}
    if set(reviews)!=allowed:
        raise ValueError("Missing development reviews")
    rows=[]
    for case in register["cases"]:
        review=reviews[case["id"]]
        url=review.get("document_url") or review["url"]
        expected=case["expected"]
        crawler=Crawler(max_requests=8)
        row={"id":case["id"],"expected":expected,"baseline_correct":[],"smart_correct":[]}
        try:
            obj=crawler.get(url)
            if obj[0]!="pdf" or not crawler.pdf_hashes.get(obj[3]):
                raise RuntimeError("unreadable document")
            original=obj[3]
            fingerprint=crawler.pdf_hashes[original]
            old=baseline(original,obj[1],review["title"])
            new=deepcopy(old)
            groups=crawler.pdf_alternatives.get(fingerprint,[])
            reports=crawler.pdf_quality.get(fingerprint,[])
            validate(new,[(original,obj[1])],original=original,
                     views=groups[0] if len(groups)==1 and len(reports)==1 else [],
                     report=reports[0] if len(groups)==1 and len(reports)==1 else None)
            row.update(status="readable",sha256=fingerprint,**score(expected,old,new),
                       alternative_views=len(groups[0]) if len(groups)==1 else 0)
        except Exception as exc:
            row["status"]=failure_category(exc)
        finally:
            row["requests"]=crawler.count
            crawler.session.close()
        rows.append(row)
    report={"role":"authentic_smartvalidator_development_only","cases":rows,
            "expected_fields":sum(len(r["expected"]) for r in rows),
            "baseline_correct":sum(len(r["baseline_correct"]) for r in rows),
            "smart_correct":sum(len(r["smart_correct"]) for r in rows),
            "requests":sum(r["requests"] for r in rows),
            "readable_documents":sum(r["status"]=="readable" for r in rows),
            "holdout_read":False,"regional_scan":False,"training":False,
            "limitations":["Known reviewed originals, not independent. Same fetched bytes, parsed field-layer comparison, not full catalog scan. No text persisted. Unreadable/blocked cases remain in denominator."]}
    report["gate_passed"]=report["smart_correct"]>report["baseline_correct"] and all(set(r["baseline_correct"])<=set(r["smart_correct"]) for r in rows)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
