"""Phase 8 E5 CPU diagnostic, synthetic inputs only; no scoring or model changes."""
import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

from pib.phase8_replay import FIXTURES, PINS, pin

PROFILES = ("native", "serial_deterministic")
ENV = {"OMP_NUM_THREADS":"1", "OPENBLAS_NUM_THREADS":"1",
       "MKL_NUM_THREADS":"1", "TOKENIZERS_PARALLELISM":"false"}

def digest(value):
    return hashlib.sha256(value).hexdigest()

def fingerprint(rt):
    cpu = {}
    path = Path("/proc/cpuinfo")
    if path.exists():
        for line in path.read_text().split("\n\n")[0].splitlines():
            if ":" in line:
                key, value = (s.strip() for s in line.split(":", 1))
                if key in ("vendor_id","model name","cpu family","model","stepping","microcode","flags"):
                    cpu[key] = value
    return {"machine":platform.machine(),"python":sys.version,
            "kernel":platform.release(),"cpu":cpu,
            "ort":rt.__version__,"ort_build":rt.get_build_info(),
            "providers":rt.get_available_providers(),
            "runner_image":os.environ.get("ImageVersion"),
            "threads":{k:os.environ.get(k) for k in ENV}}

def probe(root, folder, profile):
    pin(root, "Hybrid-1")
    sys.path.insert(0,str(root))
    import onnxruntime as rt
    import numpy as np
    import tokenizers
    from semantic import SemanticAssessor, MODEL_FILES, passages, REVIEW_MARGIN
    for name,(_,expected,_) in MODEL_FILES.items():
        with (folder/name).open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=expected:
                raise ValueError("Model checksum mismatch")
    original=rt.InferenceSession
    def session(*args, **kwargs):
        options=kwargs["sess_options"]
        if profile=="serial_deterministic":
            options.intra_op_num_threads=1
            options.inter_op_num_threads=1
            options.execution_mode=rt.ExecutionMode.ORT_SEQUENTIAL
            options.graph_optimization_level=rt.GraphOptimizationLevel.ORT_DISABLE_ALL
            options.use_deterministic_compute=True
        return original(*args,**kwargs)
    with patch.object(rt,"InferenceSession",side_effect=session):
        engine=SemanticAssessor(folder,maximum=100)
    rows=[]
    for repeat in range(3):
        for case in FIXTURES:
            sections=passages(case["body"])
            tokens=engine.tokenizer.encode_batch([f'passage: {case["title"][:180]} {s}' for s in sections]) if sections else []
            result=engine.assess(case["title"],case["body"])
            rows.append({"repeat":repeat,"id":case["id"],
                         "token_digest":digest(json.dumps([t.ids for t in tokens]).encode()),
                         "margin":result["margin"] if result else None,
                         "review":result["margin"]>=REVIEW_MARGIN if result else False})
    if engine.error: raise RuntimeError(engine.error)
    opts=engine.model.get_session_options()
    return {"profile":profile,"fingerprint":{**fingerprint(rt),"numpy":np.__version__,"tokenizers":tokenizers.__version__},
            "session":{"intra":opts.intra_op_num_threads,"inter":opts.inter_op_num_threads,
                       "optimization":str(opts.graph_optimization_level),"deterministic":opts.use_deterministic_compute},
            "reference_digest":digest(engine.references.tobytes()),"rows":rows}

def summarize(runs):
    result={}
    for profile in PROFILES:
        chosen=[r for r in runs if r["profile"]==profile]
        cases={}
        for run in chosen:
            for row in run["rows"]:
                cases.setdefault(row["id"],[]).append((row["margin"],row["review"],row["token_digest"]))
        result[profile]={cid:{"margins":sorted({v[0] for v in rows if v[0] is not None}),
                               "review_stable":len({v[1] for v in rows})==1,
                               "token_stable":len({v[2] for v in rows})==1,
                               "observations":len(rows),
                               "missing":sum(v[0] is None for v in rows)}
                         for cid,rows in cases.items()}
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--checkout",type=Path,required=True)
    parser.add_argument("--model-dir",type=Path,required=True)
    parser.add_argument("--child",choices=PROFILES)
    a=parser.parse_args()
    root=a.checkout.resolve();folder=a.model_dir.resolve()
    if a.child:
        print(json.dumps(probe(root,folder,a.child)))
        return
    from semantic import prepare_model
    prepare_model(folder)
    runs=[]
    for profile in PROFILES:
        for _ in range(2):
            env=dict(os.environ)
            if profile=="serial_deterministic": env.update(ENV)
            cmd=[sys.executable,"-m","pib.phase8_e5_probe","--checkout",str(root),"--model-dir",str(folder),"--child",profile]
            runs.append(json.loads(subprocess.check_output(cmd,env=env,text=True,timeout=120)))
    print(json.dumps({"role":"synthetic_cpu_diagnostic","candidate":PINS["Hybrid-1"],
                      "independent_scoring":False,"runs":runs,"summary":summarize(runs)},indent=2))

if __name__=="__main__":
    main()
