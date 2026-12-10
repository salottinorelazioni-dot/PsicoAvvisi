"""Two authentic bilingual development-only cases; no forced primary selection."""
import json
from copy import deepcopy
from scanner import Crawler
from pib.smartvalidator_live import baseline
from smart_validator import validate
from validity import deadline_candidates,application_time
from smart_discovery import failure_category


CASES=[
    {"id":"D06","family":"APSP Fondazione San Nicolo Merano 2024 bilingual psychologist competition",
     "url":"https://www.vds-suedtirol.it/sites/vds-suedtirol.it/files/job-documents/psicologo_bando_concorso.pdf",
     "title":"Concorso pubblico psicologo con abilitazione alla psicoterapia",
     "pages":17,"deadline_pages":[1,5],"sha256":"135611b7eb70c7ef5f15dcc6ad8773173c8e5b0328af558b641cd93f0548859d","date":"2024-05-24","time":"12:00"},
    {"id":"D07","family":"ASSB Bolzano decree 61 of 2022 two psychologists competition",
     "url":"https://www.aziendasociale.bz.it/system/web/getDocument.ashx?cts=1644835897&fileid=1248843",
     "title":"Concorso pubblico due posti psicologo",
     "pages":16,"deadline_pages":[1,6],"sha256":"1c529d3126c2db6553645a8a11907d85a7e5df28eddb93aba46f8ac37321117a","date":"2022-03-18","time":None},
]

# Gold pages 1 and 5 for D06 were both visually verified before the first result.
# The earlier probe expected p1 only; do not constrain the actual recovery location.
def probe(case):
    expected_pages=case["deadline_pages"]
    crawler=Crawler(max_requests=4)
    row={"id":case["id"],"family":case["family"],"expected":{"date":case["date"],"time":case["time"],"deadline_pages":expected_pages,"pages":case["pages"],"sha256":case["sha256"]},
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
                   primary_deadline=old.get("deadline"),primary_conflicts=bool(old.get("deadline_conflicts")),primary_time=old.get("notice_details",{}).get("deadline_time"),
                   final_deadline=new.get("deadline"),final_time=new.get("notice_details",{}).get("deadline_time"),
                   recovery_page=recover.get("page"),recovery_engines=recover.get("engines",[]),
                   alternate_candidates=fields,review_required=bool(new.get("smart_validation",{}).get("deadline_review_required")))
        matching={v["engine"] for v in fields if v["date"]==case["date"] and v["time"]==case["time"] and v["page"]==recover.get("page")}
        row["exclusive_recovery"]=bool(not primary_dates and not old.get("deadline") and not old.get("deadline_conflicts")
           and not row["flags"] and sha==case["sha256"] and row["processed_pages"]==case["pages"] and new.get("deadline")==case["date"]
           and row["final_time"]==case["time"] and recover.get("page") in expected_pages
           and len(matching.intersection(recover.get("engines",[])))>=2 and not row["review_required"])
    except Exception as exc:
        row["status"]=failure_category(exc)
    finally:
        row["requests"]=crawler.count
        crawler.session.close()
    return row

def main():
    rows=[probe(c) for c in CASES]
    out={"role":"authentic_bilingual_development_only","cases":rows,
         "exclusive_recoveries":sum(bool(r["exclusive_recovery"]) for r in rows),
         "explicit_time_exclusive_recoveries":sum(bool(r["exclusive_recovery"] and r.get("final_time")) for r in rows),
         "readable":sum(r["status"]=="readable" for r in rows),"requests":sum(r["requests"] for r in rows),
         "holdout_read":False,"training":False,"regional_scan":False}
    out["gate"]=out["explicit_time_exclusive_recoveries"]>0
    print(json.dumps(out,indent=2))
    if not out["gate"]:
        raise SystemExit("Authentic explicit-time exclusive recovery gate not satisfied")
if __name__=="__main__":
    main()
