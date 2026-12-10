"""Two authentic bilingual development-only cases; no forced primary selection."""
import json
from pib.smartvalidator_alternative_deadline_live import probe

CASES=[
    {"id":"D06","family":"APSP Fondazione San Nicolo Merano 2024 bilingual psychologist competition",
     "url":"https://www.vds-suedtirol.it/sites/vds-suedtirol.it/files/job-documents/psicologo_bando_concorso.pdf",
     "title":"Concorso pubblico psicologo con abilitazione alla psicoterapia",
     "pages":17,"page":1,"date":"2024-05-24","time":"12:00"},
    {"id":"D07","family":"ASSB Bolzano decree 61 of 2022 two psychologists competition",
     "url":"https://www.aziendasociale.bz.it/system/web/getDocument.ashx?cts=1644835897&fileid=1248843",
     "title":"Concorso pubblico due posti psicologo",
     "pages":16,"page":1,"date":"2022-03-18","time":None},
]

def main():
    rows=[probe(c) for c in CASES]
    out={"role":"authentic_bilingual_development_only","cases":rows,
         "exclusive_recoveries":sum(bool(r["exclusive_recovery"]) for r in rows),
         "explicit_time_exclusive_recoveries":sum(bool(r["exclusive_recovery"] and r.get("final_time")) for r in rows),
         "readable":sum(r["status"]=="readable" for r in rows),"requests":sum(r["requests"] for r in rows),
         "holdout_read":False,"training":False,"regional_scan":False}
    out["gate"]=out["explicit_time_exclusive_recoveries"]>0
    print(json.dumps(out,indent=2))
if __name__=="__main__":
    main()
