"""C04: authentic development-only cancellation family, direct indexed originals.
The three documents are never persisted or printed. This probes the actual
document acquisition and catalogue transformation functions, not a regional scan.
"""
import json
import re
import smart_validator as sv
from copy import deepcopy
from scanner import Crawler
from smart_validator import cancellation_fact, match_verified_cancellations, protocol_identity, validate
from pib.smartvalidator_live import baseline
from evidence import apply_amendments
from dedup import deduplicate
from validity import set_status
from smart_discovery import failure_category

BASE = "https://www.icfalconescaudatorredelgreco.edu.it/wp-content/uploads/2025/01/"
DOCS = (
    ("original", BASE+"PSICOLOGIA-SCOLASTICA-documento-completo.pdf", ["157","2025-01-10"], 13),
    ("act", BASE+"AVVISO-ANNULLAMENTO.pdf", ["427","2025-01-20"], 1),
    ("replacement", BASE+"PSICOLOGIA-SCOLASTICA.pdf", ["478","2025-01-21"], 13),
)
TITLE = "Avviso pubblico individuazione professionista psicologo"
ACT_TITLE = "Annullamento avviso pubblico individuazione psicologo"
SOURCE = "dev-falcone-scauda"
TODAY = "2026-12-10"
# Freeze byte identity to the initial authenticated download before scoring.
INITIAL_SHA = {"original":"8915967dd22c4d01d7a47c2b28d24c0b1519eccb27afbb77022d8330aa014b9a",
               "act":"5b8728436e6b75a7189a8d9f8a43f85e5e309c4d1a1f2f745fbda4abe84c7aea",
               "replacement":"98522b0c13bd0199ff15c645565374620a97f187456a827176b3922a5dea62a4"}

def run():
    report = {"id":"C04","role":"known_development_only","recognition":False,
              "catalog_gate":False,"documents":{},"catalog":[],
              "expected_protocol_refs":[DOCS[0][2]],"holdout_read":False,
              "regional_scan":False,"training":False,
              "scope":"direct crawler acquisition, field extraction, amendment, dedup and status; not listing scan"}
    crawler = Crawler(max_requests=8)
    loaded = {}
    try:
        for label,url,identity,pages in DOCS:
            item = {"expected_identity":identity,"expected_pages":pages}
            report["documents"][label] = item
            try:
                obj = crawler.get(url)
                if obj[0] != "pdf":
                    raise RuntimeError("not pdf")
                final,body = obj[3],obj[1]
                sha = crawler.pdf_hashes.get(final)
                quality = crawler.pdf_quality.get(sha,[])
                if not sha or len(quality)!=1:
                    raise RuntimeError("missing quality")
                q = quality[0]
                item.update(sha256=sha,processed_pages=q.get("processed_pages"),
                            flags=q.get("flags",[]),actual_identity=list(protocol_identity(body) or []))
                item["identity_matches"] = item["actual_identity"]==identity
                item["same_bytes"] = sha == INITIAL_SHA[label]
                item["status"] = "readable" if item["same_bytes"] and not item["flags"] and item["processed_pages"]==pages else "unresolved"
                if item["status"]=="readable":
                    loaded[label]=(final,body,sha,q)
            except Exception as exc:
                item["status"]=failure_category(exc)
        if "act" in loaded:
            u,b,_,_=loaded["act"]
            # Metadata-only diagnostics: no document text or personal data in logs.
            t=sv.clean(b)
            heads=list(re.finditer(r"(?im)^\s*(?:DISPONE|DECRETA|DETERMINA)\s*[:.]?\s*$",b))
            ops=list(sv.OPERATIVE.finditer(t))
            if heads:
                pre=sv.clean(b[:heads[-1].start()]); region=sv.clean(b[heads[-1].end():])[:2000]
            elif ops:
                pre=t[:ops[-1].start()]; region=t[ops[-1].end():][:2000].lstrip()
            else:
                pre="";region=""
            report["diagnostics"]={
                "title":bool(sv.CANCEL_TITLE.search(ACT_TITLE+" "+t[:1800])),
                "partial":bool(sv.PARTIAL_CHANGE.search(ACT_TITLE+" "+t)),
                "headings":len(heads),"operative_tokens":len(ops),
                "legacy_clauses":len(list(sv.CANCEL_CLAUSE.finditer(region))),
                "direct_clauses":len(list(sv.DIRECT_CANCEL_CLAUSE.finditer(region))),
                "qualified_target":bool(sv.QUALIFIED_CANCEL.search(region)),
                "qualified_publications":len(list(sv.QUALIFIED_PUBLICATION.finditer(pre))),
                "qualified_refs_in_preamble":len(list(re.finditer(sv.QUALIFIED_REF,pre,re.I))),
                "qualified_refs_in_region":len(list(re.finditer(sv.QUALIFIED_REF,region,re.I))),
                "target_prefix":bool(re.search(r"^\d{1,2}[.)]\s*l[’']?\s*annullamento",region,re.I)),
                "nominal_clause":bool(re.search(r"\bannullamento\b",region,re.I)),
                "recital_date_present":bool(re.search(sv.DATE,pre,re.I)),
                "qualified_fact":bool(sv.qualified_cancellation(pre,region,u))
            }
            fact=cancellation_fact(ACT_TITLE,u,b)
            report["actual_type"]=fact.get("type") if fact else None
            report["actual_protocol_refs"]=fact.get("protocol_refs",[]) if fact else []
            report["recognition"]=bool(fact and fact["type"]=="annullamento")
        if len(loaded)==3:
            u,b,_,_=loaded["act"]
            rows=[]
            originals=[]
            for label in ("original","replacement"):
                final,body,sha,q=loaded[label]
                row=baseline(final,body,TITLE)
                row.update(id=label,source_id=SOURCE,last_seen=TODAY,first_seen=TODAY,
                           primary_hashes=[sha],documents=[final])
                validate(row,[(final,body)],original=final,
                         views=crawler.pdf_alternatives.get(sha,[[]])[0],report=q)
                identity=protocol_identity(body)
                if identity:row["smart_protocol_identity"]=list(identity)
                originals.append((final,body))
                rows.append(row)
            updates=match_verified_cancellations([(ACT_TITLE,u,b)],originals)
            report["matched_updates"]=len(updates)
            before=deepcopy(rows)
            apply_amendments(rows,[{"id":SOURCE,"amendments":updates}])
            rows=deduplicate(rows)
            for row in rows:
                set_status(row,TODAY,TODAY)
                report["catalog"].append({"id":row["id"],"status":row["status"],
                                          "deadline":row.get("deadline"),
                                          "has_amendment":bool(row.get("replaced_by"))})
            for row in before:
                set_status(row,TODAY,TODAY)
            result={x["id"]:x for x in report["catalog"]}
            previous={x["id"]:x for x in before}
            report["catalog_gate"]=bool(report["recognition"] and
                report["actual_protocol_refs"]==report["expected_protocol_refs"] and
                all(x.get("identity_matches") for x in report["documents"].values()) and
                len(updates)==1 and set(result)=={"original","replacement"} and
                result["original"]["status"]=="annullato" and
                result["replacement"]["status"]==previous["replacement"]["status"] and
                not result["replacement"]["has_amendment"] and
                result["replacement"]["deadline"]==previous["replacement"].get("deadline") and
                result["replacement"]["deadline"]=="2025-01-28" and
                result["original"]["deadline"]=="2025-01-14")
    except Exception as exc:
        report["pipeline_error"]=type(exc).__name__
    finally:
        report["requests"]=crawler.count
        crawler.session.close()
    return report

if __name__=="__main__":
    print(json.dumps(run(),indent=2))
