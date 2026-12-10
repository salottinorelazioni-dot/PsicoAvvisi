"""Re-score reviewed extracts with recovered original submission clauses, without modifying baseline."""
import json
from pathlib import Path
from pib.extraction import run
from validity import deadline, application_time

ROOT=Path(__file__).resolve().parents[1]
def main():
    dataset=json.loads((ROOT/"pib/extraction-cases.json").read_text(encoding="utf-8"))
    recovered=json.loads((ROOT/"pib/deadline-context.json").read_text(encoding="utf-8"))
    patches={c["id"]:c for c in recovered["cases"]}
    if len(patches)!=len(recovered["cases"]):
        raise ValueError("Duplicate context")
    original=run(dataset)
    standalone=[]
    for case in dataset["cases"]:
        patch=patches.pop(case["id"],None)
        if patch is None:
            continue
        if case["source"]!=patch["source"] or any(case["expected"][k]!=v for k,v in patch["expected"].items()):
            raise ValueError("Source or label changed: "+case["id"])
        day,proof=deadline(patch["clause"])
        standalone.append({"id":case["id"],"expected":patch["expected"],
                           "actual":{"deadline":day,"deadline_time":application_time(proof)}})
        case["body"]+="\n\n"+patch["clause"]
    if patches:
        raise ValueError("Unknown patch IDs")
    augmented=run(dataset)
    report={"role":"development_diagnostic_recovered_context","standalone":standalone,
            "original_metrics":original["metrics"],"context_metrics":augmented["metrics"],
            "cases":augmented["cases"],"limitations":["Recovered complete submission clauses, not full PDF pipeline",
                       "No training or model changes; historical diagnostic only"]}
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
