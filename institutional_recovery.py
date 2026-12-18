"""Independent, bounded recovery of an official principal from issuer sites.

This works on advertised public links only. It never uses competitor listings
as evidence, constructs a download URL, evades robots, or submits forms.
"""
import re
import unicodedata
from urllib.parse import urlsplit
from dedup import attachment_names_principal
from validity import deadline, application_time, DATE, parsed_date
from institutional_priority import CONTEXT, DIRECT

STOP=set('avviso bando pubblico pubblica concorso selezione procedura approvazione assunzione esami titoli colloquio per del della delle degli alla alle allo al il lo la le e di da in a n un una ambito personale unità unita lavoro contratto'.split())
NAV=re.compile(r'\b(?:bandi|concorsi|albo pretorio|amministrazione trasparente|avvisi|selezioni)\b',re.I)
AUX=re.compile(r'\b(?:determina|delibera|graduatoria|domanda|modulo|fac.simile|revoca|rettifica|proroga|esito|commissione|convocazione)\b',re.I)
CALL=re.compile(r'\b(?:indett[oa]|indice|rende noto|selezion\w*|concorso pubblico|avviso pubblico)\b',re.I)
APP=re.compile(r'\b(?:domand[ae]|candidatur[ae]|istan[ze]+)\b',re.I)


def host(url):
    try:
        p=urlsplit(url or '')
        if p.scheme not in ('http','https') or p.username or p.password or p.port not in (None,80,443):return ''
        return (p.hostname or '').lower().removeprefix('www.')
    except ValueError:return ''


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold()) if not unicodedata.combining(c))


def tokens(text):
    return {x for x in re.findall(r'\b[a-z0-9]+\b',normalized(text)) if len(x)>2 and x not in STOP and not x.isdecimal()}


def title_match(title, other):
    """Require substantial distinctive wording, not just generic call terms."""
    words=tokens(title)
    if len(words)<5:return False
    if len(words & tokens(other)) < max(5, (len(words)*4+4)//5):return False
    # Context and expressly named profession must not be substituted by a
    # different role/topic even when the remaining procedure wording matches.
    for pattern in (CONTEXT,DIRECT):
        match=pattern.search(title.casefold())
        if match and not pattern.search(other.casefold()):return False
        if match and pattern is CONTEXT and not tokens(match[0]).issubset(tokens(other)):return False
    # The source sometimes writes "18 h" rather than "18 ore", but numbers
    # identifying a procedure must agree, not silently match another call.
    return set(re.findall(r'\b\d+\b',title)).issubset(set(re.findall(r'\b\d+\b',other)))


def entity_key(name):
    return ' '.join(re.findall(r'[a-z0-9]+',normalized(name)))


def issuer_routes(metadata, registered):
    """Use the inPA issuer link and registered notice sections with exact issuer
    identity or the same official domain. Third party boards are explicit only.
    """
    issuer=metadata.get('issuer_url','')
    issuer_host=host(issuer)
    entity=entity_key(metadata.get('name',''))
    matching=[]
    for src in registered:
        name=entity_key(src.get('name',''))
        # Names of individual departments can be ambiguous; require the full
        # registry name at a token boundary and at least three tokens.
        exact=bool(len(name.split())>=3 and (entity==name or entity.startswith(name+' ')))
        same=bool(issuer_host and issuer_host==host(src.get('url','')))
        if exact or same:matching.append(src)
    starts=[];allowed=set()
    for src in matching:
        urls=[src['url'],*src.get('alternate_start_urls',[])]
        starts.extend(urls);allowed.update(filter(None,(host(x) for x in urls)))
        allowed.update(src.get('issuer_board_hosts',[]))
    if issuer_host:
        starts.append(issuer);allowed.add(issuer_host)
    return list(dict.fromkeys(x for x in starts if host(x) in allowed))[:4],allowed


def recover_principal(metadata, registered, get, *, limit=7, available=lambda:True):
    """Return a single fresh document with agreement on title and deadline.

    Listing text cannot supply requirements or posts. A PDF must independently
    contain the matching procedure and a compatible application deadline.
    A failure is an unresolved lead, never a new verified opportunity.
    """
    title=metadata['title']; closing,quote=deadline('Data chiusura candidature: '+metadata.get('closing',''))
    if not closing or len(tokens(title))<5:return None
    starts,allowed=issuer_routes(metadata,registered)
    if not starts:return None
    seen=set(); remaining=limit
    def read(url):
        nonlocal remaining
        if host(url) not in allowed or url in seen or remaining<=0 or not available():return None
        seen.add(url);remaining-=1
        obj=get(url)
        return obj if obj and host(obj[3]) in allowed else None
    def dated(body):
        day,evidence=deadline(body)
        return day==closing and (not application_time(quote) or not application_time(evidence) or application_time(quote)==application_time(evidence))
    def page_dated(body):
        # A labelled date on a matched issuer page is a routing signal only.
        # The PDF must still prove the actual application deadline.
        day,_=deadline(body)
        if day:return dated(body)
        if not APP.search(body) and not CALL.search(body):return False
        dates=set()
        for match in re.finditer(r'\bscadenza\s*:?\s*'+DATE,body,re.I):
            try:dates.add(parsed_date(match).isoformat())
            except ValueError:pass
        return dates=={closing}
    def valid_doc(obj):
        if obj and obj[0]=='pdf':
            body=obj[1]
            return bool(title_match(title,body[:7000]) and dated(body) and CALL.search(body[:7000]) and APP.search(body))
        return False
    def inspect(obj, depth):
        if not obj:return None
        if valid_doc(obj):return obj
        if obj[0]!='html' or depth>=3:return None
        _,body,links,actual=obj
        # Prefer specific title links over navigation. Never retrieve unrelated
        # PDFs from a generic archive. Multiple matching links remain ambiguous.
        specific=[u for label,u in links if host(u) in allowed and title_match(title,label) and u not in seen and not AUX.search(label)]
        # An issuer may link an "approval of the call" page. It is a route,
        # not evidence; the document below must still independently match.
        specific=list(dict.fromkeys(specific))
        if len(specific)==1:
            found=inspect(read(specific[0]),depth+1)
            if found:return found
        if not title_match(title,body[:12000]) or not page_dated(body):
            if depth==0:
                nav=list(dict.fromkeys(u for label,u in links if host(u) in allowed and NAV.search(label) and u not in seen))
                for target in nav[:2]:
                    found=inspect(read(target),depth+1)
                    if found:return found
            return None
        # On the matched dated notice, accept a uniquely labelled principal
        # or an explicitly registered external board linked by the issuer.
        principal=list(dict.fromkeys(u for label,u in links if host(u) in allowed and u not in seen and attachment_names_principal(label) and not AUX.search(label) and not NAV.fullmatch(label.strip())))
        if len(principal)==1:
            found=inspect(read(principal[0]),depth+1)
            if found:return found
        boards=list(dict.fromkeys(u for label,u in links if host(u) in allowed and host(u)!=host(actual) and u not in seen and any(k in urlsplit(u).path.casefold() for k in ('bando','concorso','avviso'))))
        if len(boards)==1:
            return inspect(read(boards[0]),depth+1)
        return None
    for url in starts:
        found=inspect(read(url),0)
        if found:return found
    return None
