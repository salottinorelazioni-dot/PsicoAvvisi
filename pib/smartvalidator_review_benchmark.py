"""Verbatim excerpts from pre-existing development reviews; NOT full PDF validation."""
import json
from pathlib import Path
from copy import deepcopy
from pib.smartvalidator_live import baseline
from smart_validator import validate
from scanner import classify_detail

ROOT=Path(__file__).resolve().parents[1]
def main():
    allowed={"review-033","review-036","review-041","review-042","review-047"}
    reviews={r["id"]:r for r in json.loads((ROOT/"supervised/reviews.json").read_text())["reviews"] if r["id"] in allowed}
    results=[]
    def compare(cid,review_id,section,expected,extract):
        r=reviews[review_id]
        texts=[e["text"] for e in r["evidence"] if e.get("section")==section and (cid!="X02" or e["text"].startswith("1) le ore"))]
        if len(texts)!=1:raise ValueError("Nonunique excerpt: "+cid)
        body=texts[0]
        u=r.get("document_url") or r["url"]
        old=baseline(u,body,r["title"])
        new=deepcopy(old);validate(new,[(u,body)],original=u)
        a,b=extract(old),extract(new)
        results.append({"id":cid,"review":review_id,"section":section,"expected":expected,"baseline":a,"smart":b,"baseline_correct":a==expected,"smart_correct":b==expected})
    compare("X01","review-033","Art.2","conditional",lambda row:row.get("document_evidence",{}).get("external_access",{}).get("value"))
    compare("X02","review-042","Art.9",["2026-11-09","2026-11-12"],lambda row:[i["date"] for i in row.get("smart_validation",{}).get("audience_deadlines",[])])
    compare("X03","review-042","Art.5–6",40,lambda row:next((i["hours"] for i in row["notice_details"].get("durations",[]) if i.get("maximum")),None))
    # Negative controls are existing classification rules, not new ML exclusions.
    for cid,rid,section,title_from_excerpt in [("X04","review-041","Oggetto",True),("X05","review-047","Dispositivo punto 5",False)]:
        r=reviews[rid]
        body=next(x["text"] for x in r["evidence"] if x.get("section")==section)
        title=body if title_from_excerpt else r["title"]
        a=classify_detail(title,body) is None
        results.append({"id":cid,"review":rid,"section":section,"expected":True,"baseline":a,"smart":a,"baseline_correct":a,"smart_correct":a})
    report={"role":"authentic_review_excerpts_development_only","cases":results,
            "baseline_correct":sum(x["baseline_correct"] for x in results),"smart_correct":sum(x["smart_correct"] for x in results),
            "expected_fields":len(results),"holdout_read":False,"regional_scan":False,
            "limitations":["Exact previously reviewed excerpts, not full documents. Scope dates from excerpt are review hints, not an asserted application deadline. Existing classification negative controls unchanged. Do not combine counts with full-PDF benchmark."]}
    report["gate_passed"]=report["smart_correct"]>report["baseline_correct"] and all(x["smart_correct"] for x in results)
    print(json.dumps(report,indent=2))
    assert report["gate_passed"]
if __name__=="__main__":main()
