"""Conservative, bounded attachment discovery from explicitly published links."""
import re
from urllib.parse import urlsplit,unquote,parse_qsl
from acquisition import public_attachment
from documents import looks_like_attachment
import requests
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

def failure_category(exc):
    """Stable diagnostic codes only; never expose response bodies, headers or query values."""
    msg=str(exc).lower()
    if "robots.txt" in msg:
        return "robots_unavailable" if any(x in msg for x in ("http","timeout","connection","redirect")) else "robots_denied"
    if isinstance(exc,requests.exceptions.HTTPError):
        response=exc.response
        status=response.status_code if response is not None else None
        return "http_"+str(status) if status is not None else "http_error"
    if isinstance(exc,requests.exceptions.Timeout):
        return "timeout"
    if isinstance(exc,requests.exceptions.ConnectionError):
        return "connection_error"
    if "crawl-delay" in msg or "limite richieste" in msg:
        return "budget"
    if "non leggibile" in msg or "senza testo" in msg:
        return "unreadable_document"
    if "oltre" in msg and ("mb" in msg or "limite" in msg):
        return "size_limit"
    if "access challenge" in msg:
        return "access_challenge"
    if "redirect" in msg:
        return "redirect_error"
    return "unavailable"

def access_challenge(soup):
    """Explicit challenge page only; no retry or challenge solving."""
    title=soup.title.get_text(" ",strip=True).lower() if soup.title else ""
    return (title.startswith("just a moment") or title.startswith("one moment, please")
            or bool(soup.select_one("#challenge-form, #cf-challenge-running, #challenge-running")))

FILE_META=re.compile(r"\b(?:pdf|docx?|zip|p7m)\s*(?:[-·–]|[,;])?\s*\d+(?:[.,]\d+)?\s*(?:kb|mb|kib|mib|bytes?)\b",re.I)

def contextual_file(tag):
    # File type/size beside a single download card link, as in institutional
    # CMS document cards. Never infer a URL from a label or use a whole list.
    for parent in list(tag.parents)[:3]:
        if parent.name not in ("div","li","p","td","span"):
            break
        if len(parent.select("a[href],iframe[src],object[data],embed[src]"))!=1:
            break
        text=parent.get_text(" ",strip=True)
        if len(text)<=350 and FILE_META.search(text):
            return True
    return False

def document_base(soup,base,canonical):
    """Honor the first published HTML base only if it stays on the same origin."""
    tag=soup.select_one("head base[href]")
    if not tag:
        return base
    target=canonical(base,tag["href"])
    return target if target and same_origin(base,target) else base

def published_download_button(tag,base,canonical):
    """Literal public WP Download Manager URL. Never submit forms, execute JS,
    manufacture parameters, remove a lock, or use credentials."""
    if tag.name not in ("a","button") or "wpdm-download-link" not in tag.get("class",[]):
        return None
    if not DOWNLOAD.search(tag.get_text(" ",strip=True)+" "+tag.get("aria-label","")+" "+tag.get("title","")):
        return None
    if tag.has_attr("disabled") or tag.get("aria-disabled")=="true" or tag.find_parent("form"):
        return None
    for node in [tag,*list(tag.parents)[:3]]:
        if any("lock" in x.lower() or "password" in x.lower() for x in node.get("class",[])):
            return None
        if any(node.has_attr(key) for key in ("data-lock","data-password","data-token","data-nonce","data-captcha")):
            return None
        if node.select_one("input[type=password], .wpdm-lock, .wpdm-password, .g-recaptcha"):
            return None
    raw=tag.get("data-downloadurl","")
    target=canonical(base,raw) if raw else None
    if not target or target==base or not same_origin(base,target):
        return None
    p=urlsplit(target)
    query=parse_qsl(p.query,keep_blank_values=True)
    ids=[v for k,v in query if k=="wpdmdl"]
    if len(ids)!=1 or not ids[0].isdecimal():
        return None
    if any(k not in {"wpdmdl","refresh","ind","filename"} for k,v in query):
        return None
    return target

def viewer_original(target,base,canonical):
    """Read only the explicit file parameter of a same-origin PDF.js viewer."""
    p=urlsplit(target)
    if not same_origin(target,base) or not re.search(r"/(?:pdfjs|pdf\.js)/(?:web/)?viewer\.html$",p.path,re.I):
        return None
    pairs=parse_qsl(p.query,keep_blank_values=True)
    values=[v for k,v in pairs if k=="file"]
    if len(values)!=1 or len(pairs)!=1:
        return None
    original=canonical(target,values[0])
    if not original or not same_origin(base,original) or not public_attachment(original):
        return None
    return original

def scoped_links(content,base,canonical,*,resolution_base=None):
    """Use only the notice content, not menu, other notices, scripts or forms."""
    if content is None:
        return []
    found={}
    for tag in content.select("a[href], iframe[src], object[data], embed[src], a[data-downloadurl], button[data-downloadurl]"):
        if tag.find_parent(["nav","header","footer","aside","form"]):
            continue
        if any(set(p.get("class",[])) & {"related","related-posts","sidebar","menu","widget","breadcrumbs"} for p in tag.parents):
            continue
        button=published_download_button(tag,resolution_base or base,canonical)
        href=tag.get("href") or tag.get("src") or tag.get("data")
        if not href and not button:
            continue
        target=button or canonical(resolution_base or base,href)
        if target and re.search(r"/(?:pdfjs|pdf\.js)/(?:web/)?viewer\.html$",urlsplit(target).path,re.I):
            target=viewer_original(target,base,canonical)
            if not target:
                continue
        if not target or target==base or not same_origin(base,target):
            continue
        label=" ".join(filter(None,[tag.get_text(" ",strip=True),tag.get("title",""),tag.get("aria-label",""),tag.get("download","")]))
        name=unquote(urlsplit(target).path.rsplit("/",1)[-1]).replace("_"," ").replace("-"," ")
        explicit=bool(button or public_attachment(target) or looks_like_attachment(label) or tag.has_attr("download")
                      or tag.get("type","").lower()=="application/pdf" or contextual_file(tag))
        wrapper=bool(DOWNLOAD.search(label) and (WRAPPER.search(urlsplit(target).path) or attachment_names_principal(label)))
        if LISTING.search(label) or not (explicit or wrapper or (re.search(r"\b(?:scarica(?:re)?|download|testo (?:integrale|originale|ufficiale))\b",label,re.I) and tag.name=="a")):
            continue
        principal=bool(attachment_names_principal(label) or attachment_names_principal(name)) and not AUX.search(label+" "+name)
        auxiliary=bool(AUX.search(label+" "+name))
        rank=0 if principal else 2 if auxiliary else 1
        value=(rank,label or name,target)
        if target not in found or rank<found[target][0]:
            found[target]=value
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
    resolved=set()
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
            if final not in resolved:
                results.append((url,response))
                resolved.add(final)
        elif kind=="html" and depth<MAX_DEPTH and same_origin(root,final):
            # Intermediate HTML is never merged into document evidence.
            for _,_,target in lookup(final):
                if target not in seen:
                    queue.append((target,depth+1,True))
    return results,extra
