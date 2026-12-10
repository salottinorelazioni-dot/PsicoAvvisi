"""Native SmartValidator deadline probe, new development-only families.
Gold was checked against official rendered PDF pages before execution.
The candidate dates never enter acquisition, extraction or validation.
Do not publish PDF bytes or extracted evidence. No holdout or regional scan.
"""
import json
from copy import deepcopy
from scanner import Crawler
from pib.smartvalidator_live import baseline
from smart_validator import validate
from validity import deadline_candidates,application_time
from smart_discovery import failure_category

CASES=[
    {"id":"D03","family":"Carducci Bari 2026 psychologist selection",
     "url":"https://carduccibari.edu.it/scuola/wp-content/uploads/2026/03/Avviso-pubblico-di-selezione-incarico-di-psicologo-2025-26-ALLEGATI.pdf",
     "title":"Avviso pubblico di selezione incarico psicologo","pages":14,"page":5,"date":"2026-03-31","time":"12:00"},
    {"id":"D04","family":"Siotto Pintor Cagliari PROGRESSI AIUTIAMOCI 2024",
     "url":"https://www.liceosiotto.edu.it/wp-content/uploads/2024/04/sigillo_Avviso-Psicologo-PROGRESSI-Linea-AIUTIAMOCI-A.S.-23-24-signed-1.pdf",
     "title":"Avviso selezione due psicologi","pages":10,"page":8,"date":"2024-04-27","time":"23:59"},
    {"id":"D05","family":"Ferraris Ragusa BeTheFuture Agenda Sud 2026",
     "url":"https://amministrazionetrasparente.org/public/attachments/c04c20f5-9631-4756-ac21-8ae13120b233/download",
     "title":"Avviso integrato esperti mentoring","pages":9,"page":3,"date":"2026-03-02","time":"18:00"},
]

def probe(case):
    crawler=Crawler(max_requests=4)
    row={"id":case["id"],"family":case["family"],"expected":{"date":case["date"],"time":case["time"],"page":case["page"],"pages":case["pages"]},
         "status":"unread","exclusive_recovery":False}
    try:
        obj=crawler.get(case["url"])
        if obj[0]!="pdf":raise RuntimeError("not pdf")
        url,body=obj[3],obj[1]
        sha=crawler.pdf_hashes.get(url)
        quality=crawler.pdf_quality.get(sha,[])
        groups=crawler.pdf_alternatives.get(sha,[])
        if not sha or len(quality)!=1 or len(groups)!=1:
            raise RuntimeError("unresolved views")
        report,views=quality[0],groups[0]
        old=baseline(url,body,case["title"])
        new=deepcopy(old)
        validate(new,[(url,body)],original=url,views=views,report=report)
        recover=new.get("smart_validation",{}).get("deadline_recovered",{})
        primary_dates=deadline_candidates(body)
        fields=[]
        for v in views:
            candidates=deadline_candidates(v["text"])
            for d,e in candidates.items():
                fields.append({"page":v["page"],"engine":v["engine"],"date":d,"time":application_time(e)})
        row.update(status="readable",sha256=sha,processed_pages=report.get("processed_pages"),
                   flags=report.get("flags",[]),primary_candidates=sorted(primary_dates),
                   primary_deadline=old.get("deadline"),primary_time=old.get("notice_details",{}).get("deadline_time"),
                   final_deadline=new.get("deadline"),final_time=new.get("notice_details",{}).get("deadline_time"),
                   recovery_page=recover.get("page"),recovery_engines=recover.get("engines",[]),
                   alternate_candidates=fields,review_required=bool(new.get("smart_validation",{}).get("deadline_review_required")))
        matching={v["engine"] for v in fields if v["date"]==case["date"] and v["time"]==case["time"] and v["page"]==case["page"]}
        row["exclusive_recovery"]=bool(not primary_dates and not old.get("deadline") and not old.get("deadline_conflicts")
           and not row["flags"] and row["processed_pages"]==case["pages"] and new.get("deadline")==case["date"]
           and row["final_time"]==case["time"] and recover.get("page")==case["page"]
           and len(matching.intersection(recover.get("engines",[])))>=2 and not row["review_required"])
    except Exception as exc:
        row["status"]=failure_category(exc)
    finally:
        row["requests"]=crawler.count
        crawler.session.close()
    return row

def main():
    rows=[probe(c) for c in CASES]
    out={"role":"authentic_deadline_development_only","cases":rows,
         "exclusive_recoveries":sum(r["exclusive_recovery"] for r in rows),
         "readable":sum(r["status"]=="readable" for r in rows),
         "requests":sum(r["requests"] for r in rows),"holdout_read":False,"training":False,"regional_scan":False}
    out["gate"]=out["exclusive_recoveries"]>0
    print(json.dumps(out,indent=2))
if __name__=="__main__":
    main()
