"""Cross-batch candidate metadata audit. No downloads, scoring or document text."""
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import re
from pib.independent import ROOT, canonical, known_index
from pib.development_exclusions import development_metadata

def audit_metadata(root=ROOT):
    root=Path(root)
    folder=root/"pib"
    cases={}
    quarantine=set()
    receipts={}
    for path in sorted(folder.glob("holdout-candidates-*.json")):
        register=json.loads(path.read_text(encoding="utf-8"))
        if register["role"]!="holdout_candidate_register":
            raise ValueError("Invalid candidate register")
        for c in register["cases"]:
            if c["id"] in cases or type(c["expected_provisional"]) is not bool:
                raise ValueError("Duplicate or invalid candidate")
            cases[c["id"]]=c
        for c in register.get("quarantine",[]):
            if c["id"] in quarantine:
                raise ValueError("Duplicate quarantine ID")
            quarantine.add(c["id"])
    if quarantine & cases.keys():
        raise ValueError("Candidate also quarantined")
    for path in sorted(folder.glob("result-candidate-capture-*.json")):
        report=json.loads(path.read_text(encoding="utf-8"))
        if report["role"]!="candidate_capture_only" or report["classification_executed"] is not False:
            raise ValueError("Invalid capture receipt")
        for row in report["cases"]:
            if row["id"] not in cases or row["id"] in receipts:
                raise ValueError("Unknown or duplicate capture receipt")
            receipts[row["id"]]=row

    known=known_index(root)
    development, sources=development_metadata(root)
    by_url=defaultdict(set)
    by_hash=defaultdict(set)
    by_family=defaultdict(set)
    for k in known:
        identifier=k.get("id") or "historical-unlabelled"
        for u in k.get("urls",set()):
            by_url[u].add(identifier)
        if k.get("hash"):
            by_hash[k["hash"]].add(identifier)
        if k.get("group"):
            by_family[k["group"]].add(identifier)
    rows=[]
    for cid,c in sorted(cases.items()):
        receipt=receipts.get(cid,{})
        urls={canonical(c["source"])}
        if receipt.get("final_url"):
            urls.add(canonical(receipt["final_url"]))
        sha=receipt.get("document_sha256")
        tsha=receipt.get("text_sha256")
        overlap={"url":set().union(*(by_url[u] for u in urls)),
                 "hash":by_hash[sha] if sha else set(),
                 "family":by_family[c["family"]]}
        rows.append({"id":cid,"family":c["family"],"procedure":c["procedure"],
                     "positive":c["expected_provisional"],"kind":c["kind"],
                     "status":receipt.get("status","no_receipt"),
                     "urls":urls,"sha":sha,"text_sha":tsha,
                     "known":{k:sorted(v) for k,v in overlap.items() if v}})
    pairs=[]
    for a,b in combinations(rows,2):
        reasons=[]
        if a["family"]==b["family"]: reasons.append("same_declared_family")
        if a["procedure"]==b["procedure"]: reasons.append("same_procedure")
        if a["urls"] & b["urls"]: reasons.append("same_canonical_url")
        if a["sha"] and a["sha"]==b["sha"]: reasons.append("same_document_sha256")
        if a["text_sha"] and a["text_sha"]==b["text_sha"]: reasons.append("same_text_sha256")
        if reasons: pairs.append({"a":a["id"],"b":b["id"],"reasons":reasons})
    flagged={r["id"] for r in rows if r["known"]}
    paired={x[k] for x in pairs for k in ("a","b")}
    counts=Counter(r["status"] for r in rows)
    manifest=json.loads((folder/"holdout-manifest.json").read_text(encoding="utf-8"))
    return {"role":"holdout_metadata_audit_only",
            "candidates":len(rows),"positive_provisional":sum(r["positive"] for r in rows),
            "negative_provisional":sum(not r["positive"] for r in rows),
            "status_counts":dict(counts),
            "historically_acquired_with_hashes":sum(bool(r["sha"] and r["text_sha"]) for r in rows),
            "quarantine":len(quarantine),
            "development_exclusion_sources":len(sources),
            "development_exclusion_urls":sum(r["kind"]=="url" for r in development),
            "development_exclusion_hashes":sum(r["kind"]=="hash" for r in development),
            "known_overlap_flags":[{"id":r["id"],"matches":r["known"]} for r in rows if r["known"]],
            "cross_candidate_flags":pairs,
            "pending_family_audit_without_metadata_flag":sum(
                r["status"]=="captured_pending_family_audit" and r["id"] not in flagged|paired for r in rows),
            "admitted_manifest_count":len(manifest["cases"]),
            "scoring_executed":False,"training_executed":False,"network_requests":0,
            "limitations":["Metadata only; no full-text or template audit performed.",
                "Historical acquisition and absence of exact match do not imply admission.",
                "Development hashes only cover recorded original SHA-256 values. Manual family review remains mandatory."]}

if __name__=="__main__":
    print(json.dumps(audit_metadata(),indent=2,ensure_ascii=False))
