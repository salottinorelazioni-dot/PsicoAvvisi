"""Phase 9: use actual published archive, bounded live robots checks, native parser A/B.
No holdout, training, regional scan, catalogue write or Pages deployment.
"""
import argparse
from collections import Counter,defaultdict
import importlib.util
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
from acquisition import school_listing
from scanner import Crawler,UA,rejected
from robots_cache import RobotsCache
from enrich_compensation import pending_groups
from publish_guard import static_only

ORIGINS=("https://www.portaleargo.it","https://web.spaggiari.eu","https://nuvola.madisoft.it")

def baseline_archive(path):
    data=json.loads(path.read_text())
    groups=defaultdict(set)
    status=Counter()
    for source in data["sources"]:
        status[source["status"]]+=1
        for err in source.get("errors",[]):
            u=urlsplit(err.get("url",""))
            if u.scheme in ("https","http") and u.hostname and err.get("error","").startswith("robots.txt"):
                groups[u.scheme+"://"+u.netloc].add(source["id"])
    eligible={"notices":[r for r in data["notices"] if not rejected(r["title"])]}
    backfill=pending_groups(eligible)
    return data,{"version":data["version"],"last_scan":data["last_scan"],"requests":data["requests"],
        "elapsed_seconds":data["regional_elapsed_seconds"],"sources":len(data["sources"]),
        "notices":len(data["notices"]),"status":dict(status),
        "repeated_robots_refusals":[{"origin":o,"sources":len(ids)} for o,ids in sorted(groups.items(),key=lambda kv:-len(kv[1]))[:10] if len(ids)>1],
        "normal_push_backfill_candidates":sum(map(len,backfill.values())),
        "static_push_backfill_candidates":0,
        "static_guard":static_only(["site/style.css","site/index.html"]),
        "mixed_push_guard":static_only(["site/style.css","scanner.py"])}

def native_parser(baseline):
    spec=importlib.util.spec_from_file_location("phase9_original_acquisition",baseline)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    base="https://web.spaggiari.eu/sdg2/AlboOnline/DEMO"
    # Synthetic large table exercises the same parser as the real portal.
    rows=''.join(f'<tr><td>{i}</td><td>Avviso selezione psicologo {i}</td><td><a href="/detail/{i}">Dettaglio</a><a href="/file/{i}.pdf">Allegato</a></td></tr>' for i in range(500))
    html='<table><thead><tr><th>Numero</th><th>Oggetto</th><th>Documenti</th></tr></thead><tbody>'+rows+'</tbody></table><a rel="next" href="?page=2">Successiva</a>'
    soup=BeautifulSoup(html,"html.parser")
    times={"baseline":[],"optimized":[]}
    outputs={}
    for _ in range(3):
        for k,fn in (("baseline",module.school_listing),("optimized",school_listing)):
            t=perf_counter(); outputs[k]=fn(soup,base); times[k].append(perf_counter()-t)
    return {"fixture_rows":500,"links":len(outputs["optimized"][0]),
            "identical":outputs["baseline"]==outputs["optimized"],
            "seconds":{k:round(median(v),6) for k,v in times.items()},
            "all_seconds":{k:[round(t,6) for t in v] for k,v in times.items()}}

def live_robots(data):
    cases=[]
    for origin in ORIGINS:
        seen=set()
        for src in data["sources"]:
            for item in src.get("errors",[]):
                url=item.get("url","")
                if url.startswith(origin+"/") and src["id"] not in seen:
                    seen.add(src["id"]);cases.append((origin,url));break
            if len(seen)==2:break
    results={}
    for name in ("baseline","optimized"):
        shared=RobotsCache() if name=="optimized" else None
        rows=[]
        start=perf_counter()
        for origin,url in cases:
            c=Crawler(10,robots_cache=shared)
            try:
                allowed=c.allowed(url)
                rows.append({"origin":origin,"allowed":allowed,
                             "error":c.robots_errors.get(origin,""),
                             "crawl_delay":c.robots[origin].crawl_delay(UA),
                             "requests":c.robots_http_requests,"avoided":c.robots_avoided_requests})
            finally:c.session.close()
        results[name]={"requests":sum(x["requests"] for x in rows),"avoided":sum(x["avoided"] for x in rows),
                       "seconds":round(perf_counter()-start,3),"rows":rows}
    # A live change/refusal is never normalized away for the gate.
    signatures=lambda r:[(x["origin"],x["allowed"],x["error"],x["crawl_delay"]) for x in r["rows"]]
    return {**results,"targets":len(cases),"same_policies":signatures(results["baseline"])==signatures(results["optimized"]),
            "page_downloads":0,"regional_scan":False}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--baseline-acquisition",required=True,type=Path)
    p.add_argument("--live",action="store_true")
    a=p.parse_args()
    data,archive=baseline_archive(a.archive)
    parser=native_parser(a.baseline_acquisition)
    live=live_robots(data) if a.live else None
    gate=(archive["static_guard"] and not archive["mixed_push_guard"] and parser["identical"]
          and parser["links"]==501 and parser["seconds"]["optimized"]<parser["seconds"]["baseline"]
          and bool(live and live["targets"]==6 and live["same_policies"] and live["optimized"]["requests"]<live["baseline"]["requests"]))
    report={"role":"phase9_resource_development","archive":archive,"parser":parser,"live_robots":live,
            "technical_gate":gate,"full_regional_ab":False,"holdout_read":False,"catalog_written":False,
            "limitations":["Archive is measured prior regional scan, not a new scan.",
              "Live check only robots policies for six existing portal references; no opportunity pages acquired.",
              "Large-table parser benchmark uses synthetic HTML, identical input and native parser.",
              "Cache may postpone rechecking an explicit temporary refusal by up to 30 seconds; no persistent denial.",
              "Decoded payload bytes are not billing or wire bytes; no extrapolated regional savings."]}
    print(json.dumps(report,indent=2,ensure_ascii=False))
    if not gate:raise SystemExit(1)
if __name__=="__main__":main()
