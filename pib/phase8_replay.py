"""Synthetic-only Phase 8 scanner replay. Real holdout scoring deliberately disabled.

The parent passes no labels to the child. Each child imports only its own
pinned checkout. No scanner network, catalog or regional scan is allowed.
"""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from unittest.mock import patch
from urllib.parse import urlsplit

from requests import Response

PINS={"0.5.15":"ee0b1ba28bfd05b405e24e80f912f6dc99955feb",
      "0.6.0":"a012c088a8795259079ee0f6915ef8a62b580a6b",
      "Hybrid-1":"33a658614d619875692d1ac7f43a331579f19559"}
CANDIDATE="Integrated"
RUNTIME_PROFILES=("native","serial_deterministic","portable_haswell")


class FixtureClock:
    """Advance crawler pacing without sleeping during an offline read."""

    def __init__(self):
        self.elapsed=0.0

    def sleep(self,seconds):
        self.elapsed+=seconds

    def monotonic(self):
        return time.monotonic()+self.elapsed

    def __getattr__(self,name):
        return getattr(time,name)


def version_pins(candidate_sha=None):
    if candidate_sha is None:
        return PINS.copy()
    if not re.fullmatch(r"[a-f0-9]{40}",candidate_sha) or candidate_sha in PINS.values():
        raise ValueError("Candidate must have its own full commit SHA")
    return {**PINS,CANDIDATE:candidate_sha}
AS_OF=datetime(2026,12,11,8,tzinfo=timezone.utc)
ROOT=Path(__file__).resolve().parents[1]
INPUT_KEYS={"id","title","body","sector","format"}
ORIGINAL_KEYS=INPUT_KEYS-{"body"}
FIXTURES=(
 {"id":"S01","title":"Avviso pubblico selezione psicologo","body":"È indetta una selezione per psicologo. Possono partecipare i professionisti esterni. Requisiti: laurea magistrale in Psicologia (LM-51). Presentare la domanda di partecipazione entro il 20/12/2026 alle ore 12:00. Compenso orario pari a € 40,00 lordi.","sector":"Enti pubblici","format":"pdf","expected":True},
 {"id":"S02","title":"Graduatoria definitiva selezione psicologo","body":"È approvata la graduatoria definitiva della selezione per psicologo. Non sono previste nuove candidature.","sector":"Enti pubblici","format":"html","expected":False},
 {"id":"S03","title":"Concorso pubblico per il Centro Famiglia","body":"Requisiti di accesso: colloqui di ascolto, sostegno relazionale e regolazione emotiva.","sector":"Enti pubblici","format":"pdf","expected":True},
 {"id":"S04","title":"Avviso selezione esperto psicologo","body":"Sono ammessi a partecipare solo i docenti interni. Presentare la domanda di partecipazione entro il 28/12/2026.","sector":"Scuole","format":"pdf","expected":False},
 {"id":"S05","title":"Avviso pubblico selezione psicoterapeuta","body":"È indetta una selezione per psicoterapeuta. Presentare la domanda di partecipazione entro il 01/11/2026 alle ore 13:00. Compenso complessivo pari a € 2.000,00.","sector":"Enti pubblici","format":"html","expected":True},
 {"id":"S06","title":"Attivazione sportello di ascolto psicologico","body":"Si comunica che è attivo lo sportello di ascolto. Gli studenti potranno prenotare i colloqui. Il professionista è già incaricato.","sector":"Scuole","format":"html","expected":False},
)

def canonical_json(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()

def sha(obj):
    return hashlib.sha256(canonical_json(obj)).hexdigest()

def validate_inputs(cases):
    if not isinstance(cases,list) or not cases:
        raise ValueError("Empty input")
    seen=set()
    for c in cases:
        if set(c)!=INPUT_KEYS or not all(isinstance(v,str) and v.strip() for v in c.values()):
            raise ValueError("Invalid input or label leakage")
        if c["id"] in seen or not c["id"].startswith("S") or c["format"] not in ("html","pdf"):
            raise ValueError("Synthetic-only input; duplicate or invalid ID")
        seen.add(c["id"])

def pin(root,version,candidate_sha=None):
    actual=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
    if actual!=version_pins(candidate_sha)[version]:
        raise ValueError("Wrong pinned checkout")
    tracked_changes=subprocess.check_output(
        ["git","-C",str(root),"status","--porcelain","--untracked-files=no"],text=True)
    if tracked_changes:
        raise ValueError("Pinned checkout has tracked modifications")
    return actual

def child(version,root,model_dir,cases,profile='native',candidate_sha=None):
    validate_inputs(cases)
    return replay_cases(version,root,model_dir,cases,profile,candidate_sha)

def replay_cases(version,root,model_dir,cases,profile="native",candidate_sha=None,*,originals=None):
    """Internal label-free scanner replay; public CLI remains synthetic-only.

    Private callers must validate the frozen manifests and isolate the inputs
    before invoking this function. Do not call with production network URLs.
    """
    if not cases or len({c["id"] for c in cases})!=len(cases):
        raise ValueError("Missing or duplicate replay inputs")
    keys=INPUT_KEYS if originals is None else ORIGINAL_KEYS
    if any(set(c)!=keys or not all(isinstance(v,str) and v.strip() for v in c.values())
           or c["format"] not in ("html","pdf") or not c["id"].isascii()
           or not c["id"].isalnum() for c in cases):
        raise ValueError("Invalid blind input schema")
    if originals is not None and (set(originals)!={c["id"] for c in cases}
                                  or any(type(raw) is not bytes or not raw for raw in originals.values())):
        raise ValueError("Missing or invalid original bytes")
    commit=pin(root,version,candidate_sha)
    sys.path.insert(0,str(root))
    import scanner
    from semantic import SemanticAssessor,MODEL_FILES
    for name,(_,expected,_) in MODEL_FILES.items():
        with (model_dir/name).open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=expected:
                raise ValueError("Model digest mismatch")
    runtime={"profile":"native","verified":False}
    if profile in ("serial_deterministic","portable_haswell"):
        from importlib.util import spec_from_file_location,module_from_spec
        spec=spec_from_file_location('phase8_runtime_guard',Path(__file__).with_name('phase8_runtime.py'))
        guard=module_from_spec(spec)
        spec.loader.exec_module(guard)
        make_engine,verify_sentinels=guard.make_engine,guard.verify_sentinels
        # A separate assessor verifies runtime before the production replay budget.
        sentinel=make_engine(SemanticAssessor,model_dir)
        runtime=verify_sentinels(sentinel,FIXTURES,profile)
        del sentinel
        engine=make_engine(SemanticAssessor,model_dir)
        if hashlib.sha256(engine.references.tobytes()).hexdigest()!=runtime["reference_sha256"]:
            raise ValueError("Phase 8 replay engine reference mismatch")
    elif profile=="native":
        engine=SemanticAssessor(model_dir)
    else:
        raise ValueError("Unknown runtime profile")
    if version in ("Hybrid-1",CANDIDATE):
        from hybrid import HybridAssessor,load_training
        from supervised_model import fit
        engine=HybridAssessor(fit(load_training()),engine)
    predictions=[]
    for c in cases:
        base="https://replay.example.test/listing"
        url="https://replay.example.test/bando-"+c["id"]+(".pdf" if c["format"]=="pdf" else ".html")
        src={"id":"replay-"+c["id"],"name":"Replay fixture","province":"Napoli","sector":c["sector"],
             "url":base,"semantic_pilot":True}
        crawler=scanner.Crawler(10,semantic=engine)
        fetched=[];unexpected=[];semantic_trace=[]
        assess=engine.assess
        def traced_assess(title,body,*args,**kwargs):
            value=assess(title,body,*args,**kwargs)
            semantic_trace.append({'input_sha256':sha([title,body]),'margin':value.get('margin') if value else None,
                                   'hybrid':value.get('hybrid') if value else None})
            return value
        def local_get(target,**kwargs):
            fetched.append(target)
            if target==base:
                value=("html","",[(c["title"],url)],base)
            elif target==url:
                value=(c["format"],c["body"],[],url)
                if c["format"]=="pdf":
                    crawler.document_layout[url]=c["body"]
                    # No fabricated original hash, quality report or alternate extraction.
            else:
                unexpected.append(target)
                raise AssertionError("Unexpected replay request")
            crawler.cache[target]=value
            return value

        def replay_request(method,target,**kwargs):
            fetched.append(target)
            response=Response()
            response.url=target
            response.status_code=200
            path=urlsplit(target).path
            if target=="https://replay.example.test/robots.txt":
                content=b"User-agent: *\nDisallow:\n"
                content_type="text/plain"
            elif target==base and method=="GET":
                content=(f'<html><main><a href="{url}">{html.escape(c["title"])}</a>'
                         '</main></html>').encode()
                content_type="text/html; charset=utf-8"
            elif target==url and method=="GET":
                content=originals[c["id"]]
                content_type="application/pdf" if c["format"]=="pdf" else "text/html"
            else:
                # Main-document mode cannot invent the bytes for related links.
                unexpected.append(path)
                response.status_code=404
                content=b""
                content_type="text/plain"
            response.headers["Content-Type"]=content_type
            response._content=content
            response._content_consumed=True
            return response
        class FixedClock(datetime):
            @classmethod
            def now(cls,tz=None):
                return AS_OF.astimezone(tz) if tz else AS_OF.replace(tzinfo=None)
        try:
            with ExitStack() as stack:
                stack.enter_context(patch.object(engine,"assess",side_effect=traced_assess))
                stack.enter_context(patch("scanner.datetime",FixedClock))
                stack.enter_context(patch("socket.socket.connect",side_effect=AssertionError("Socket prohibited")))
                if originals is None:
                    stack.enter_context(patch.object(crawler,"get",side_effect=local_get))
                    stack.enter_context(patch.object(crawler,"allowed",return_value=True))
                    request=patch("requests.sessions.Session.request",side_effect=AssertionError("External request prohibited"))
                else:
                    stack.enter_context(patch.object(scanner,"time",FixtureClock()))
                    request=patch("requests.sessions.Session.request",side_effect=replay_request)
                stack.enter_context(request)
                rows,diag=crawler.scan(src)
        finally:
            crawler.session.close()
        if (originals is None and unexpected) or len(rows)>1 or any(row["url"]!=url for row in rows):
            raise ValueError("Invalid replay result")
        reviews=diag.get("semantic_reviews",[])
        if rows and reviews:
            raise ValueError("Confirmed and review-only overlap")
        parsed=crawler.cache.get(url)
        extraction=None if originals is None else {
            "readable":bool(parsed and parsed[1].strip()),"format":parsed[0] if parsed else None,
            "body_sha256":sha(parsed[1]) if parsed and parsed[1].strip() else None,
            "body_chars":len(parsed[1]) if parsed else 0,"ocr_calls":crawler.ocr_count,
            "unarchived_requests":len(unexpected),
        }
        predictions.append({"id":c["id"],"confirmed":bool(rows),"review_only":bool(reviews),
            "detail_read":url in fetched,"native_row":rows[0] if rows else None,
            "native_reviews":reviews,"native_amendments":diag.get("amendments",[]),
            "input_url":url,"semantic_trace":semantic_trace,"extraction":extraction,
            "diagnostics":{"status":diag["status"],"errors":diag.get("errors",[]),
            "fixture_reads":len(fetched)}})
    input_hash=sha(cases) if originals is None else sha(
        [{**c,"original_sha256":hashlib.sha256(originals[c["id"]]).hexdigest()} for c in cases])
    return {"version":version,"commit":commit,"input_sha256":input_hash,
            "mode":"common_text" if originals is None else "archived_main_document",
            "as_of":AS_OF.isoformat(),"predictions":predictions,"runtime":runtime,
            "semantic_scored":engine.scored,"semantic_error":engine.error,
            "hybrid_summary":engine.summary() if version in ("Hybrid-1",CANDIDATE) else None}

def classification(truth,predictions):
    if any(type(y) is not bool for y in truth.values()):
        raise ValueError("Invalid labels")
    by={}
    for p in predictions:
        if p["id"] in by or p["id"] not in truth:
            raise ValueError("Unexpected or duplicate prediction")
        if type(p["confirmed"]) is not bool or type(p["review_only"]) is not bool or (p["confirmed"] and p["review_only"]):
            raise ValueError("Invalid prediction")
        by[p["id"]]=p
    tp=fp=tn=fn=rp=rn=missing=0
    for cid,y in truth.items():
        p=by.get(cid)
        confirmed=bool(p and p["confirmed"])
        review=bool(p and p["review_only"])
        missing+=int(p is None)
        tp+=int(y and confirmed);fp+=int(not y and confirmed)
        tn+=int(not y and not confirmed);fn+=int(y and not confirmed)
        rp+=int(y and review);rn+=int(not y and review)
    ratio=lambda n,d:n/d if d else None
    return {"tp":tp,"fp":fp,"tn":tn,"fn":fn,"precision":ratio(tp,tp+fp),
            "recall":ratio(tp,tp+fn),"f1":ratio(2*tp,2*tp+fp+fn),"specificity":ratio(tn,tn+fp),
            "review_only_positive":rp,"review_only_negative":rn,
            "confirmed_or_review_recall":ratio(tp+rp,tp+fn),
            "missing_predictions":missing,"prediction_coverage":ratio(len(by),len(truth))}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--child",choices=(*PINS,CANDIDATE))
    p.add_argument("--checkout",type=Path)
    p.add_argument("--checkouts",type=Path)
    p.add_argument("--candidate-sha")
    p.add_argument("--model-dir",type=Path,required=True)
    p.add_argument("--profile",choices=RUNTIME_PROFILES,default="native")
    p.add_argument("--qemu",type=Path)
    a=p.parse_args()
    pins=version_pins(a.candidate_sha)
    if a.child:
        print(json.dumps(child(a.child,a.checkout.resolve(),a.model_dir.resolve(),json.load(sys.stdin),
                               a.profile,a.candidate_sha),ensure_ascii=False))
        return
    from semantic import prepare_model
    prepare_model(a.model_dir)
    inputs=[{k:v for k,v in c.items() if k in INPUT_KEYS} for c in FIXTURES]
    truth={c["id"]:c["expected"] for c in FIXTURES}
    from pib.phase8_adapter import adapt
    env=dict(os.environ)
    prefix=[]
    if a.profile!="native":
        from pib.phase8_runtime import THREAD_ENV
        env.update(THREAD_ENV)
    if a.profile=="portable_haswell":
        from pib.phase8_runtime import portable_command
        if not a.qemu:
            p.error("--qemu is required for portable_haswell")
        prefix=portable_command(a.qemu)
    elif a.qemu:
        p.error("--qemu requires portable_haswell")
    results={}
    for version,commit in pins.items():
        folder=(a.checkouts/version).resolve()
        command=[*prefix,sys.executable,str(Path(__file__).resolve()),"--child",version,
                 "--checkout",str(folder),"--model-dir",str(a.model_dir.resolve()),"--profile",a.profile]
        if a.candidate_sha:
            command.extend(("--candidate-sha",a.candidate_sha))
        process=subprocess.run(command,input=json.dumps(inputs),
             capture_output=True,text=True,check=False,timeout=180,cwd=folder,env=env)
        if process.returncode:
            raise RuntimeError(f'Synthetic replay {version}: {process.stderr[-3000:]}')
        r=json.loads(process.stdout)
        if r["input_sha256"]!=sha(inputs) or r["commit"]!=commit or r["semantic_error"]:
            raise ValueError("Replay integrity or model error")
        if r["hybrid_summary"] and (r["hybrid_summary"]["nb_errors"] or r["hybrid_summary"]["e5_errors"]):
            raise ValueError("Hybrid inference error")
        if a.profile!="native" and not r["runtime"]["verified"]:
            raise ValueError("Runtime was not verified")
        r["normalized_predictions"]=[adapt(p) for p in r["predictions"]]
        r["metrics"]=classification(truth,r["predictions"])
        if r["metrics"]["missing_predictions"]:
            raise ValueError("Missing replay result")
        results[version]=r
    gate=all(r["predictions"][0]["confirmed"] and not r["predictions"][1]["confirmed"] and
             not r["predictions"][3]["confirmed"] and r["predictions"][4]["confirmed"]
             for r in results.values())
    report={"role":"phase8_synthetic_replay","input_sha256":sha(inputs),"as_of":AS_OF.isoformat(),
            "fixture_count":len(inputs),"runtime_profile":a.profile,"versions":results,"technical_gate":gate,
            "independent_scoring":False,"catalog_written":False,
            "limitations":["Synthetic text replay only; original-byte extraction, portal discovery and linked procedures not measured.",
                           "Fixture URLs and source sectors are controlled, no live publication claims.",
                           "Review-only results are time-dependent and use the fixed reference date.",
                           "Native and conservatively mapped fields preserved; unsupported fields remain missing."]}
    print(json.dumps(report,indent=2,ensure_ascii=False))
    if not gate:raise SystemExit(1)
if __name__=="__main__":
    main()
