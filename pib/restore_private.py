"""Local-only restoration plan for previously captured independent candidates.

Default is a read-only plan. --execute is explicitly required on the user's
authorized private machine. Never upload documents or receipts; no scoring.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from pib.independent import ROOT

ALLOWED={"captured_pending_family_audit","page_review_required","evidence_missing"}
SHA=re.compile(r"[0-9a-f]{64}")
CID=re.compile(r"H\d{3}")

def file_state(path, expected):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        return "unsafe"
    if not path.exists():
        return "missing"
    return "identical" if hashlib.sha256(path.read_bytes()).hexdigest()==expected else "different"

def private_plan(root, corpus):
    root,corpus=Path(root).resolve(),Path(corpus).resolve()
    if corpus.is_relative_to(root):
        raise ValueError("Private corpus must be outside repository")
    folder=root/"pib"
    rows=[]
    seen=set()
    for register in sorted(folder.glob("holdout-candidates-*.json")):
        m=re.fullmatch(r"holdout-candidates-(\d{2})\.json",register.name)
        if not m:
            raise ValueError("Invalid register name")
        reports=sorted(folder.glob(f"result-candidate-capture-{m[1]}-*.json"))
        if len(reports)!=1:
            raise ValueError("Missing or ambiguous reference report: "+register.name)
        report=reports[0]
        reg=json.loads(register.read_text(encoding="utf-8"))
        ref=json.loads(report.read_text(encoding="utf-8"))
        if reg["role"]!="holdout_candidate_register" or ref["role"]!="candidate_capture_only" or ref.get("classification_executed") is not False:
            raise ValueError("Invalid register or reference report")
        refs={x["id"]:x for x in ref["cases"]}
        if len(refs)!=len(ref["cases"]):
            raise ValueError("Duplicate reference ID")
        for c in reg["cases"]:
            cid=c["id"]
            if not CID.fullmatch(cid) or cid in seen or cid not in refs or c["format"] not in ("pdf","html"):
                raise ValueError("Invalid, duplicate or unreferenced candidate")
            seen.add(cid)
            old=refs[cid]
            ds,ts=old.get("document_sha256"),old.get("text_sha256")
            state="not_eligible"
            if old["status"] in ALLOWED and isinstance(ds,str) and isinstance(ts,str) and SHA.fullmatch(ds) and SHA.fullmatch(ts):
                states={file_state(corpus/(cid+"."+c["format"]),ds),file_state(corpus/(cid+".txt"),ts)}
                if states=={"identical"}:
                    state="already_verified"
                elif states & {"different","unsafe"}:
                    state="conflict_do_not_overwrite"
                else:
                    state="restore_pending"
            rows.append({"id":cid,"state":state,"reference_status":old["status"],
                         "register":str(register.relative_to(root)),"report":str(report.relative_to(root))})
        if set(refs)!={c["id"] for c in reg["cases"]}:
            raise ValueError("Unexpected candidate reference")
    return rows

def restore(root,corpus,rows):
    root,corpus=Path(root).resolve(),Path(corpus).resolve()
    # No execution on CI: originals and receipts must remain on a private PC.
    import os
    if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        raise ValueError("Private restoration is not permitted in CI")
    if corpus.is_relative_to(root):
        raise ValueError("Private corpus must be outside repository")
    corpus.mkdir(mode=0o700,parents=True,exist_ok=True)
    groups={}
    for row in rows:
        if row["state"]=="restore_pending":
            groups.setdefault((row["register"],row["report"]),[]).append(row["id"])
    receipts=[]
    for (register,report),ids in groups.items():
        cmd=[sys.executable,"-m","pib.capture_candidates","--register",register,
             "--only",*ids,"--local-corpus",str(corpus),"--expected-report",report]
        run=subprocess.run(cmd,cwd=root,capture_output=True,timeout=600)
        # Unique private receipt; no stdout with original content.
        with tempfile.NamedTemporaryFile(mode="wb",dir=corpus,prefix="restore-",suffix=".json",
                                          delete=False) as receipt:
            receipt.write(run.stdout)
            receipts.append({"receipt":Path(receipt.name).name,"returncode":run.returncode,
                             "requested":len(ids)})
        if run.returncode:
            break
    return receipts

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--corpus-dir",type=Path,required=True)
    parser.add_argument("--execute",action="store_true")
    args=parser.parse_args()
    rows=private_plan(ROOT,args.corpus_dir)
    result={"role":"private_restore_plan","execute":args.execute,"rows":rows,
            "admission_performed":False,"scoring_executed":False}
    if args.execute:
        result["receipts"]=restore(ROOT,args.corpus_dir,rows)
        result["post_restore_rows"]=private_plan(ROOT,args.corpus_dir)
    print(json.dumps(result,indent=2,ensure_ascii=False))
    if args.execute and (any(x["returncode"] for x in result["receipts"]) or
                         any(x["state"] in ("restore_pending","conflict_do_not_overwrite") for x in result["post_restore_rows"])):
        raise SystemExit(1)

if __name__=="__main__":
    main()
