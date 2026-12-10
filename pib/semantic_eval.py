"""Evaluate E5 directly on every labelled case, not just rules-selected positives."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from semantic import SemanticAssessor, prepare_model, POSITIVES, REVIEW_MARGIN
from scanner import title_route, classify_detail

ROOT = Path(__file__).resolve().parents[1]

def metrics(rows, key):
    scored = [r for r in rows if r[key] is not None]
    tp = sum(r["expected"] and r[key] for r in scored)
    fp = sum(not r["expected"] and r[key] for r in scored)
    fn = sum(r["expected"] and not r[key] for r in scored)
    tn = sum(not r["expected"] and not r[key] for r in scored)
    ap = sum(r["expected"] and r[key] is None for r in rows)
    an = sum(not r["expected"] and r[key] is None for r in rows)
    def ratio(a, b):
        return a / b if b else None
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "abstain_positive": ap,
            "abstain_negative": an, "coverage": ratio(len(scored), len(rows)),
            "precision_scored": ratio(tp, tp + fp), "recall_all_positives": ratio(tp, tp + fn + ap),
            "specificity_all_negatives": ratio(tn, tn + fp + an),
            "f1_with_positive_abstention": ratio(2 * tp, 2 * tp + fp + fn + ap)}

def direct_margin(engine, title, body):
    # Explicit, deterministic, ungated input, distinct from production passage selection.
    words = body.split()
    chunks = [" ".join(words[i:i+80]) for i in range(0, len(words), 80)] or [""]
    vectors = engine.embed(["passage: " + title[:180] + " " + chunk for chunk in chunks])
    affinities = vectors @ engine.references.T
    margins = affinities[:, :len(POSITIVES)].max(axis=1) - affinities[:, len(POSITIVES):].max(axis=1)
    return float(margins.max())

def run(engine, cases):
    rows = []
    for case in cases:
        title, body = case["title"], case["body"]
        direct = direct_margin(engine, title, body)
        standard = engine.assess(title, body)
        if engine.error:
            raise RuntimeError(engine.error)
        margin = standard["margin"] if standard else None
        rows.append({"id": case["id"], "expected": case["expected"],
                     "rules": bool(title_route(title) and classify_detail(title, body)),
                     "e5_production_passages": None if margin is None else margin >= REVIEW_MARGIN,
                     "e5_ungated": direct >= REVIEW_MARGIN,
                     "passage_margin": margin, "direct_margin": round(direct, 6)})
    return {"cases": rows, "metrics": {key: metrics(rows, key) for key in
            ("rules", "e5_production_passages", "e5_ungated")}}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("model_dir", type=Path)
    p.add_argument("--prepare", action="store_true")
    args = p.parse_args()
    historical = json.loads((ROOT / "validation/semantica-campania-2026-12-09.json").read_text(encoding="utf-8"))["cases"]
    fresh = json.loads((ROOT / "pib/cases-59-64.json").read_text(encoding="utf-8"))["cases"]
    if args.prepare:
        prepare_model(args.model_dir)
    start = perf_counter()
    engine = SemanticAssessor(args.model_dir, maximum=len(historical)+len(fresh))
    result = {"role": "development_diagnostic", "fixed_threshold": REVIEW_MARGIN,
              "historical": run(engine, historical), "fresh_negatives": run(engine, fresh),
              "elapsed_s": round(perf_counter()-start, 3),
              "limitations": ["extracts rather than full PDFs", "historical set already used in development",
                              "ungated chunking is experimental, not production behavior"]}
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
