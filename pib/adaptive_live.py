"""Targeted authentic development subgraphs, same HTTP snapshot for both scanners.

Gold and explicit scope are fixed before the run. Out-of-scope paths are not
fetched; this is NOT a full source scan, nor an independent sample. No text
or unreviewed notices are persisted. A match requires actual detail response
and a classified row for a registered, previously corroborated procedure.
"""
import json
from pathlib import Path
from unittest.mock import patch
from scanner import Crawler
from dedup import url_key
from adaptive_crawler import profile_for
from smart_discovery import failure_category

REGISTER=Path(__file__).with_name("adaptive-development-register-01.json")
NETWORK_LIMIT=24
LOGICAL_LIMIT=16

def compare(case):
    src=case["source"]
    root=src["url"]
    pages={url_key(x) for x in [root,*case["pages"]]}
    targets=[{url_key(x) for x in [t["url"],*t.get("aliases",[])]} for t in case["targets"]]
    allowed=pages|set().union(*targets)|{url_key(x) for x in case["documents"]}
    transport=Crawler(max_requests=NETWORK_LIMIT,adaptive=False)
    memo={}
    def scoped_get(url,**kwargs):
        if url_key(url) not in allowed:
            raise RuntimeError("benchmark_scope")
        # No external source discovery beyond this explicit registered graph.
        if url not in memo:
            try:
                memo[url]=(transport.get(url,**kwargs),None)
            except Exception as exc:
                memo[url]=(None,exc)
        response,error=memo[url]
        if error:raise error
        return response
    def run(adaptive):
        crawler=Crawler(max_requests=LOGICAL_LIMIT,adaptive=adaptive)
        # Reuse actual transport responses and parsing state; do not copy source
        # routing state. Both algorithms encounter identical fetched pages.
        for attr in ("cache","pdf_hashes","listing_entries","unisa_entries","school_attachments","institutional_attachments","principal_links","discovery_links","discovery_bases","content_link_count","notice_page_primary","document_layout","document_etags","inpa_metadata"):
            setattr(crawler,attr,getattr(transport,attr))
        attempted=set();successful=set();errors={};scope_blocked=set()
        def fetch(url,**kwargs):
            key=url_key(url)
            if key not in allowed:
                scope_blocked.add(key)
                raise RuntimeError("benchmark_scope")
            if url not in attempted:
                if crawler.count>=LOGICAL_LIMIT:raise RuntimeError("limite richieste raggiunto")
                attempted.add(url);crawler.count+=1
            try:
                result=scoped_get(url,**kwargs)
                successful.add(key)
                successful.add(url_key(result[3]))
                return result
            except Exception as exc:
                errors[url]=failure_category(exc)
                raise
        try:
            with patch.object(crawler,"get",side_effect=fetch):
                rows,diag=crawler.scan(src)
        finally:crawler.session.close()
        returned={url_key(row["url"]):row for row in rows}
        matched=[]
        for i,keys in enumerate(targets):
            if any(k in returned and k in successful and returned[k].get("recruitment_evidence") for k in keys):
                matched.append(i)
        return {"matched":matched,"found":len(matched),"listing_pages":len(successful&pages),
                "logical_requests":len(attempted),"scope_blocked":len(scope_blocked),
                "detail_candidates":diag["details"],"status":diag["status"],
                "navigation_attempts":diag["acquisition"].get("adaptive_navigation_attempts",0),
                "errors":sorted(errors.values()),"unreviewed_rows":sum(k not in set().union(*targets) for k in returned)}
    try:
        baseline=run(False)
        adaptive=run(True)
        return {"id":case["id"],"profile":profile_for(src).name,"expected":len(targets),
                "baseline":baseline,"adaptive":adaptive,"network_requests":transport.count}
    finally:transport.session.close()

def main():
    register=json.loads(REGISTER.read_text(encoding="utf-8"))
    assert register["role"]=="adaptive_known_development_only" and len(register["cases"])<=4
    rows=[compare(c) for c in register["cases"]]
    report={"role":"authentic_adaptive_development_only","cases":rows,
            "expected":sum(x["expected"] for x in rows),"baseline_found":sum(x["baseline"]["found"] for x in rows),
            "adaptive_found":sum(x["adaptive"]["found"] for x in rows),
            "baseline_listing_pages":sum(x["baseline"]["listing_pages"] for x in rows),
            "adaptive_listing_pages":sum(x["adaptive"]["listing_pages"] for x in rows),
            "network_requests":sum(x["network_requests"] for x in rows),
            "holdout_read":False,"regional_scan":False,"production_enabled":False,
            "limitations":["Explicit development subgraphs, not a whole-source scan; no unreviewed row is scored.","A match means the registered detail was fetched and the scanner returned a recruitment row; not a claim that the original PDF was recovered or the notice remains open.","Shared response cache; equal logical budgets and unchanged scanner page/detail limits."]}
    report["gate_passed"]=report["adaptive_found"]>report["baseline_found"] and report["adaptive_listing_pages"]>=report["baseline_listing_pages"] and all(set(r["baseline"]["matched"])<=set(r["adaptive"]["matched"]) for r in rows)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
