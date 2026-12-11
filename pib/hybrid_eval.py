"""Development-only diagnostic; no holdout reads, no crawling, no catalogue writes."""
import hashlib
import json
from pathlib import Path
from collections import Counter
from time import perf_counter
import importlib.metadata as md
from hybrid import (ROOT,TRAINING_BLOB,POLICY,NB_MARGIN,MIN_HITS,MIN_COVERAGE,
                    HybridAssessor,load_training,git_blob)
from semantic import SemanticAssessor,prepare_model,MODEL_REVISION,REVIEW_MARGIN
from supervised_model import fit,canonical,metrics
from scanner import title_route,classify_detail,review_allowed

DEVELOPMENT={
 "historical":("validation/semantica-campania-2026-12-09.json","cf36af470c0bb081983fb34ba8de8f5f78003695"),
 "negative_controls":("pib/cases-59-64.json","f2950f3d237e12cc3d9397de2653b0c36e9f8b0e"),
}
def cases_for(name):
    relative,pin=DEVELOPMENT[name]
    p=ROOT/relative
    if p.is_symlink() or p.parent.is_symlink():
        raise ValueError("Unsafe development input")
    raw=p.read_bytes()
    if git_blob(raw)!=pin:
        raise ValueError("Unexpected development input revision")
    return json.loads(raw)["cases"]

def is_overlap(c,rows):
    urls={canonical(u) for r in rows for u in r["urls"] if u}
    for u in (c.get("source"),c.get("document_url")):
        if u and canonical(u) in urls:
            return True
    content=" ".join((c["title"]+" "+c["body"]).casefold().split())
    return any(content==" ".join(r["text"].casefold().split()) or
               (c.get("leakage_group") and c["leakage_group"]==r["leakage_group"]) or
               (c.get("document_sha256") and c["document_sha256"]==r["document_sha256"])
               for r in rows)

def evaluate(name,rows,engine):
    result=[]; skipped=[]
    for c in cases_for(name):
        if is_overlap(c,rows):
            skipped.append(c["id"]);continue
        title,body=c["title"],c["body"]
        rules=bool(title_route(title) and classify_detail(title,body))
        allowed=review_allowed(title,body)
        h=engine.assess(title,body)
        e5=bool(h and h["hybrid"]["e5_vote"]=="positive")
        nb=bool(h and h["hybrid"]["nb_vote"]=="positive")
        review=bool(not rules and allowed and h and h["review_recommended"])
        e5_review=bool(not rules and allowed and e5)
        result.append({"id":c["id"],"expected":c["expected"],"rules":rules,
                       "nb_signal":nb,"e5_signal":e5,"rules_or_e5_review":rules or e5_review,
                       "rules_or_hybrid_review":rules or review,"review_only":review,
                       "e5_review_only":e5_review,"confirmed":rules,
                       "nb_vote":h["hybrid"]["nb_vote"] if h else "abstain",
                       "e5_vote":h["hybrid"]["e5_vote"] if h else "abstain",
                       "conflict":bool(h and h["hybrid"]["conflict"])})
    return {"cases":result,"excluded_overlap":skipped,
            "metrics":{k:metrics(result,k) for k in ("rules","nb_signal","e5_signal","rules_or_e5_review","rules_or_hybrid_review","confirmed")},
            "review_only":sum(x["review_only"] for x in result),
            "extra_review":sum(x["review_only"] and not x["e5_review_only"] for x in result),
            "false_extra_review":sum(x["review_only"] and not x["e5_review_only"] and not x["expected"] for x in result)}

def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("model_dir",type=Path)
    args=p.parse_args()
    rows=load_training()
    start=perf_counter()
    prepare_model(args.model_dir)
    e5=SemanticAssessor(args.model_dir)
    h=HybridAssessor(fit(rows),e5)
    results={name:evaluate(name,rows,h) for name in DEVELOPMENT}
    all_cases=[r for x in results.values() for r in x["cases"]]
    gate=bool(all_cases and e5.scored>0 and not e5.error and not h.nb_errors and not h.e5_errors and
              all(r["confirmed"]==r["rules"] and (not r["rules_or_e5_review"] or r["rules_or_hybrid_review"])
                  for r in all_cases))
    report={"role":"development_only_hybrid_diagnostic","policy":POLICY,
            "training_blob":TRAINING_BLOB,"training_sha256":hashlib.sha256((ROOT/"supervised/reviews.json").read_bytes()).hexdigest(),
            "training_counts":{str(k):v for k,v in Counter(r["expected"] for r in rows).items()},
            "training_groups":len({r["group"] for r in rows}),"evaluation_blobs":{k:v[1] for k,v in DEVELOPMENT.items()},
            "model_revision":MODEL_REVISION,"thresholds":{"nb":NB_MARGIN,"nb_hits":MIN_HITS,"nb_coverage":MIN_COVERAGE,"e5":REVIEW_MARGIN},
            "runtime":{n:md.version(n) for n in ("numpy","onnxruntime","tokenizers")},
            "elapsed_seconds":round(perf_counter()-start,3),"engine":h.summary(),"e5_scored":e5.scored,
            "results":results,"technical_gate":gate,"holdout_read":False,"catalog_written":False,
            "limitations":["Development extracts, not independent test.","Historical rules and E5 previously evaluated on these cases.",
                           "Rules plus review coverage is not catalogue precision/recall. No dates or acquisition simulated.",
                           "Overlap filter is exact metadata/text, not a complete family audit. NB training has few negatives."]}
    print(json.dumps(report,indent=2,ensure_ascii=False))
    if not gate:
        raise SystemExit(1)
if __name__=="__main__":
    main()
