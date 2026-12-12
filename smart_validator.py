"""SmartValidator: conservative, source-scoped validation with page provenance.

Alternate views of the same PDF are not independent documents. Do not concatenate
them, use them to classify a notice, or automatically exclude an opportunity.
A single alternate view supplies a review hint, not a confirmed missing field.
"""
import re
from collections import defaultdict
from copy import deepcopy
from dedup import url_key
from evidence import EXPERIENCE_REQUIRED, external_access, linked_amendment
from validity import deadline_candidates, DATE, parsed_date, application_time
from compensation import extract_hourly
from notice_details import extract_details

VERSION=7
PREFERRED=re.compile(r"\b(?:costituisc[eo](?:no)?\s+)?titol[oi]\s+preferenzial[ei][^.;]{0,230}",re.I)
SCORED=re.compile(r"\b(?:specializzazion\w*|esperienz\w*|laurea)[^.;]{0,130}?(?:[:–-]\s*)?(?:punti\s+\d+|\d+\s+punti)\b",re.I)
EXPLICIT_POINTS=re.compile(r":\s*(?:punti\s+\d+|\d+\s+punti)\b",re.I)
LOGIC=re.compile(r"\brequisiti\s+(?:inderogabili\s+)?di\s+accesso\s*\(?\s*almeno\s+(?P<n>uno|due|tre|quattro|\d{1,2})\s+(?:tra\s+quelli\s+indicati|requisiti|tra\s+i\s+seguenti)\b",re.I)
CONDITIONAL=re.compile(r"\bin\s+caso\s+di\s+(?:accertata\s+)?assenza\s+di\s+candidatur\w*[^.;]{0,150}\b(?:personale\s+docente\s+in\s+servizio|personale\s+interno)\b[^.;]{0,180}\b(?:personale\s+esterno|professionisti\s+esterni)\b",re.I)
EXTENSION=re.compile(r"\b(?:termin[ei]\s+(?:ultimo\s+)?(?:per|di)\s+(?:la\s+)?presentazione\s+dell[ae]\s+(?:domand[ae]|candidatur[ae]|istanz[ae])|scadenza\s+(?:delle\s+domande|del\s+bando))\s+(?:[èe]|viene|sono|vengono)\s+(?:prorogat[oaie]|riapert[oaie]|rettificat[oaie])\s+(?:fino\s+)?(?:al|alle\s+ore\s+\d{1,2}[:.]\d{2}\s+del|al\s+giorno)\s*"+DATE,re.I)
MAX_HOURS=re.compile(r"\b(?:fino\s+ad?\s+un\s+massimo\s+di|per\s+un\s+totale\s+massimo\s+di)\s+(?P<n>\d{1,4})\s+ore\b",re.I)
CONTRACT_HOURS=re.compile(r"\b(?:per\s+l[’']incarico\s+affidato\s+e\s+per\s+le\s+ore\s+previste)\s*\((?P<n>\d{1,4})\)",re.I)

def clean(body):
    return " ".join((body or "").split())

def proof(value,m,url):
    return {"value":value,"evidence":m[0][:280],"source":url}

def requirements(row,parts):
    fields=row.setdefault("document_evidence",{})
    preferred=[]; scored=[]; scored_experience=[]; other=[]; logic=[]
    for url,body in parts:
        text=clean(body)
        prefs=list(PREFERRED.finditer(text))
        scores=list(SCORED.finditer(text))
        for m in prefs:
            if EXPERIENCE_REQUIRED.search(m[0]):
                preferred.append(proof(m[0][:280],m,url))
        for m in scores:
            scored.append(proof("scored",m,url))
        # A nearby points mention is only a hint. Suppress the generic
        # experience entry when the clause explicitly assigns points to it.
        explicit_scores = [m for m in scores if EXPERIENCE_REQUIRED.match(m[0]) and EXPLICIT_POINTS.search(m[0])]
        scored_experience.extend(proof("scored",m,url) for m in explicit_scores)
        classified = prefs + explicit_scores
        for m in EXPERIENCE_REQUIRED.finditer(text):
            if not any(clause.start()<=m.start() and m.end()<=clause.end() for clause in classified):
                other.append(proof(m[0],m,url))
        for m in LOGIC.finditer(text):
            n={"uno":1,"due":2,"tre":3,"quattro":4}.get(m["n"].lower())
            if n is None:n=int(m["n"])
            if 1<=n<=20:logic.append(proof({"minimum":n,"scope":"explicit_access_list"},m,url))
    if preferred:
        fields.setdefault("preferred_experience",preferred[0])
    # Generic experience is a mention, not automatically a mandatory condition.
    # Remove/re-source a first-match value ONLY if the exact evidence belongs
    # to an explicitly preferred or scored clause in the same source.
    old=fields.get("experience")
    if old and any(p["source"]==old.get("source") and clean(old.get("evidence","")).casefold() in clean(p["evidence"]).casefold()
                   for p in preferred + scored_experience):
        if other:
            fields["experience"]=other[0]
        else:
            fields.pop("experience",None)
    result={}
    if preferred:result["preferred_experience"]=preferred[:6]
    if scored:result["scored_mentions"]=scored[:10]
    if logic:result["access_list_logic"]=logic[:6]
    # Do not infer mandatory status for other generic mentions or extend
    # OR logic to legal professional qualifications.
    if other:result["unscoped_experience"]=other[:6]
    return result

def validate_amendment(title,url,links,body):
    change=linked_amendment(title,url,links,body)
    if not change:
        return None
    if change['type']=='revoca':
        # A partial revocation or a revocation of a single role is not a
        # cancellation of the entire call.
        if re.search(r'\brevoca\s+(?:parziale|di\s+(?:un|una|del)\s+(?:profilo|percorso|incarico))\b',title+' '+body,re.I):
            return None
        return change
    dates={}
    for m in EXTENSION.finditer(clean(body)):
        try:dates[parsed_date(m).isoformat()]=m[0]
        except ValueError:continue
    if len(dates)==1:
        d,e=next(iter(dates.items()))
        if change.get("deadline") and change["deadline"]!=d:
            change["deadline_conflicts"]=[{"date":change.pop("deadline"),"evidence":change.pop("deadline_evidence")},{"date":d,"evidence":e}]
        else:
            change.update(deadline=d,deadline_evidence=e)
    elif len(dates)>1:
        change.pop("deadline",None)
        change.pop("deadline_evidence",None)
        change["deadline_conflicts"]=[{"date":d,"evidence":e} for d,e in sorted(dates.items())]
    # No automatic reopening: existing amendment/status policy still applies.
    return change

AUDIENCE_DEADLINE=re.compile(
    r"(?<!\d)(?P<ordinal>[12])\)\s*(?:le\s+)?ore\s+(?P<h>[01]?\d|2[0-4])[:.](?P<m>[0-5]\d)\s+(?:del\s+giorno|del|di|il)\s+"
    +DATE+r"\s+per\s+(?:il\s+)?personale\s+(?P<audience>interno(?:\s+e/o\s+appartenente\s+ad\s+altre\s+istituzioni\s+scolastiche(?:\s*\(collaborazioni plurime\))?)?|esterno)(?=\s|[.;,]|$)",re.I)
SUBMISSION_CONTEXT=re.compile(r"\b(?:presentazion\w*|presentar\w*|presentat[aeio]|invi\w*|trasmett\w*|pervenire|consegn\w*)\b",re.I)
APPLICATION_CONTEXT=re.compile(r"\b(?:domand[ae]|candidatur[ae]|istanz[ae])\b",re.I)


# Dispositive clauses, not historical dates quoted in the preamble.
FIXED_CLOSE=re.compile(r"\btermin[ei]\s+(?:ultimo\s+)?(?:di|per)\s+(?:la\s+)?presentazione\s+dell[ae]\s+(?:domand[ae]|candidatur[ae]|istanz[ae])\s+(?:[èe]|viene|sono|vengono)\s+fissat[oaie]\s+(?:per\s+)?(?:il|al|giorno)\s*"+DATE+r"(?:\s+alle\s+ore\s+(?:[01]?\d|2[0-3])[:.,][0-5]\d)?",re.I)
PARTIAL_CHANGE=re.compile(r"\b(?:revoca\s+parziale|annullamento\s+parziale|limitatamente\s+al\s+(?:profilo|percorso|modulo|lotto)|revocare\s+(?:il\s+solo|esclusivamente\s+il)\s+(?:profilo|percorso|modulo|lotto))\b",re.I)
OPERATIVE=re.compile(r"\b(?:DISPONE|DECRETA|DETERMINA)\b",re.I)
ROLE=r"(?:psicoterapeuta|psicologo|ginecologo|tutor|mediatore\s+culturale|educatore)"
ROLE_HOURS=re.compile(r"\b(?P<h>\d{1,3})\s+ore\s+(?:esperto\s+)?(?P<role>"+ROLE+r")(?![\w/])(?=\s*(?:[-–—)]|$))",re.I)
ALTERNATIVE_ROLE=re.compile(r"\b(?:esperto\s+)?(?P<a>psicologo|psicoterapeuta)\s*/\s*(?P<b>psicologo|psicoterapeuta)\b",re.I)
ROLE_GROUP=re.compile(r"\b(?:esperti\s+esterni|figure\s+coinvolte)\s*(?:[:–-]\s*)?(?:esperti\s+esterni\s+)?per\s+(?P<total>\d{1,3})\s+ore\s*\((?P<items>[^()]{5,180})\)",re.I)
ROLE_PART=re.compile(r"^\s*(?P<h>\d{1,3})\s+ore\s+(?:esperto\s+)?(?P<role>"+ROLE+r")\s*$",re.I)

def role_allocations(parts,original):
    """Only explicit balanced allocations, not a sum of arbitrary role mentions.
    Evidence is advisory: no inferred total or automatic role eligibility."""
    items={}
    for url,body in parts:
        if url_key(url)!=url_key(original):continue
        for group in ROLE_GROUP.finditer(clean(body)):
            members=[ROLE_PART.fullmatch(x) for x in re.split(r"\s+[-–—]\s+|\s*;\s*",group["items"])]
            if len(members)<2 or any(m is None for m in members):continue
            if sum(int(m["h"]) for m in members)!=int(group["total"]):continue
            roles=[m["role"].casefold() for m in members]
            if len(set(roles))!=len(roles):continue
            for m in members:
                key=(m["role"].casefold(),int(m["h"]))
                items[key]={"role":key[0],"hours":key[1],"relevant":key[0] in ("psicologo","psicoterapeuta"),"source":url,"evidence":group[0]}
    if not items:return {}
    if len({k[0] for k in items})!=len(items):return {"role_allocation_review_required":True}
    # Compute estimates only with explicit common remuneration and one
    # unique hourly rate in its own article. Never count them as declared totals.
    result={"role_allocations":list(items.values()),"role_allocation_review_required":True}
    for url,body in parts:
        if url_key(url)!=url_key(original):continue
        text=clean(body)
        common=re.search(r"\b(?:ai\s+(?:tre|due|quattro|tutti\s+gli)\s+esperti|a\s+tutti\s+gli\s+esperti|a\s*i\s+t\s*r\s*e\s+e\s*s\s*p\s*e\s*r\s*t\s*i)\b[^;]{0,380}\bcompenso\s+orario\b",text,re.I)
        if not common:continue
        article=re.split(r"\bArt\.?\s*\d+\s*[-–—:.]?",text[common.start():common.end()+350],maxsplit=1,flags=re.I)[0]
        rates=extract_hourly(article,url)
        amounts={r["amount"] for r in rates}
        if len(amounts)==1:
            rate=next(iter(amounts))
            for item in result["role_allocations"]:
                item.update(hourly_estimate=rate,calculated_eur=round(item["hours"]*rate,2),rate_source=url,rate_evidence=rates[0]["evidence"])
            break
    return result

# Explicit issuing-header number AND date, never a project code or a
# reference appearing in a recital. Dates separated by a city in the same line
# are permitted; competing dates on a line are not.
PROTOCOL_NUMBER=r"(?P<number>\d{2,12})(?:\s*/\s*[UuEe])?(?![\d/])"
PROTOCOL_REF=re.compile(r"\bprot(?:ocollo)?\.?\s*(?:n\.?\s*)?"+PROTOCOL_NUMBER+r"\s+del\s+"+DATE,re.I)
PROTOCOL_LINE=re.compile(r"^\s*prot(?:ocollo)?\.?\s*(?:n\.?\s*)?"+PROTOCOL_NUMBER+r"(?:\s+del\s+|[ \t]+[A-Za-zÀ-ÖØ-öø-ÿ’'\- .]{3,80}\s+)"+DATE,re.I)
CANCEL_TITLE=re.compile(r"\b(?:revoca|annullamento)\b",re.I)
CANCEL_ACT_TITLE=re.compile(r"^\s*(?:(?:\d{1,3}[.)_-]*|timbro|firmato|sigillo|decreto\s+di|provvedimento\s+di|determina\s+di|atto\s+di|avviso\s+di|comunicazione\s+di)[\s_-]+)*(?:revoca|annullamento)(?:\b|_)",re.I)
CANCEL_CLAUSE=re.compile(r"\b(?:di\s+)?(?:annullare|revocare)\b[^;]{0,650}?\bavvis[oi]\b[^;]{0,110}?\b(?:selezion\w*|reclutament\w*)\b[^;]{0,380}|\b(?:di\s+)?disporre\b[^;]{0,220}?\b(?:annullamento|revoca)\b[^;]{0,450}?\bavvis[oi]\b[^;]{0,100}?\b(?:selezion\w*|reclutament\w*)\b[^;]{0,220}",re.I)

# An explicitly numbered notice in a dispositive clause need not repeat
# the words "di selezione". Never search across the next article.
DIRECT_CANCEL_CLAUSE=re.compile(
    r"\b(?:di\s+)?(?:annullare|revocare)\s+(?:in\s+autotutela\s+)?(?:l[’']|il\s+)?avviso\s+(?:pubblico\s+)?"
    +PROTOCOL_REF.pattern+r"(?=\s*(?:[;.]|$|e\s+tutti\s+gli\s+atti\s+consequenziali\b))",re.I)

# Classification suffixes in administrative protocols are not part of the
# serial number. Retain the qualifier separately for exact cancellation matching.
QUALIFIED_REF=(r"\bprot(?:ocollo)?\.?\s*(?:n\.?\s*)?(?P<qnumber>\d{2,12})\s*/\s*"
               r"(?P<section>[IVXLCDM]{1,6})\s*-\s*(?P<subsection>\d{1,3})(?![\w/-])")
QUALIFIED_HEADER=re.compile(r"^\s*"+QUALIFIED_REF+r"\s+del\s+"+DATE+r"(?=\s|$)",re.I)
QUALIFIED_PUBLICATION=re.compile(
    r"\bin\s+data\s+"+DATE+r"\s+[èe]\s+stat[oa]\s+pubblicat[oa]\s+l[’']avviso\b[^;]{0,350}?"
    +QUALIFIED_REF+r"(?=\s*(?:[;.]|$))",re.I)
QUALIFIED_CANCEL=re.compile(
    r"^(?:\d{1,2}[.)]\s*)?(?:l[’']\s*)?(?P<kind>annullamento|revoca)\s+dell[’']\s*avviso\s+(?:pubblico\s+)?[^;]{0,300}?"
    +QUALIFIED_REF+r"(?=\s*(?:[;.]|$))",re.I)

def qualifier(m):
    return m["section"].upper()+"-"+m["subsection"]

def qualified_protocol_identity(body):
    head=re.split(r"\boggetto\b",(body or "").split("\f",1)[0][:2200],maxsplit=1,flags=re.I)[0]
    matches=set()
    for line in head.splitlines():
        if len(list(re.finditer(DATE,line,re.I)))!=1:continue
        m=QUALIFIED_HEADER.search(line)
        if not m:continue
        try:matches.add((str(int(m["qnumber"])),parsed_date(m).isoformat(),qualifier(m)))
        except ValueError:continue
    return next(iter(matches)) if len(matches)==1 else None

def qualified_cancellation(preamble,region,url):
    # The dispositive part must itself identify the full serial and qualifier.
    # A unique, explicit publication date of that exact notice may be supplied
    # by its recital. A recital alone never authorizes cancellation.
    m=QUALIFIED_CANCEL.search(region)
    if not m or re.search(r"\b(?:solo|soltanto|limitatamente|parzialmente|parziale)\b",m[0],re.I):
        return None
    if re.search(r"\b(?:revocare|revoca|annullare|annullamento)\b",region[m.end():],re.I):
        return None
    num=str(int(m["qnumber"])); q=qualifier(m)
    dates=set()
    for published in QUALIFIED_PUBLICATION.finditer(preamble):
        if str(int(published["qnumber"]))!=num or qualifier(published)!=q:continue
        try:dates.add(parsed_date(published).isoformat())
        except ValueError:continue
    if len(dates)!=1:return None
    return {"type":m["kind"].lower(),"source":url,"evidence":m[0][:400],
            "protocol_refs":[[num,next(iter(dates))]],"protocol_qualifier":q}

def protocol_identity(body):
    first=(body or "").split("\f",1)[0][:2200]
    matches=set()
    qualified=qualified_protocol_identity(body)
    if qualified:matches.add(qualified[:2])
    for line in first.splitlines():
        if len(list(re.finditer(DATE,line,re.I)))!=1:continue
        m=PROTOCOL_LINE.search(line)
        if not m:continue
        try:matches.add((str(int(m["number"])),parsed_date(m).isoformat()))
        except ValueError:continue
    return next(iter(matches)) if len(matches)==1 else None

def cancellation_fact(title,url,body):
    """Operative act, not a title, recital or contractual penalty."""
    text=clean(body)
    if not CANCEL_TITLE.search(title[:150]+" "+text[:1800]) or PARTIAL_CHANGE.search(title+" "+text):
        return None
    headings=list(re.finditer(r"(?im)^\s*(?:DISPONE|DECRETA|DETERMINA)\s*[:.]?\s*$",body or ""))
    if headings:
        operative=clean(body[headings[-1].end():])
        preamble=clean(body[:headings[-1].start()])
    else:
        op=list(OPERATIVE.finditer(text))
        if not op:return None
        operative=text[op[-1].end():]
        preamble=text[:op[-1].start()]
    region=operative[:2000].lstrip()
    clauses=list(CANCEL_CLAUSE.finditer(region))
    direct=list(DIRECT_CANCEL_CLAUSE.finditer(region))
    # If both forms describe one clause, keep the tightly scoped match.
    # Multiple distinct dispositive targets remain ambiguous.
    if direct:
        if len(direct)!=1 or any(not (m.start()<=direct[0].start()<m.end() or direct[0].start()<=m.start()<direct[0].end()) for m in clauses):
            return None
        clauses=direct
    if not clauses:
        return qualified_cancellation(preamble,region,url)
    if len(clauses)!=1:return None
    clause=clauses[0][0]
    if re.search(r"\b(?:solo|soltanto|limitatamente|parzialmente)\b",clause,re.I):return None
    refs=set()
    for m in PROTOCOL_REF.finditer(clause):
        try:refs.add((str(int(m["number"])),parsed_date(m).isoformat()))
        except ValueError:continue
    kind="annullamento" if re.search(r"\bannull(?:are|amento)\b",clause,re.I) else "revoca"
    return {"type":kind,"source":url,"evidence":clause[:400],
            "protocol_refs":[list(x) for x in sorted(refs)]}

def match_verified_cancellations(acts,originals):
    """Caller scopes inputs to a single issuing school and actually read PDFs.
    Match exact number AND date, never titles or CUP; ambiguous identities fail."""
    indexed=defaultdict(set)
    qualifiers={}
    for url,body in originals:
        qualifiers[url]=qualified_protocol_identity(body)
        ident=protocol_identity(body)
        if ident:indexed[ident].add(url)
    updates={}
    for title,url,body in acts:
        fact=cancellation_fact(title,url,body)
        if not fact:continue
        for ref in fact["protocol_refs"]:
            matches=indexed.get(tuple(ref),set())
            if len(matches)!=1:continue
            original=next(iter(matches))
            if fact.get("protocol_qualifier") and qualifiers.get(original)!=(*ref,fact["protocol_qualifier"]):continue
            if url_key(original)==url_key(url):continue
            updates[(url_key(url),url_key(original))]={**fact,"url":url,"original":original,
                "title":title[:400],"identity_verified":True}
    return list(updates.values())

def amendment_document(title,url,body):
    """Detect an operative act, not a title or a contractual revocation clause.
    Does not assign an original by itself; that requires separate linkage."""
    cancellation=cancellation_fact(title,url,body)
    if cancellation:
        return cancellation
    text=clean(body)
    op=list(OPERATIVE.finditer(text))
    if not op or PARTIAL_CHANGE.search(title+" "+text):return None
    operative=text[op[-1].end():]
    head=text[:op[-1].start()]
    if re.search(r"\brevoca\b",title+" "+head[:1800],re.I):
        m=re.search(r"\b(?:di\s+)?revocare\b[^;]{0,400}\bavvis[oi]\s+di\s+selezione\b",operative,re.I)
        if m:return {"type":"revoca","source":url,"evidence":m[0][:240]}
    if re.search(r"\b(?:rettifica)\b",title+" "+head[:1800],re.I):
        attachment=re.search(r"\b(?:dissociazione|sostituzione|ripubblicazione)\s+(?:del|dell[’\x27])\s*(?:modello|allegato)\b[^;]{0,180}",operative,re.I)
        if attachment and not deadline_candidates(operative) and not FIXED_CLOSE.search(operative) and not EXTENSION.search(operative):
            return {"type":"rettifica","scope":"attachment_only","source":url,"evidence":attachment[0][:240]}
    if re.search(r"\b(?:proroga|rettifica|riapertura)\b",title+" "+head[:1800],re.I):
        dates=deadline_candidates(operative)
        for m in FIXED_CLOSE.finditer(operative):
            try:dates[parsed_date(m).isoformat()]=m[0]
            except ValueError:pass
        for m in EXTENSION.finditer(operative):
            try:dates[parsed_date(m).isoformat()]=m[0]
            except ValueError:pass
        if len(dates)==1:
            d,e=next(iter(dates.items()))
            kind=re.search(r"\b(proroga|rettifica|riapertura)\b",title+" "+head[:1800],re.I)[1].lower()
            return {"type":kind,"source":url,"deadline":d,"deadline_evidence":e,"deadline_time":application_time(e)}
    return None

def co_published_amendment(title,page,links,parts):
    """Same detail page: exactly one explicitly named call and one explicitly
    named amendment, both read. No guessed URLs; no archive-wide association.
    Require the original header protocol to match the referenced act for revocation.
    If no original identity is verifiable, return a review hint, not a cancellation."""
    original=[]; changes=[]
    for label,url in links:
        label=clean(label)
        if re.search(r"\b(?:proroga|revoca|rettifica|riapertura)\b",label,re.I):
            changes.append((label,url))
        elif re.fullmatch(r"(?:\d+[.)]\s*)?(?:bando|avviso)(?:\s+(?:di\s+selezione|pubblico))?\s+(?:esperto\s+)?psicologo(?:[_\s]+prot\.?)?",label,re.I):
            original.append(url)
    original=list(dict.fromkeys(original))
    changes=list(dict.fromkeys(changes))
    if len(original)!=1 or len(changes)!=1:return None
    label,url=changes[0]
    bodies={url_key(u):b for u,b in parts}
    b=bodies.get(url_key(url));a=bodies.get(url_key(original[0]))
    if not b or not a:return None
    fact=amendment_document(label,url,b)
    if not fact:return None
    refs=re.findall(r"\bprot(?:ocollo)?\.?\s*(?:n\.?\s*)?0*(\d{2,12})\s*(?:[/\w.-]*\s*)?del\s+(\d{1,2}[./-]\d{1,2}[./-]20\d{2})",clean(a)[:1800],re.I)
    cited=re.findall(r"\bprot(?:ocollo)?\.?\s*(?:n\.?\s*)?0*(\d{2,12})\s*(?:[/\w.-]*\s*)?del\s+(\d{1,2}[./-]\d{1,2}[./-]20\d{2})",clean(b),re.I)
    exact=bool(len(set(refs))==1 and set(refs)&set(cited))
    if fact["type"] in ("revoca","annullamento"):
        # A protocol in a recital is not proof of the operative target.
        operative=cancellation_fact(label,url,b)
        identity=protocol_identity(a)
        exact=bool(operative and identity and list(identity) in operative["protocol_refs"])
        if exact and operative.get("protocol_qualifier"):
            exact=qualified_protocol_identity(a)==(*identity,operative["protocol_qualifier"])
    return {**fact,"original":original[0],"page":page,"title":label,
            "identity_verified":exact,"review_required":not exact}

def audience_deadlines(row,parts,original):
    """Exactly one ordered internal/external pair; require local application
    context before choosing the external deadline. Excerpts alone give hints."""
    if row.get("sector")!="Scuole" or row.get("positions") or row.get("amendment") or row.get("replaced_by"):
        return {}
    if row.get("document_evidence",{}).get("external_access",{}).get("value") in ("restricted","conflict"):
        return {}
    candidates=[]
    for url,body in parts:
        if url_key(url)!=url_key(original):continue
        text=clean(body)
        matches=list(AUDIENCE_DEADLINE.finditer(text))
        if len(matches)!=2 or [m["ordinal"] for m in matches]!=["1","2"]:
            continue
        if not matches[0]["audience"].lower().startswith("interno") or matches[1]["audience"].lower()!="esterno" or matches[1].start()-matches[0].end()>120:
            continue
        values=[]
        for m in matches:
            if int(m["h"])==24 and m["m"]!="00":break
            try:d=parsed_date(m).isoformat()
            except ValueError:break
            values.append({"audience":"external" if m["audience"].lower()=="esterno" else "internal_and_other_school_staff" if "altre istituzioni" in m["audience"].lower() else "internal",
                           "date":d,"time":f'{int(m["h"]):02d}:{m["m"]}',"evidence":m[0],"source":url})
        if len(values)!=2 or (values[0]["date"],values[0]["time"])>(values[1]["date"],values[1]["time"]):
            continue
        prefix=text[max(0,matches[0].start()-450):matches[0].start()]
        # A complaint/appeal schedule is not an application deadline.
        contextual=bool(SUBMISSION_CONTEXT.search(prefix) and APPLICATION_CONTEXT.search(prefix)
                        and not re.search(r"\b(?:reclam[oi]|ricors[oi]|graduatoria)\b",prefix,re.I))
        candidates.append((values,contextual))
    if len(candidates)!=1:return {}
    items,context=candidates[0]
    result={"audience_deadlines":items,"audience_scope_verified":False}
    known={d for d in [row.get("deadline"),*(item.get("date") for item in row.get("deadline_conflicts",[]))] if d}
    allowed={item["date"] for item in items}
    conflict_sources={url_key(item.get("source")) for item in row.get("deadline_conflicts",[])}
    if context and known<=allowed and conflict_sources<={url_key(original)} and (
        not row.get("deadline_source") or url_key(row["deadline_source"])==url_key(original)):
        chosen=items[1]
        row.update(deadline=chosen["date"],deadline_evidence=chosen["evidence"],deadline_source=chosen["source"],deadline_document_read=True)
        row.pop("deadline_conflicts",None)
        row.setdefault("notice_details",{})["deadline_time"]=chosen["time"]
        result["audience_scope_verified"]=True
    return result

def alternative_evidence(row,original,views,report,scoped=None):
    if (not original or not views or not report or report.get("flags") or
            not report.get("declared_pages") or report.get("declared_pages")!=report.get("processed_pages")):
        return {}
    pages={p["page"]:p for p in report.get("pages",[]) if not any(
        flag in p.get("flags",[]) for flag in ("low_text_unresolved","pypdf_page_error","pypdf_text_limit"))}
    dates=defaultdict(dict); rates=defaultdict(dict)
    for view in views:
        page=view.get("page"); engine=view.get("engine"); body=view.get("text","")
        if page not in pages or engine not in ("raw","pypdf","layout","ocr") or not body:
            continue
        for d,e in deadline_candidates(body).items():
            # Only literal application deadline; no page-local relative estimates.
            if re.search(r"\bpubblicazione esplicita\b",e):continue
            dates[(page,d)][engine]=e
        for item in extract_hourly(body,original):
            key=(page,item["amount"],item["basis"],item["kind"])
            rates[key][engine]=item
    hints={}
    if dates:
        hints["deadline_views"]=[{"page":page,"value":d,"engines":sorted(matches),
                                  "source":original} for (page,d),matches in sorted(dates.items())][:12]
        values={d for (_,d) in dates}
        # Never replace a known date, clear prior conflicts or choose among
        # contradictory candidates. Two engines on one page are a conservative
        # corroboration heuristic, not independent evidence.
        confirmed=[(p,d,m) for (p,d),m in dates.items() if len(m)>=2 and len({application_time(e) for e in m.values()})==1]
        # Conflicting explicit hours on different pages are still conflicts,
        # even when two engines agree locally. Prefer a confirmed explicit
        # hour over a date-only group; never infer an unconfirmed hour.
        hours={application_time(e) for matches in dates.values() for e in matches.values() if application_time(e)}
        confirmed.sort(key=lambda group: (not bool(application_time(next(iter(group[2].values())))),group[0]))
        scoped_dates={x["date"] for x in (scoped or {}).get("audience_deadlines",[])} if (scoped or {}).get("audience_scope_verified") else set()
        if (not row.get("deadline") and not row.get("deadline_conflicts") and
                not (scoped or {}).get("audience_deadlines") and len(values)==1 and len(hours)<=1 and confirmed):
            page,d,m=confirmed[0]
            evidence=next(iter(m.values()))
            row.update(deadline=d,deadline_evidence=evidence,deadline_source=original,deadline_document_read=True)
            row.setdefault("notice_details",{})["deadline_time"]=application_time(evidence)
            hints["deadline_recovered"]={"page":page,"engines":sorted(m),"source":original}
        elif not row.get("deadline") and not (scoped or {}).get("audience_deadlines") and (len(values)>1 or len(hours)>1):
            hints["deadline_review_required"]=True
        elif row.get("deadline") and values-({row["deadline"]}|scoped_dates):
            hints["deadline_review_required"]=True
        elif row.get("deadline") and not scoped_dates:
            primary_time=row.get("notice_details",{}).get("deadline_time")
            if primary_time and any(application_time(e) and application_time(e)!=primary_time for (_,d),matches in dates.items() if d==row["deadline"] for e in matches.values()):
                hints["deadline_review_required"]=True
    if rates:
        hints["hourly_views"]=[{"page":key[0],"amount":key[1],"basis":key[2],"kind":key[3],
                                "engines":sorted(matches),"source":original} for key,matches in rates.items()][:12]
        # Pay may concern different roles. Do not override or auto-add rates
        # from alternative views without role scoping; surface review hints.
    return hints

def validate(row,parts,*,original=None,views=(),report=None):
    """Update an already classified row; never make a classification decision."""
    trusted={url_key(row.get("url")),url_key(original),url_key(row.get("primary_document_url"))}
    trusted.discard("")
    parts=[(url,body) for url,body in parts if url_key(url) in trusted and body]
    result={"version":VERSION}
    row["smart_validator_version"]=VERSION
    result.update(role_allocations(parts,original))
    fields=row.setdefault("document_evidence",{})
    result.update(requirements(row,parts))
    access=fields.get("external_access")
    for url,body in parts:
        m=CONDITIONAL.search(clean(body))
        if m and (not access or access.get("value")=="allowed"):
            fields["external_access"]=proof("conditional",m,url)
            break
    details=row.setdefault("notice_details",{})
    # Add explicit maximum/contract hours only from the trusted notice and
    # only if there are no other duration values. Never derive a declared total.
    additions={}
    for url,body in parts:
        for pattern in (MAX_HOURS,CONTRACT_HOURS):
            for m in pattern.finditer(clean(body)):
                n=int(m["n"])
                if 0<n<=5000:
                    item={"hours":n,"source":url,"evidence":m[0]}
                    if pattern is MAX_HOURS:item["maximum"]=True
                    additions[n]=item
    if len(additions)==1:
        item=next(iter(additions.values()))
        if not details.get("durations"):
            details["durations"]=[item]
        elif len(details["durations"])==1 and details["durations"][0]["hours"]==item["hours"] and item.get("maximum"):
            details["durations"][0]["maximum"]=True
    if not row.get("positions") and not row.get("amendment") and not row.get("replaced_by"):
        scope=audience_deadlines(row,parts,original)
        result.update(scope)
        result.update(alternative_evidence(row,original,views,report,scope))
    if len(result)>1:row["smart_validation"]=result
    if not fields:row.pop("document_evidence",None)
    return row
