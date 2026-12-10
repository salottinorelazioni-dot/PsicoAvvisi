"""Bounded diagnosis of exact evidence mismatch and PDF integrity. No scoring or publishing."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from io import BytesIO
from pypdf import PdfReader
from pib.capture_candidates import fetch
from pib.independent import norm
from scanner import Crawler

ROOT=Path(__file__).resolve().parent

def match_pages(texts,evidence):
    target=norm(evidence)
    return [i+1 for i,text in enumerate(texts) if target in norm(text)]

def digest(data):
    return hashlib.sha256(data).hexdigest()

def diagnose(raw,case,previous):
    actual=digest(raw)
    if actual!=previous["document_sha256"]:
        return {"id":case["id"],"status":"changed_document","document_sha256":actual}
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Not a PDF")
    reader=PdfReader(BytesIO(raw))
    pages=len(reader.pages)
    if not 1<=pages<=80:
        raise ValueError("page limit")
    engines={}
    with TemporaryDirectory() as work:
        path=Path(work)/"document.pdf"
        path.write_bytes(raw)
        for option in ("-layout","-raw"):
            try:
                res=subprocess.run(["pdftotext",option,str(path),"-"],capture_output=True,check=True,timeout=20)
                text=res.stdout.decode("utf-8","replace")
                engines["pdftotext"+option]={"text_sha256":digest(text.encode()),"matching_pages":match_pages(text.split("\f"),case["evidence"])}
            except Exception:
                engines["pdftotext"+option]={"error":"extraction failed"}
        try:
            texts=[page.extract_text() or "" for page in reader.pages]
            engines["pypdf"]={"text_sha256":digest("\f".join(texts).encode()),"matching_pages":match_pages(texts,case["evidence"])}
        except Exception:
            engines["pypdf"]={"error":"extraction failed"}
        # Signature check only; no certificate trust verification, no network checks.
        try:
            sig=subprocess.run(["pdfsig","-nocert","-no-ocsp",str(path)],capture_output=True,timeout=15)
            output=sig.stdout.decode("utf-8","replace")
            signature={"tool_exit":sig.returncode,"valid_signature":bool(re.search(r"Signature Validation:\s*Signature is Valid",output,re.I)),
                       "entire_document_signed":"Total document signed" in output,
                       "no_signatures": "does not contain any signatures" in output.lower(),
                       "certificate_trust_checked":False}
        except Exception:
            signature={"error":"signature check unavailable"}
    return {"id":case["id"],"status":"same_original_diagnosed","document_sha256":actual,"pages":pages,
            "layout_matches_previous_text_hash":engines.get("pdftotext-layout",{}).get("text_sha256")==previous["text_sha256"],
            "engines":engines,"signature":signature}

def main():
    request=json.loads((ROOT/"capture-diagnostics.json").read_text(encoding="utf-8"))
    targets=request["targets"]
    if len(targets)>4 or len({t["id"] for t in targets})!=len(targets):
        raise ValueError("At most four unique explicit targets")
    crawler=Crawler(max_requests=16)
    rows=[]
    for target in targets:
        batch=target["batch"]
        if not re.fullmatch(r"[0-9]{2}",batch):
            raise ValueError("Invalid batch")
        register=json.loads((ROOT/f"holdout-candidates-{batch}.json").read_text(encoding="utf-8"))
        report_path=ROOT/f"result-candidate-capture-{batch}-2026-12-10.json"
        previous=json.loads(report_path.read_text(encoding="utf-8"))
        case=next(c for c in register["cases"] if c["id"]==target["id"])
        old=next(c for c in previous["cases"] if c["id"]==target["id"])
        if case["format"]!="pdf" or not old.get("document_sha256"):
            raise ValueError("Only previously captured PDFs permitted")
        try:
            raw,url,ctype=fetch(crawler,case["source"])
            rows.append(diagnose(raw,case,old))
        except Exception as exc:
            rows.append({"id":case["id"],"status":"diagnostic_failed","error":str(exc)[:240]})
    print(json.dumps({"role":"capture_diagnostics_only","cases":rows,"requests":crawler.count,
                      "classification_executed":False,"production_enabled":False,
                      "limitations":["Matching evidence is not admission; signature integrity does not prove completeness or certificate trust."]},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
