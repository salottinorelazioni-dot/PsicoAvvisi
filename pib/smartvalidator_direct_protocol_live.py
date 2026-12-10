"""Known development only: direct officially indexed PDF, no catalogue gate."""
import json
from scanner import Crawler
from smart_validator import cancellation_fact
from smart_discovery import failure_category

URL = "https://amministrazionetrasparente.org/public/attachments/ef1db78e-e875-489b-8e21-c65d5d635201/download"
TITLE = "Decreto di revoca in autotutela avviso sportello psicologico"
EXPECTED = [["9001", "2025-07-25"]]

def main():
    crawler = Crawler(max_requests=4)
    result = {"id":"C03","role":"known_development_only","recognition":False,
              "expected_protocol_refs":EXPECTED,"catalog_gate":False,
              "originals_available":0,"originals_required":2,
              "holdout_read":False,"regional_scan":False,"training":False}
    try:
        p = crawler.get(URL)
        if p[0] != "pdf":
            raise RuntimeError("not pdf")
        sha = crawler.pdf_hashes.get(p[3])
        quality = crawler.pdf_quality.get(sha,[])
        if not sha or len(quality)!=1 or quality[0].get("flags"):
            raise RuntimeError("unresolved original")
        fact = cancellation_fact(TITLE,p[3],p[1])
        result.update(status="readable",sha256=sha,processed_pages=quality[0].get("processed_pages"),
                      actual_protocol_refs=fact.get("protocol_refs",[]) if fact else [],
                      actual_type=fact.get("type") if fact else None,
                      recognition=bool(fact and fact["type"]=="revoca" and fact["protocol_refs"]==EXPECTED))
    except Exception as exc:
        result["status"]=failure_category(exc)
    finally:
        result["requests"]=crawler.count
        crawler.session.close()
    print(json.dumps(result,indent=2))

if __name__ == "__main__":
    main()
