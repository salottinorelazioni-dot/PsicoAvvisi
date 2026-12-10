"""Conservative, bounded attachment discovery from explicitly published links."""
import re
from urllib.parse import urlsplit,unquote
from acquisition import public_attachment
from documents import looks_like_attachment
from dedup import attachment_names_principal

MAX_EXTRA=6
MAX_DEPTH=2
MAX_LINKS=12
DOWNLOAD=re.compile(r"\b(?:scarica(?:re)?|download|allegat[oi]|document[oi]|file|testo (?:integrale|originale|ufficiale)|consulta (?:il )?(?:bando|avviso)|visualizza (?:il )?(?:bando|avviso))\b",re.I)
AUX=re.compile(r"\b(?:graduatori\w*|verbale|nomina|domanda|modulo|istanza|privacy|informativa|curriculum|griglia|esit[oi]|rettifica|proroga)\b",re.I)
WRAPPER=re.compile(r"(?:^|[/_-])(?:download|allegat[oi]|attachment|document[oi]|file|viewfile|visualizza)(?:[/_.-]|$)",re.I)
LISTING=re.compile(r"\b(?:archivio|elenco|tutti i bandi|albo pretorio|amministrazione trasparente|pagina successiva|notizie recenti)\b",re.I)
def origin(url):
    p=urlsplit(url)
    return (p.scheme,p.hostname,p.port or (443 if p.scheme=="https" else 80))
def same_origin(a,b):
    try:
        return origin(a)==origin(b)
    except ValueError:
        return False

def legacy_links(links):
    return [(label,url) for label,url in links if public_attachment(url) or looks_like_attachment(label)
            or (re.search(r"\b(?:bando|avviso|allegato|documento)\b",label,re.I)
                and re.search(r"pdf|download|allegat",url,re.I))]

def scoped_links(content,base,canonical):
    """Use only the notice content, not menu, other notices, scripts or forms."""
    if content is None:
        return []
    found={}
    for tag in content.select("a[href], iframe[src], object[data], embed[src]"):
        if tag.find_parent(["nav","header","footer","aside","form"]):
            continue
        if any(set(p.get("class",[])) & {"related","related-posts","sidebar","menu","widget","breadcrumbs"} for p in tag.parents):
            continue
        href=tag.get("href") or tag.get("src") or tag.get("data")
        if not href:
            continue
        target=canonical(base,href)
        if not target or target==base or not same_origin(base,target):
            continue
        label=" ".join(filter(None,[tag.get_text(" ",strip=True),tag.get("title",""),tag.get("aria-label",""),tag.get("download","")]))
        name=unquote(urlsplit(target).path.rsplit("/",1)[-1]).replace("_"," ").replace("-"," ")
        explicit=bool(public_attachment(target) or looks_like_attachment(label) or tag.has_attr("download")
                      or tag.get("type","").lower()=="application/pdf")
        wrapper=bool(DOWNLOAD.search(label) and (WRAPPER.search(urlsplit(target).path) or attachment_names_principal(label)))
        if LISTING.search(label) or not (explicit or wrapper or (re.search(r"\b(?:scarica(?:re)?|download|testo (?:integrale|originale|ufficiale))\b",label,re.I) and tag.name=="a")):
            continue
        principal=bool(attachment_names_principal(label) or attachment_names_principal(name)) and not AUX.search(label+" "+name)
        auxiliary=bool(AUX.search(label+" "+name))
        rank=0 if principal else 2 if auxiliary else 1
        found.setdefault(target,(rank,label or name,target))
    return sorted(found.values(),key=lambda x:x[0])[:MAX_LINKS]

def recover(root,initial,lookup,fetch,*,available,max_extra=MAX_EXTRA):
    """Return original attachments reached via scoped public links.
    fetch must enforce robots, crawl delay and global request/size budgets.
    available reserves the existing per-source document slot before every new fetch.
    """
    seen={root}
    queue=[(url,0,False) for url in dict.fromkeys(initial)]
    # Only add newly discovered links after legacy candidates.
    queue.extend((url,0,True) for _,_,url in lookup(root))
    results=[]
    extra=0
    while queue:
        url,depth,additional=queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        if additional:
            if extra>=max_extra or not same_origin(root,url):
                continue
            extra+=1
        if not available(url):
            continue
        response=fetch(url)
        if not response:
            continue
        kind,body,_,final=response
        if kind in ("pdf","docx","zip"):
            results.append((url,response))
        elif kind=="html" and depth<MAX_DEPTH and same_origin(root,final):
            # Intermediate HTML is never merged into document evidence.
            for _,_,target in lookup(final):
                if target not in seen:
                    queue.append((target,depth+1,True))
    return results,extra
