"""Targeted known development notices only; same live responses reused in both algorithms.
No regional scan, no publication, no holdout, no document text in report.
"""
import json,re
from unittest.mock import patch
import scanner
from pathlib import Path
from scanner import Crawler
from smart_discovery import legacy_links,failure_category
from dedup import url_key
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parent
LIMIT=64

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--register",type=Path,default=ROOT/"smartdiscovery-development-register.json")
    args=parser.parse_args()
    register=json.loads(args.register.read_text(encoding="utf-8"))
    if register["role"]!="known_development_only" or len(register["cases"])>6:
        raise ValueError("Invalid bounded register")
    crawler=Crawler(max_requests=LIMIT)
    rows=[]
    for case in register["cases"]:
        failed={}
        memo={}
        start=crawler.count
        crawler.ocr_count=0  # separate targeted procedure; same budget for both algorithms
        def fetch(url):
            if url not in memo:
                try:
                    memo[url]=crawler.get(url)
                except Exception as exc:
                    failed[url]=failure_category(exc)
                    memo[url]=None
            return memo[url]
        # The locator is predeclared by inspection of the public page, not passed
        # to discovery. Freeze its current literal value before either algorithm
        # fetches an attachment. Required title terms and size are separate checks.
        button=case.get("expected_button")
        declared=[]
        original_scoped=scanner.scoped_links
        def observe(content,base,canonical,**kwargs):
            if button and content is not None and not declared:
                matches=content.select(button["selector"])
                if len(matches)==1:
                    raw=matches[0].get(button["attribute"],"")
                    target=canonical(kwargs.get("resolution_base") or base,raw) if raw else ""
                    if target:
                        declared.append(target)
            return original_scoped(content,base,canonical,**kwargs)
        with patch("scanner.scoped_links",side_effect=observe):
            root=fetch(case["page"])
        row={"id":case["id"],"expected":len(case.get("expected",[]))+(1 if button else 0),"root_status":root[0] if root else "unavailable"}
        if button:
            row["published_button_present"]=len(declared)==1
        if not root or root[0]!="html":
            row.update(legacy_found=0,smart_found=0,requests=crawler.count-start,errors=list(failed.values()))
            rows.append(row);continue
        final=root[3]
        initial=[u for _,u in legacy_links(root[2])]
        # Same per-source attachment ceiling for both; reserve in order.
        old_seen=set()
        old=[]
        for url in dict.fromkeys(initial):
            if url==final or len(old_seen)>=16:
                continue
            old_seen.add(url)
            response=fetch(url)
            if response and response[0] in ("pdf","docx","zip"):
                old.append((url,response))
        new_seen=set()
        def available(url):
            if url==final or (url not in new_seen and len(new_seen)>=16):
                return False
            new_seen.add(url)
            return True
        new,extra=crawler.discover_attachments(final,initial,fetch,available=available)
        expected_urls=[*case.get("expected",[]),*declared]
        expected={url_key(x) for x in expected_urls}
        button_key=url_key(declared[0]) if declared else None
        def matched(items):
            result={}
            for url,response in items:
                # The crawler sets a SHA-256 only on fetched readable PDFs.
                if response[0]!="pdf":
                    continue
                final_url=response[3]
                sha=crawler.pdf_hashes.get(final_url)
                if not sha:
                    continue
                keys={url_key(url),url_key(final_url)}
                for key in expected&keys:
                    if button_key and key==button_key:
                        receipt=crawler.pdf_receipts.get(final_url,{})
                        body=response[1]
                        if not all(re.search(pattern,body,re.I) for pattern in button["required_patterns"]):
                            continue
                        expected_bytes=button["size_kib"]*1024
                        if not receipt.get("bytes") or abs(receipt["bytes"]-expected_bytes)>expected_bytes*0.02:
                            continue
                        row["button_document_content_and_size_verified"]=True
                    result[key]=sha
            return result
        old_found,new_found=matched(old),matched(new)
        def receipts(attempted):
            return {url_key(url):r["sha256"] for url in attempted for r in [crawler.pdf_receipts.get(url,{})]
                    if url_key(url) in expected and r.get("declared_pages") and r.get("sha256")}
        old_receipts,new_receipts=receipts(old_seen),receipts(new_seen)
        row.update(legacy_found=len(old_found),smart_found=len(new_found),
                   legacy_originals_received=len(old_receipts),smart_originals_received=len(new_receipts),
                   legacy_receipt_hashes=sorted(old_receipts.values()),smart_receipt_hashes=sorted(new_receipts.values()),
                   legacy_documents=len(old),smart_documents=len(new),
                   legacy_attempts=len(old_seen),smart_attempts=len(new_seen),
                   extra_attempts=extra,requests=crawler.count-start,
                   legacy_verified_hashes=sorted(old_found.values()),smart_verified_hashes=sorted(new_found.values()),
                   errors=sorted(failed.values()),
                   scoped_candidates=len(crawler.discovery_links.get(final,[])),
                   expected_failure_codes=sorted({code for url,code in failed.items() if url_key(url) in expected}),
                   published_base_used=crawler.discovery_bases.get(final,False),
                   failed_path_matches_expected_filename=sum(any(urlsplit(url).path.rsplit("/",1)[-1]==urlsplit(target).path.rsplit("/",1)[-1] for target in expected_urls) for url in failed),
                   legacy_candidate_path_matches_expected_filename=sum(any(urlsplit(url).path.rsplit("/",1)[-1]==urlsplit(target).path.rsplit("/",1)[-1] for target in expected_urls) for url in old_seen))
        rows.append(row)
    crawler.session.close()
    report={"role":"authentic_known_development_only","cases":rows,
            "legacy_found":sum(r["legacy_found"] for r in rows),
            "smart_found":sum(r["smart_found"] for r in rows),
            "expected":sum(r["expected"] for r in rows),"requests":crawler.count,
            "legacy_originals_received":sum(r.get("legacy_originals_received",0) for r in rows),
            "smart_originals_received":sum(r.get("smart_originals_received",0) for r in rows),
            "holdout_read":False,"regional_scan":False,"production_enabled":False,
            "limitations":["Known development URLs only; not an independent sample. Shared live fetch/cache. Unmatched documents not counted as verified targets. No original or text retained."]}
    report["gate_passed"]=report["smart_found"]>report["legacy_found"] and all(r["smart_found"]>=r["legacy_found"] for r in rows)
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
