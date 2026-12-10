"""Metadata-only, offline audit of all candidate registers. Never admits or scores a case."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from pib.independent import canonical, norm

ROOT=Path(__file__).resolve().parent

def group_flags(rows, key, get_value):
    groups=defaultdict(list)
    for row in rows:
        value=get_value(row)
        if value:
            groups[value].append(row["id"])
    return [{"reason":key,"ids":sorted(ids)} for ids in groups.values() if len(ids)>1]

def audit_metadata(registers,reports):
    candidates=[]
    quarantine=[]
    for reg in registers:
        if reg.get("role")!="holdout_candidate_register":
            raise ValueError("Invalid candidate register")
        candidates.extend(reg["cases"])
        quarantine.extend(reg.get("quarantine",[]))
    ids=[c["id"] for c in candidates]
    qids=[q["id"] for q in quarantine]
    if any(not re.fullmatch(r"H\d{3}",x) for x in ids) or len(set(ids))!=len(ids):
        raise ValueError("Invalid or duplicate candidate ID")
    if any(not re.fullmatch(r"Q\d{3}",x) for x in qids) or len(set(qids))!=len(qids):
        raise ValueError("Invalid or duplicate quarantine ID")
    if any(type(c["expected_provisional"]) is not bool for c in candidates):
        raise ValueError("Invalid provisional label")
    captures={}
    for report in reports:
        if report.get("role")!="candidate_capture_only" or report.get("classification_executed") is not False:
            raise ValueError("Not a capture-only report")
        for r in report["cases"]:
            if r["id"] not in ids or r["id"] in captures:
                raise ValueError("Unknown or duplicate capture ID; use one designated report per case")
            captures[r["id"]]=r
    flags=[]
    for key in ("family","procedure"):
        flags+=group_flags(candidates,key,lambda c:c[key])
    flags+=group_flags(candidates,"source_url",lambda c:canonical(c["source"]))
    flags+=group_flags(candidates,"title",lambda c:norm(c["title"]))
    for key in ("document_sha256","text_sha256"):
        flags+=group_flags(list(captures.values()),key,lambda c:c.get(key))
    flags+=group_flags(list(captures.values()),"final_url",lambda c:canonical(c["final_url"]) if c.get("final_url") else None)
    for r in captures.values():
        for key in ("known_url_overlap","known_hash_overlap","known_text_overlap_flags"):
            if r.get(key):
                flags.append({"reason":key,"ids":[r["id"]]})
    counts=Counter(r["status"] for r in captures.values())
    return {"role":"candidate_metadata_audit","candidates":len(candidates),
            "positive_provisional":sum(c["expected_provisional"] for c in candidates),
            "negative_provisional":sum(not c["expected_provisional"] for c in candidates),
            "quarantine":len(quarantine),"capture_statuses":dict(sorted(counts.items())),
            "originals_recovered":sum(bool(r.get("document_sha256")) for r in captures.values()),
            "evidence_confirmed":sum(r.get("evidence_found") is True for r in captures.values()),
            "without_capture_report":sorted(set(ids)-set(captures)),
            "flags":sorted(flags,key=lambda x:(x["reason"],x["ids"])),
            "admitted":0,"classification_executed":False,"production_enabled":False,
            "limitations":["Metadata only: no full-document review, no cross-batch text shingle audit, no proof of independent sample."]}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--directory",type=Path,default=ROOT)
    args=parser.parse_args()
    def load(p): return json.loads(p.read_text(encoding="utf-8"))
    regs=[load(p) for p in sorted(args.directory.glob("holdout-candidates-[0-9][0-9].json"))]
    reports=[load(p) for p in sorted(args.directory.glob("result-candidate-capture-[0-9][0-9]-*.json"))]
    print(json.dumps(audit_metadata(regs,reports),ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
