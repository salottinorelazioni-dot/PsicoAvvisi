"""Diagnostic extraction of reviewed clauses using the actual repository modules."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from compensation import extract_hourly
from evidence import extract_evidence
from notice_details import extract_details
from validity import deadline, application_time

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {"deadline", "deadline_time", "hourly", "declared_totals", "calculated_totals",
          "registration_seniority", "vat_requirement", "preferred_experience", "external_access"}
LIST_FIELDS = {"hourly", "declared_totals", "calculated_totals"}

def amounts(rows):
    return sorted({round(float(r["amount"]), 2) for r in rows})

def extract(case):
    body = case["body"]
    parts = [(case["source"], body)]
    day, proof = deadline(body)
    details = extract_details(parts, proof)
    evidence = extract_evidence(parts)
    return {
        "deadline": day, "deadline_time": application_time(proof),
        "hourly": amounts(extract_hourly(body, case["source"])),
        "declared_totals": amounts(details.get("totals", [])),
        "calculated_totals": amounts(details.get("calculated_totals", [])),
        "registration_seniority": bool(evidence.get("registration_seniority")),
        "vat_requirement": bool(evidence.get("vat_requirement")),
        "preferred_experience": bool(evidence.get("preferred_experience")),
        "external_access": evidence.get("external_access", {}).get("value"),
    }

def missing(value):
    return value is None or value == [] or value is False

def run(dataset):
    summary = defaultdict(lambda: {"correct": 0, "missing": 0, "wrong": 0, "spurious": 0})
    rows = []
    ids = set()
    for case in dataset["cases"]:
        if case["id"] in ids or not case["source"] or not case["body"] or not case["expected"] or not set(case["expected"]) <= FIELDS:
            raise ValueError("Invalid fixture: " + case["id"])
        ids.add(case["id"])
        actual = extract(case)
        outcomes = {}
        for field, expected in case["expected"].items():
            if field in LIST_FIELDS:
                expected = sorted(set(expected))
            got = actual[field]
            status = ("correct" if expected == got else
                      "spurious" if missing(expected) else
                      "missing" if missing(got) else "wrong")
            summary[field][status] += 1
            outcomes[field] = {"expected": expected, "actual": got, "status": status}
        rows.append({"id": case["id"], "family": case["family"], "fields": outcomes})
    for counts in summary.values():
        counts["n"] = sum(counts.values())
        counts["accuracy"] = counts["correct"] / counts["n"]
    return {"role": dataset["role"], "input_type": "reviewed_extracts",
            "documents": len(rows), "families": len({r["family"] for r in rows}),
            "metrics": dict(summary), "cases": rows,
            "limitations": ["not independent", "not full PDFs", "raw extractors, not final archive gate",
                            "unlabelled fields not measured", "requirement presence only, not logical scope"]}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=ROOT / "pib" / "extraction-cases.json")
    args = parser.parse_args()
    print(json.dumps(run(json.loads(args.dataset.read_text(encoding="utf-8"))), ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
