"""Offline end-to-end benchmark with actual scanner and synthetic HTTP responses."""
import json
from unittest.mock import patch,Mock
from scanner import Crawler
from dedup import url_key

BASE="https://adaptive.example.it"
def url(path):return BASE+path
def link(path,label):return f'<a href="{path}">{label}</a>'
def page(*parts):return "<main>"+"".join(parts)+"</main>"
def fixtures():
    definitions=[
        ("SCHOOL","school",{"id":"school-demo","sector":"Scuole","name":"Scuola demo"},"Scuola viva"),
        ("HEALTH","health",{"id":"asl-demo","sector":"Sanità","name":"ASL demo"},"Borse di studio e ricerca"),
        ("UNIVERSITY","university",{"id":"uni-demo","sector":"Enti pubblici","name":"Università demo"},"Contratti di ricerca"),
        ("LOCAL","local",{"id":"comune-demo","sector":"Enti pubblici","name":"Comune demo"},"Selezioni pubbliche"),
        ("PORTAL","portal",{"id":"ordine-demo","sector":"Ordine professionale","name":"Ordine demo"},"Opportunità di lavoro"),
    ]
    for cid,profile,source,section in definitions:
        root=url("/listing")
        title1="Avviso pubblico selezione psicologo"
        title2="Avviso di selezione psicoterapeuta"
        neg="Graduatoria definitiva selezione psicologo"
        cases={
            root:page(link("/direct",title1),link("/section",section),link("/negative",neg)),
            url("/section"):page(link("/hidden",title2),link("/negative",neg)),
            url("/direct"):page("<h1>"+title1+"</h1>","Selezione professionista esterno psicologo. Presentare domanda entro il 20/01/2027."),
            url("/hidden"):page("<h1>"+title2+"</h1>","Selezione professionista esterno psicoterapeuta. Presentare domanda entro il 20/01/2027."),
            url("/negative"):page("<h1>"+neg+"</h1>","Graduatoria definitiva."),
        }
        yield {"id":cid,"profile":profile,"source":{**source,"province":"Napoli","url":root},
               "pages":cases,"expected":[url("/direct"),url("/hidden")],"negative":[url("/negative")]}

def run_case(case,adaptive):
    crawler=Crawler(max_requests=16,adaptive=adaptive)
    calls=[]
    def network(url,**kwargs):
        calls.append(url)
        body=case["pages"][url].encode()
        response=Mock()
        response.status_code=200;response.is_redirect=False
        response.headers={"Content-Type":"text/html"}
        response.iter_content.return_value=[body]
        response.__enter__=lambda self:self
        response.__exit__=lambda self,*args:None
        return response
    def reserve(url):
        crawler.count+=1
        return True
    try:
        with patch.object(crawler,"allowed",return_value=True),patch.object(crawler,"wait_for_host",side_effect=reserve),patch.object(crawler.session,"get",side_effect=network):
            rows,diag=crawler.scan(case["source"])
    finally:crawler.session.close()
    found={url_key(row["url"]) for row in rows}
    expected={url_key(x) for x in case["expected"]}
    negatives={url_key(x) for x in case["negative"]}
    return {"matched":len(found&expected),"negative":len(found&negatives),"unexpected":len(found-expected-negatives),"requests":len(calls),"pages":diag["pages"],"details":diag["details"],"status":diag["status"]}

def compare_case(case):
    return {"id":case["id"],"profile":case["profile"],"expected":len(case["expected"]),
            "baseline":run_case(case,False),"adaptive":run_case(case,True)}

def main():
    rows=[compare_case(case) for case in fixtures()]
    report={"role":"synthetic_development_only","cases":rows,
            "expected":sum(x["expected"] for x in rows),
            "baseline_found":sum(x["baseline"]["matched"] for x in rows),
            "adaptive_found":sum(x["adaptive"]["matched"] for x in rows),
            "baseline_requests":sum(x["baseline"]["requests"] for x in rows),
            "adaptive_requests":sum(x["adaptive"]["requests"] for x in rows),
            "holdout_read":False,"regional_scan":False}
    print(json.dumps(report,indent=2))
    assert all(r["baseline"]["matched"]==1 and r["adaptive"]["matched"]==2
               and not r["adaptive"]["negative"] and not r["adaptive"]["unexpected"] for r in rows)

if __name__=="__main__":main()
