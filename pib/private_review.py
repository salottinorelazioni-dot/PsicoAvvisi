"""Offline private review and freeze. No network, no classifier, no automatic admission."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
from datetime import date
from pib.independent import (ROOT, TARGET, audit, canonical, digest, known_index,
                             norm, overlap, read_case, shingles)
from pib.restore_private import private_plan, file_state

# These cases were previously diagnosed or found to have uncertain integrity.
# Keep them outside the combined independent extraction/classification corpus.
DIAGNOSTIC_EXCLUSIONS = {"H022", "H023", "H028"}

def inspect_private(root, corpus, known=None):
    root, corpus = Path(root).resolve(), Path(corpus).resolve()
    known = known_index(root) if known is None else known
    plan = private_plan(root, corpus)
    cache = {}
    rows, records = [], {}
    for item in plan:
        cid = item["id"]
        pair = (item["register"], item["report"])
        if pair not in cache:
            reg = json.loads((root / pair[0]).read_text(encoding="utf-8"))
            ref = json.loads((root / pair[1]).read_text(encoding="utf-8"))
            cache[pair] = ({c["id"]: c for c in reg["cases"]},
                           {c["id"]: c for c in ref["cases"]})
        c, r = (x[cid] for x in cache[pair])
        row = {"id": cid, "state": item["state"], "title": c["title"],
               "expected_provisional": c["expected_provisional"],
               "family": c["family"], "procedure": c["procedure"],
               "capture_status": item["reference_status"],
               "section": c.get("section", ""), "flags": [], "blocked": False}
        rows.append(row)
        if cid in DIAGNOSTIC_EXCLUSIONS:
            row["flags"].append("diagnostic_or_integrity_exclusion")
            row["blocked"] = True
        if item["state"] != "already_verified":
            continue
        doc = cid + "." + c["format"]
        txt = cid + ".txt"
        ds, ts = r["document_sha256"], r["text_sha256"]
        if file_state(corpus / doc, ds) != "identical" or file_state(corpus / txt, ts) != "identical":
            raise ValueError("Archive changed during inspection: " + cid)
        body_bytes = (corpus / txt).read_bytes()
        if digest(body_bytes) != ts:
            raise ValueError("Text changed during inspection: " + cid)
        body = body_bytes.decode("utf-8")
        urls = {canonical(c["source"])}
        if r.get("final_url"):
            urls.add(canonical(r["final_url"]))
        signature = {"id": cid, "family": c["family"], "procedure": c["procedure"],
                     "url_key": canonical(c["source"]), "document_sha256": ds,
                     "title_key": norm(c["title"]), "shingles": shingles(body)}
        row.update(document=doc, text=txt, document_sha256=ds, text_sha256=ts)
        if not norm(c["evidence"]) or norm(c["evidence"]) not in norm(body):
            row["flags"].append("provisional_evidence_not_found")
        if item["reference_status"] == "page_review_required":
            row["flags"].append("page_review_required")
        for k in known:
            reason = overlap(signature, k)
            if reason or urls.intersection(k["urls"]):
                row["flags"].append("known_overlap:" + (reason or "redirect_url"))
                row["blocked"] = True
        if r.get("known_text_overlap_flags") or r.get("known_url_overlap") or r.get("known_hash_overlap"):
            row["flags"].append("historical_overlap_flag")
            row["blocked"] = True
        row["flags"] = sorted(set(row["flags"]))
        records[cid] = {"candidate": c, "receipt": r, "signature": signature,
                        "urls": urls, "row": row}
    pairs = []
    verified = list(records.values())
    for i, a in enumerate(verified):
        sa, ra = a["signature"], a["row"]
        for b in verified[i+1:]:
            sb, rb = b["signature"], b["row"]
            reason = overlap(sa, {"id": sb["id"], "urls": b["urls"],
                                   "hash": sb["document_sha256"], "group": sb["family"],
                                   "title": sb["title_key"], "shingles": sb["shingles"]})
            reasons = []
            if reason:
                reasons.append(reason)
            if a["urls"].intersection(b["urls"]):
                reasons.append("same_canonical_url")
            if sa["procedure"] == sb["procedure"]:
                reasons.append("same_procedure")
            if ra["text_sha256"] == rb["text_sha256"]:
                reasons.append("same_text_sha256")
            if reasons:
                pairs.append({"a": sa["id"], "b": sb["id"], "reasons": sorted(set(reasons))})
    report = {"role": "private_review_queue", "counts": dict(Counter(x["state"] for x in rows)),
              "manual_review_candidates": sum(not x["row"]["blocked"] for x in verified),
              "rows": rows, "full_text_pair_flags": pairs,
              "admission_performed": False, "scoring_executed": False,
              "limitations": ["Hash and shingle checks are not a full-document or template review.",
                              "The reviewer must inspect the original and all relevant pages."]}
    return report, records

def review_template(records):
    # No prefilled decisions or gold labels: a reviewer must explicitly decide.
    return {"role": "private_review_decisions", "schema_version": 1,
            "cases": [{"id": cid, "document_sha256": row["document_sha256"],
                       "text_sha256": row["text_sha256"], "decision": None,
                       "expected": None, "evidence": "", "review_reason": "",
                       "reviewed_on": "", "full_document_verified": False,
                       "family_verified": False}
                      for cid, rec in sorted(records.items())
                      for row in [rec["row"]] if not row["blocked"]]}

def build_frozen(root, corpus, decisions, known=None):
    root, corpus = Path(root).resolve(), Path(corpus).resolve()
    known = known_index(root) if known is None else known
    report, records = inspect_private(root, corpus, known)
    if decisions.get("role") != "private_review_decisions" or decisions.get("schema_version") != 1:
        raise ValueError("Invalid review schema")
    if not isinstance(decisions.get("cases"), list):
        raise ValueError("Review cases must be a list")
    selected, seen = [], set()
    for d in decisions["cases"]:
        cid = d["id"]
        if cid in seen or cid not in records:
            raise ValueError("Duplicate or unknown restored case: " + cid)
        seen.add(cid)
        if d.get("decision") in (None, "exclude", "defer"):
            continue
        if d.get("decision") != "admit":
            raise ValueError("Invalid review decision: " + cid)
        rec = records[cid]
        c, r = rec["candidate"], rec["row"]
        if r["blocked"]:
            raise ValueError("Excluded or contaminated case: " + cid)
        if d.get("document_sha256") != r["document_sha256"] or d.get("text_sha256") != r["text_sha256"]:
            raise ValueError("Review hash mismatch: " + cid)
        if (d.get("full_document_verified") is not True or d.get("family_verified") is not True
                or type(d.get("expected")) is not bool
                or not isinstance(d.get("evidence"), str) or not d["evidence"].strip()
                or not isinstance(d.get("review_reason"), str) or not d["review_reason"].strip()):
            raise ValueError("Explicit full-document and family review required: " + cid)
        if not isinstance(d.get("reviewed_on"), str):
            raise ValueError("Review date required: " + cid)
        date.fromisoformat(d["reviewed_on"])
        entry = {key: c[key] for key in ("id", "family", "procedure", "source", "kind", "title")}
        entry.update({key: r[key] for key in ("document", "document_sha256", "text", "text_sha256")})
        entry.update(expected=d["expected"], evidence=d["evidence"], reviewed_on=d["reviewed_on"],
                     review_reason=d["review_reason"], review_status="verified_full_document",
                     family_audit="checked")
        read_case(entry, corpus)
        selected.append(entry)
    selected_ids = {c["id"] for c in selected}
    if any(p["a"] in selected_ids and p["b"] in selected_ids for p in report["full_text_pair_flags"]):
        raise ValueError("Selected cases overlap; resolve before freeze")
    if Counter(c["expected"] for c in selected) != TARGET:
        raise ValueError("Freeze requires exactly 50 positive and 50 negative reviewed originals")
    manifest = {"schema_version": 1, "role": "independent_holdout", "status": "frozen",
                "target": {"positive": 50, "negative": 50}, "cases": sorted(selected, key=lambda x: x["id"])}
    result, _ = audit(manifest, corpus, known)
    if not result["ready"]:
        raise ValueError("Independent audit refused freeze")
    return manifest, result

def write_new(corpus, name, obj):
    path = corpus / name
    # Exclusive creation; never replace review decisions or a frozen manifest.
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(obj, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return digest(path.read_bytes())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus-dir", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare-template", action="store_true")
    mode.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        raise SystemExit("Private review must run on the authorized private PC, not CI")
    corpus = args.corpus_dir.resolve()
    if corpus.is_relative_to(ROOT.resolve()):
        raise SystemExit("Private corpus must be outside repository")
    if args.freeze:
        path = corpus / "review-decisions.json"
        if path.is_symlink() or not path.is_file():
            raise SystemExit("Missing or unsafe review-decisions.json")
        manifest, result = build_frozen(ROOT, corpus, json.loads(path.read_text(encoding="utf-8")))
        sha = write_new(corpus, "manifest.json", manifest)
        print(json.dumps({**result, "manifest_sha256": sha, "scoring_executed": False}, indent=2))
    else:
        report, records = inspect_private(ROOT, corpus)
        if args.prepare_template:
            template = review_template(records)
            if not template["cases"]:
                raise SystemExit("No hash-verified eligible original available for manual review")
            write_new(corpus, "review-decisions.json", template)
        print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
