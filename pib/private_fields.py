"""Private independent field annotation; no extraction model, network or scoring.

Ground truth is manually authored after inspecting the frozen original.
This module validates the annotation schema and evidence, not its factual accuracy.
"""
import argparse
from collections import Counter
from datetime import date
from decimal import Decimal
import json
import os
from pathlib import Path
import re
from pib.independent import ROOT, audit, digest, known_index, norm
from pib.private_review import write_new

FIELDS = ("act", "deadline", "access", "requirements", "compensation", "duration")
STATES = {"present", "absent", "not_applicable", "ambiguous"}
ACTS = {"recruitment", "reopening", "extension", "correction", "revocation",
        "ranking", "commission", "award", "service_activation", "education",
        "planning", "other"}
ACCESS = {"external", "internal_only", "public_employee_mobility",
          "reserved", "internal_priority_external", "other"}
UNITS = {"hour", "day", "month", "year", "total", "session", "other"}
BASES = {"gross", "gross_employer", "gross_employee", "net", "all_inclusive", "unspecified"}
ROLE = "independent_field_review"
VERSION = 1

def nonempty(x):
    return isinstance(x, str) and bool(x.strip())

def require(ok, message):
    if not ok:
        raise ValueError(message)

def valid_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False

def amount(value):
    require(isinstance(value, str) and re.fullmatch(r"(?:0|[1-9]\d*)(?:\.\d{1,2})?", value),
            "Amount must be a nonnegative EUR decimal string")
    return Decimal(value)

def keys(value, expected):
    require(isinstance(value, dict) and set(value) == set(expected), "Invalid value keys")

def validate_value(field, v):
    if field == "act":
        keys(v, ("kind", "original_reference"))
        require(v["kind"] in ACTS, "Unknown act type")
        require(v["original_reference"] is None or nonempty(v["original_reference"]), "Invalid procedure reference")
    elif field == "deadline":
        keys(v, ("audience", "date", "time", "relative_rule"))
        require(nonempty(v["audience"]), "Deadline audience required")
        require(v["date"] is None or valid_date(v["date"]), "Invalid ISO deadline date")
        require(v["time"] is None or (isinstance(v["time"], str) and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", v["time"])),
                "Invalid deadline time")
        require(v["relative_rule"] is None or nonempty(v["relative_rule"]), "Invalid relative rule")
        require(v["date"] is not None or nonempty(v["relative_rule"]), "Date or relative rule required")
    elif field == "access":
        keys(v, ("profile", "category"))
        require(nonempty(v["profile"]) and v["category"] in ACCESS, "Invalid access")
    elif field == "requirements":
        keys(v, ("profile", "obligation", "requirement"))
        require(nonempty(v["profile"]) and v["obligation"] in ("mandatory", "preferred", "scored")
                and nonempty(v["requirement"]), "Invalid requirement")
    elif field == "compensation":
        keys(v, ("profile", "amount_eur", "maximum_eur", "unit", "basis"))
        require(nonempty(v["profile"]) and v["unit"] in UNITS and v["basis"] in BASES, "Invalid compensation profile/unit/basis")
        lower = amount(v["amount_eur"]) if v["amount_eur"] is not None else None
        upper = amount(v["maximum_eur"]) if v["maximum_eur"] is not None else None
        require(lower is not None or upper is not None, "Compensation amount or ceiling required")
        if lower is not None and upper is not None:
            require(upper >= lower, "Inverted compensation range")
    elif field == "duration":
        keys(v, ("profile", "duration"))
        require(nonempty(v["profile"]) and nonempty(v["duration"]), "Invalid duration")

def verify_evidence(item, body):
    require(nonempty(item.get("section")), "Page or section required")
    ev = item.get("evidence")
    require(nonempty(ev) and bool(norm(ev)) and norm(ev) in body, "Evidence not found in frozen text")

def frozen_manifest(root, corpus, known=None):
    root, corpus = Path(root).resolve(), Path(corpus).resolve()
    require(not corpus.is_relative_to(root), "Private corpus must be outside repository")
    path = corpus / "manifest.json"
    require(path.is_file() and not path.is_symlink(), "Missing or unsafe frozen manifest")
    raw = path.read_bytes()
    manifest = json.loads(raw)
    result, cases = audit(manifest, corpus, known_index(root) if known is None else known)
    require(result["ready"], "Classification manifest not ready or contaminated")
    return digest(raw), cases

def template(manifest_sha, cases):
    return {"role": ROLE, "schema_version": VERSION, "manifest_sha256": manifest_sha,
            "cases": [{"id": c["id"], "document_sha256": c["document_sha256"],
                       "text_sha256": c["text_sha256"], "reviewed_on": "",
                       "full_fields_reviewed": False,
                       "fields": {f: {"state": "unreviewed", "reason": "", "items": []}
                                  for f in FIELDS}}
                      for c in sorted(cases, key=lambda x: x["id"])]}

def validate_annotations(obj, manifest_sha, cases):
    require(obj.get("role") == ROLE and obj.get("schema_version") == VERSION, "Invalid annotation schema")
    require(obj.get("manifest_sha256") == manifest_sha, "Manifest digest mismatch")
    rows = obj.get("cases")
    require(isinstance(rows, list), "Cases must be a list")
    by_id = {c["id"]: c for c in cases}
    seen = set()
    counts = {f: Counter() for f in FIELDS}
    for row in rows:
        cid = row.get("id")
        require(cid in by_id and cid not in seen, "Unknown or duplicate annotation ID")
        seen.add(cid)
        case = by_id[cid]
        require(row.get("document_sha256") == case["document_sha256"] and row.get("text_sha256") == case["text_sha256"],
                "Document/text digest mismatch: " + cid)
        require(row.get("full_fields_reviewed") is True and valid_date(row.get("reviewed_on")),
                "Explicit dated field review required: " + cid)
        fields = row.get("fields")
        require(isinstance(fields, dict) and set(fields) == set(FIELDS), "Missing or unexpected fields: " + cid)
        body = norm(case["body"])
        for f, field in fields.items():
            state = field.get("state")
            require(state in STATES, "Unreviewed or invalid field: " + cid + "/" + f)
            require(f != "act" or state in ("present", "ambiguous"), "Act cannot be absent")
            require(nonempty(field.get("reason")), "Review reason required: " + cid + "/" + f)
            items = field.get("items")
            require(isinstance(items, list), "Field items must be a list")
            if state in ("present", "ambiguous"):
                require(bool(items), "Present/ambiguous field needs evidence")
                values = set()
                for item in items:
                    verify_evidence(item, body)
                    if state == "present":
                        validate_value(f, item.get("value"))
                        key = json.dumps(item["value"], sort_keys=True, ensure_ascii=False)
                        require(key not in values, "Duplicate field value")
                        values.add(key)
                    else:
                        require(item.get("value") is None, "Ambiguous field must not assert a value")
                if f == "act" and state == "present":
                    require(len(items) == 1, "Use one primary act or mark ambiguity")
            else:
                require(not items, "Absent/not applicable must not assert values")
            counts[f][state] += 1
    require(seen == set(by_id), "Every frozen case must be reviewed")
    # Denominators are reported without deciding scoring thresholds.
    return {"role": "independent_field_annotation_audit", "manifest_sha256": manifest_sha,
            "reviewed_cases": len(seen), "state_counts": {f: dict(counts[f]) for f in FIELDS},
            "scoring_executed": False, "training_executed": False,
            "limitations": ["Evidence matches are not proof that the annotated values are correct.",
                            "Ambiguous, absent and not applicable are distinct; predefine scoring denominators before evaluation."]}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus-dir", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        raise SystemExit("Private annotation CLI must not run in CI")
    corpus = args.corpus_dir.resolve()
    sha, cases = frozen_manifest(ROOT, corpus)
    if args.prepare:
        write_new(corpus, "field-review.json", template(sha, cases))
        print(json.dumps({"created": "field-review.json", "cases": len(cases), "scoring_executed": False}))
        return
    path = corpus / "field-review.json"
    require(path.is_file() and not path.is_symlink(), "Missing or unsafe field-review.json")
    obj = json.loads(path.read_bytes())
    result = validate_annotations(obj, sha, cases)
    frozen = {**obj, "status": "frozen"}
    result["field_manifest_sha256"] = write_new(corpus, "fields-frozen.json", frozen)
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
