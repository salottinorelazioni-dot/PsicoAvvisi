"""Controlled Phase 8 inference profile, shared unchanged by all pinned versions.

This is a benchmark runtime guard, not a change to the deployed semantic model.
A failing sentinel aborts the run; it never adjusts a threshold or uses holdout.
"""
import hashlib
import os
from pathlib import Path
from unittest.mock import patch

THREAD_ENV={"OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1",
            "MKL_NUM_THREADS":"1","TOKENIZERS_PARALLELISM":"false"}
REFERENCE_SHA="2a67fc5023fad6de434eb5803c8b41a8014510de43348319db5937da593bd068"
SENTINELS={"S01":0.029,"S02":-0.0071,"S03":0.0265,"S04":None,
           "S05":0.0492,"S06":0.0491}
PORTABLE_CPU="Haswell-v4"
PORTABLE_BINARY_SHA="36d35ffe5363bd49bfa9c2b6a048e9fb2e798fea38285a5a45f52d34f9869089"
PORTABLE_REFERENCE_SHA="85ac6febb3de3d77c31326f8bb25bc49b2a9fc90a7c40692c1e950d5132af537"
PORTABLE_SENTINELS={"S01":0.0372,"S02":0.0008,"S03":0.026,"S04":None,
                    "S05":0.0568,"S06":0.0443}

def portable_command(qemu):
    executable=Path(qemu).resolve(strict=True)
    with executable.open("rb") as file:
        if hashlib.file_digest(file,"sha256").hexdigest()!=PORTABLE_BINARY_SHA:
            raise ValueError("Phase 8 QEMU binary digest mismatch")
    return [str(executable),"-cpu",PORTABLE_CPU]

def make_engine(factory,folder):
    import numpy as np
    import onnxruntime as rt
    import tokenizers
    if (rt.__version__,np.__version__,tokenizers.__version__)!=("1.22.1","2.2.6","0.21.4"):
        raise ValueError("Phase 8 inference dependency mismatch")
    if any(os.environ.get(k)!=v for k,v in THREAD_ENV.items()):
        raise ValueError("Phase 8 thread environment must be set before imports")
    original=rt.InferenceSession
    def session(*args,**kwargs):
        options=kwargs["sess_options"]
        options.intra_op_num_threads=1
        options.inter_op_num_threads=1
        options.execution_mode=rt.ExecutionMode.ORT_SEQUENTIAL
        options.graph_optimization_level=rt.GraphOptimizationLevel.ORT_DISABLE_ALL
        options.use_deterministic_compute=True
        return original(*args,**kwargs)
    with patch.object(rt,"InferenceSession",side_effect=session):
        return factory(folder)

def verify_sentinels(engine,fixtures,profile="serial_deterministic"):
    if profile=="portable_haswell":
        reference_sha,sentinels=PORTABLE_REFERENCE_SHA,PORTABLE_SENTINELS
    elif profile=="serial_deterministic":
        reference_sha,sentinels=REFERENCE_SHA,SENTINELS
    else:
        raise ValueError("Unknown controlled runtime profile")
    reference=hashlib.sha256(engine.references.tobytes()).hexdigest()
    if reference!=reference_sha:
        raise ValueError(f"Phase 8 reference vectors differ from diagnostic: actual={reference}, expected={reference_sha}")
    rows={}
    for c in fixtures:
        result=engine.assess(c["title"],c["body"])
        rows[c["id"]]=result["margin"] if result else None
    if rows!=sentinels or engine.error:
        raise ValueError(f"Phase 8 synthetic runtime sentinel mismatch: actual={rows!r}; expected={sentinels!r}; error={engine.error!r}")
    return {"reference_sha256":reference,"sentinels":rows,
            "profile":profile,"verified":True}
