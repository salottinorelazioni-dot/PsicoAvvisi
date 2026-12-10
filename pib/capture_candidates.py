"""Bounded capture of explicit reviewed holdout URLs. No discovery, no scoring, no publishing."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urljoin,urlsplit
from collections import Counter

from bs4 import BeautifulSoup
from pypdf import PdfReader
from io import BytesIO
from scanner import Crawler, public_http_url
from pib.independent import norm, canonical, known_index, shingles
from pib.private_corpus import select_cases, reference_matches, save_private

ROOT=Path(__file__).resolve().parents[1]
MAX_BYTES=12*1024*1024
MAX_PAGES=80
MAX_CASES=20

def fetch(crawler,url):
    seen=set()
    for _ in range(5):
        if url in seen or not public_http_url(url):
            raise ValueError("Invalid/looping public URL")
        seen.add(url)
        if crawler.count>=crawler.max_requests:
            raise ValueError("request limit")
        if not crawler.allowed(url):
            p=urlsplit(url)
            raise ValueError(crawler.robots_errors.get(p.scheme+"://"+p.netloc) or "robots.txt: accesso non consentito")
        if crawler.count>=crawler.max_requests or not crawler.wait_for_host(url):
            raise ValueError("request/crawl-delay limit")
        with crawler.session.get(url,timeout=(5,12),stream=True,allow_redirects=False) as response:
            if response.is_redirect:
                new=urljoin(url,response.headers.get("Location",""))
                if urlsplit(url).scheme=="https" and urlsplit(new).scheme!="https":
                    raise ValueError("HTTPS downgrade")
                url=new
                continue
            response.raise_for_status()
            raw=bytearray()
            for chunk in response.iter_content(65536):
                raw.extend(chunk)
                if len(raw)>MAX_BYTES:
                    raise ValueError("document exceeds size limit")
            return bytes(raw),url,response.headers.get("Content-Type","")
    raise ValueError("redirect limit")

def extract(raw,fmt,content_type):
    if fmt=="pdf":
        if not raw.startswith(b"%PDF-"):
            raise ValueError("not original PDF")
        reader=PdfReader(BytesIO(raw))
        pages=len(reader.pages)
        if not 1<=pages<=MAX_PAGES:
            raise ValueError("page limit")
        with TemporaryDirectory() as work:
            path=Path(work)/"notice.pdf"
            path.write_bytes(raw)
            result=subprocess.run(["pdftotext","-layout",str(path),"-"],capture_output=True,check=True,timeout=20)
        text=result.stdout.decode("utf-8","replace")
        page_text=text.split("\f")
        if page_text and not page_text[-1].strip():
            page_text.pop()
        if len(page_text)!=pages:
            raise ValueError("page count mismatch")
        blank=sum(len(norm(x))<30 for x in page_text)
        return text,{"pages":pages,"low_text_pages":blank,"extraction":"pdftotext-layout"}
    if fmt!="html" or "html" not in content_type.lower():
        raise ValueError("wrong content type")
    soup=BeautifulSoup(raw,"html.parser")
    for tag in soup(["script","style","nav","footer","header","noscript"]):
        tag.decompose()
    content=soup.select_one("article, main, [role=main]") or soup.body or soup
    return content.get_text("\n",strip=True),{"extraction":"html-main","pages":None,"low_text_pages":None}

def inspect(case,raw,final_url,content_type,known):
    text,meta=extract(raw,case["format"],content_type)
    document_sha=hashlib.sha256(raw).hexdigest()
    text_sha=hashlib.sha256(text.encode("utf-8")).hexdigest()
    body=norm(text)
    if len(body)<250:
        raise ValueError("insufficient text")
    evidence_found=norm(case["evidence"]) in body
    known_url=any(canonical(case["source"]) in k["urls"] or canonical(final_url) in k["urls"] for k in known)
    known_hash=any(document_sha==k.get("hash") for k in known)
    signature=shingles(text)
    similarities=[]
    for item in known:
        other=item.get("shingles",set())
        n=min(len(signature),len(other))
        if n>=20:
            score=len(signature & other)/n
            if score>=.8:
                similarities.append({"known_id":item.get("id"),"overlap":round(score,4)})
    status=("known_overlap" if known_url or known_hash else "evidence_missing" if not evidence_found else
            "page_review_required" if meta["low_text_pages"] else "captured_pending_family_audit")
    report={"id":case["id"],"status":status,"final_url":final_url,
            "document_sha256":document_sha,"text_sha256":text_sha,"bytes":len(raw),
            "normalized_chars":len(body),"evidence_found":evidence_found,
            "known_url_overlap":known_url,"known_hash_overlap":known_hash,
            "known_text_overlap_flags":similarities,**meta}
    return report,text

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--register",type=Path,default=ROOT/"pib/holdout-candidates-01.json")
    parser.add_argument("--local-corpus",type=Path,help="Optional local private folder; never upload automatically")
    parser.add_argument("--only",nargs="+",help="Explicit candidate IDs within the selected register")
    parser.add_argument("--expected-report",type=Path,help="Verify prior document and text hashes before local archival")
    args=parser.parse_args()
    if args.expected_report and not args.local_corpus:
        parser.error("--expected-report requires --local-corpus")
    if args.local_corpus and args.local_corpus.resolve().is_relative_to(ROOT.resolve()):
        parser.error("Private corpus must be outside the repository")
    register=json.loads(args.register.read_text(encoding="utf-8"))
    cases=register["cases"]
    if register["role"]!="holdout_candidate_register" or len(cases)>MAX_CASES:
        raise ValueError("Invalid/oversize register")
    if len({c["id"] for c in cases})!=len(cases):
        raise ValueError("duplicate candidate ID")
    cases=select_cases(cases,args.only)
    expected={}
    if args.expected_report:
        prior=json.loads(args.expected_report.read_text(encoding="utf-8"))
        if prior.get("role")!="candidate_capture_only" or prior.get("classification_executed") is not False:
            parser.error("Expected report must be a capture-only report")
        expected={r["id"]:r for r in prior["cases"]}
        if len(expected)!=len(prior["cases"]) or any(c["id"] not in expected for c in cases):
            parser.error("Missing or duplicate reference record")
    known=known_index()
    crawler=Crawler(max_requests=80)
    reports=[]
    captured=[]
    pairs=[]
    for case in cases:
        try:
            if not re.fullmatch(r"H\d{3}",case["id"]):
                raise ValueError("invalid candidate ID")
            raw,url,ctype=fetch(crawler,case["source"])
            report,text=inspect(case,raw,url,ctype,known)
            signature=shingles(text)
            for previous,other,previous_hash in captured:
                n=min(len(signature),len(other))
                overlap=len(signature & other)/n if n else 0
                same_family=case["family"]==previous["family"]
                same_hash=report["document_sha256"]==previous_hash
                if same_family or same_hash or (n>=20 and overlap>=.8):
                    pairs.append({"a":previous["id"],"b":case["id"],"same_declared_family":same_family,
                                  "same_hash":same_hash,"overlap":round(overlap,4)})
            captured.append((case,signature,report["document_sha256"]))
            if args.local_corpus:
                if args.expected_report and not reference_matches(report,expected[case["id"]]):
                    report["private_copy"]="reference_hash_mismatch_not_saved"
                elif report["status"] in ("captured_pending_family_audit","page_review_required","evidence_missing"):
                    save_private(args.local_corpus,case,raw,text,ROOT)
                    report["private_copy"]="saved_or_identical_existing"
                else:
                    report["private_copy"]="status_not_eligible_for_archive"
        except Exception as exc:
            report={"id":case["id"],"status":"capture_failed","error":str(exc)[:240]}
        reports.append(report)
    print(json.dumps({"role":"candidate_capture_only","cases":reports,"counts":dict(Counter(r["status"] for r in reports)),
                      "requests":crawler.count,"within_batch_family_flags":pairs,"classification_executed":False,"production_enabled":False,
                      "limitations":["Evidence match is not a full-document review or family audit",
                                     "No OCR in this bounded initial capture; low-text pages require review"]},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
