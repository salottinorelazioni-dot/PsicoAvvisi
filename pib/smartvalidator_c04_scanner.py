"""C04 scanner-level development probe. Use real published listing and detail
pages; restrict HTTP scope to the three known development documents.
Never write an actual catalogue or emit extracted text.
"""
import json
from scanner import Crawler
from evidence import apply_amendments
from dedup import deduplicate, url_key
from validity import set_status
from smart_discovery import failure_category
from pib.smartvalidator_catalog_c04 import DOCS, INITIAL_SHA

HOST="https://www.icfalconescaudatorredelgreco.edu.it"
ROOT=HOST+"/amministrazione-trasparente/bandi-di-gara-e-contratti/"
PAGE2=ROOT+"page/2/"
DETAIL={
    "original":HOST+"/documento/servizio-di-psicologia-scolastica-a-s-2024-25/",
    "act":HOST+"/documento/annullamento-avviso-pubblico-individuazione-psicologo-servizio-psicologia-scolastica-a-s-2024-25/",
    "replacement":HOST+"/documento/psicologia-scolastica-emozioni-in-ascolto/",
}
ALIAS=HOST+"/documento/avviso-pubblico-psicologia-scolastica/"
ORIGINAL_ALIAS=HOST+"/wp-content/uploads/2025/01/Avviso-pubblico-psicologia-scolastica.pdf"
SRC={"id":"dev-c04-scanner","name":"IC Falcone Scauda","sector":"Scuole",
     "province":"Napoli","url":ROOT,"alternate_start_urls":[PAGE2]}
ALLOWED={url_key(x) for x in (ROOT,PAGE2,*DETAIL.values(),ALIAS,ORIGINAL_ALIAS,*(d[1] for d in DOCS))}
TODAY="2026-12-10"

class ScopedCrawler(Crawler):
    def __init__(self):
        super().__init__(max_requests=18)
        self.blocked=set()
        self.success=set()
        self.failures={}
    def get(self,url,*args,**kwargs):
        if url_key(url) not in ALLOWED:
            self.blocked.add(url_key(url))
            raise RuntimeError("benchmark_scope")
        try:
            item=super().get(url,*args,**kwargs)
            self.success.update((url_key(url),url_key(item[3])))
            return item
        except Exception as exc:
            self.failures[url_key(url)]=failure_category(exc)
            raise

def main():
    c=ScopedCrawler()
    report={"role":"authentic_c04_scoped_scanner_development_only","gate":False,
            "holdout_read":False,"regional_scan":False,"training":False}
    try:
        rows,diag=c.scan(SRC)
        for row in rows:
            row.update(last_seen=TODAY,first_seen=TODAY)
        apply_amendments(rows,[diag])
        result=deduplicate(rows)
        for row in result:
            set_status(row,TODAY,TODAY)
        ids={"original":["157","2025-01-10"],"replacement":["478","2025-01-21"]}
        matched={}
        for label,ident in ids.items():
            items=[r for r in result if r.get("smart_protocol_identity")==ident]
            matched[label]=[{"status":r["status"],"deadline":r.get("deadline"),
                             "amended":bool(r.get("replaced_by")),
                             "known_original_bytes":INITIAL_SHA[label] in r.get("primary_hashes",[])}
                            for r in items]
        report.update(listing_pages=sum(url_key(u) in c.success for u in (ROOT,PAGE2)),
                      detail_pages={k:url_key(u) in c.success for k,u in DETAIL.items()},
                      known_pdf_bytes={k:INITIAL_SHA[k] in c.pdf_hashes.values() for k in DETAIL},
                      scanner_status=diag["status"],matched=matched,
                      verified_cancellations=diag.get("acquisition",{}).get("verified_cancellations",0),
                      total_catalogue_rows=len(result),scope_blocked=len(c.blocked),
                      failure_categories=sorted(c.failures.values()))
        a,b=matched["original"],matched["replacement"]
        report["gate"]=bool(report["listing_pages"]==2 and all(report["known_pdf_bytes"].values())
                            and report["verified_cancellations"]>=1 and len(a)==len(b)==1
                            and a[0]["status"]=="annullato" and a[0]["amended"]
                            and a[0]["deadline"]=="2025-01-14"
                            and b[0]["status"]=="scaduto" and not b[0]["amended"]
                            and b[0]["deadline"]=="2025-01-28")
    except Exception as exc:
        report["error_type"]=type(exc).__name__
    finally:
        report["requests"]=c.count
        c.session.close()
    print(json.dumps(report,indent=2))
if __name__=="__main__":
    main()
