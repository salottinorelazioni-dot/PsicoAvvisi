"""Root-only markup reconnaissance: no attachment downloads, no holdout, no script execution."""
import json,re
from pathlib import Path
from urllib.parse import urlsplit,parse_qsl
from bs4 import BeautifulSoup
from scanner import Crawler,canonical
from smart_discovery import failure_category,access_challenge,scoped_links,document_base,legacy_links
from acquisition import public_links

REGISTER=Path(__file__).with_name("smartdiscovery-probe-05.json")
LABEL=re.compile(r"scarica|download|visualizza|bando|avviso|allegato|\.pdf|\.docx",re.I)
SAFE_QUERY={"wpdmdl","file","id","attachment_id","download","concorso_id"}
def safe_pointer(base,value):
    if not isinstance(value,str) or not value.strip() or value.startswith(("#","javascript:","data:")):
        return None
    target=canonical(base,value)
    if not target:return None
    p=urlsplit(target)
    if any(k.lower() not in SAFE_QUERY for k,v in parse_qsl(p.query,keep_blank_values=True)):
        return {"host":p.hostname,"path":p.path,"query_redacted":True}
    return target
def inspect(case):
    crawler=Crawler(max_requests=8)
    url=case["page"]
    try:
        # Same robot and crawl-delay checks as actual crawler. No redirects here.
        if not crawler.allowed(url):
            return {"id":case["id"],"status":"robots_denied_or_unavailable","requests":crawler.count}
        if crawler.count>=crawler.max_requests or not crawler.wait_for_host(url):
            return {"id":case["id"],"status":"budget","requests":crawler.count}
        with crawler.session.get(url,timeout=(8,15),stream=True,allow_redirects=False) as response:
            if response.is_redirect:
                return {"id":case["id"],"status":"redirect","target":safe_pointer(url,response.headers.get("Location","")),"requests":crawler.count}
            response.raise_for_status()
            raw=bytearray()
            for chunk in response.iter_content(65536):
                raw.extend(chunk)
                if len(raw)>2_000_000:raise RuntimeError("size limit")
        soup=BeautifulSoup(bytes(raw),"html.parser")
        if access_challenge(soup):return {"id":case["id"],"status":"access_challenge","requests":crawler.count}
        content=soup.select_one("article, main, [role=main], #content, .entry-content")
        region=content or soup
        rows=[]
        for tag in region.select("a,button,iframe,embed,object,[data-url],[data-href],[data-downloadurl],[data-file],[data-pdf-url],[data-src]"):
            if tag.find_parent(["nav","header","footer","aside","form"]):continue
            label=" ".join(filter(None,[tag.get_text(" ",strip=True),tag.get("title",""),tag.get("aria-label","")]))[:160]
            if not LABEL.search(label) and tag.name not in ("iframe","embed","object") and not any(tag.has_attr(a) for a in ("data-downloadurl","data-file","data-pdf-url")):continue
            pointers={}
            for key in ("href","src","data","data-url","data-href","data-downloadurl","data-file","data-pdf-url","data-src"):
                if tag.has_attr(key):
                    p=safe_pointer(url,tag.get(key))
                    if p:pointers[key]=p
            if pointers or tag.name=="button" or tag.get("href")=="#":
                # Never emit inline script, token, personal content or arbitrary attributes.
                rows.append({"tag":tag.name,"label":label,"classes":[c for c in tag.get("class",[]) if re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",c)][:8],"pointers":pointers,"has_onclick":tag.has_attr("onclick")})
            if len(rows)>=24:break
        return {"id":case["id"],"status":"html","requests":crawler.count,"content_scope":bool(content),"candidates":rows,
                "legacy_count":len(legacy_links(list(public_links(soup,url)))),
                "scoped_count":len(scoped_links(content,url,canonical,resolution_base=document_base(soup,url,canonical)))}
    except Exception as exc:
        return {"id":case["id"],"status":failure_category(exc),"requests":crawler.count}
    finally:crawler.session.close()
def main():
    register=json.loads(REGISTER.read_text())
    assert register["role"]=="development_only" and len(register["cases"])<=4
    rows=[inspect(case) for case in register["cases"]]
    print(json.dumps({"role":"development_root_only","cases":rows,"requests":sum(r["requests"] for r in rows),"attachment_downloads":0},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
