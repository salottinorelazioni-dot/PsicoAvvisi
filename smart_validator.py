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

VERSION=1
PREFERRED=re.compile(r"\b(?:costituisc[eo](?:no)?\s+)?titol[oi]\s+preferenzial[ei][^.;]{0,230}",re.I)
SCORED=re.compile(r"\b(?:specializzazion\w*|esperienz\w*|laurea)[^.;]{0,130}?(?:[:–-]\s*)?(?:punti\s+\d+|\d+\s+punti)\b",re.I)
LOGIC=re.compile(r"\brequisiti\s+(?:inderogabili\s+)?di\s+accesso\s*\(?\s*almeno\s+(?P<n>uno|due|tre|quattro|\d{1,2})\s+(?:tra\s+quelli\s+indicati|requisiti|tra\s+i\s+seguenti)\b",re.I)
CONDITIONAL=re.compile(r"\bin\s+caso\s+di\s+(?:accertata\s+)?assenza\s+di\s+candidatur\w*[^.;]{0,150}\b(?:personale\s+docente\s+in\s+servizio|personale\s+interno)\b[^.;]{0,180}\b(?:personale\s+esterno|professionisti\s+esterni)\b",re.I)
EXTENSION=re.compile(r"\b(?:termin[ei]\s+(?:ultimo\s+)?(?:per|di)\s+(?:la\s+)?presentazione\s+dell[ae]\s+(?:domand[ae]|candidatur[ae]|istanz[ae])|scadenza\s+(?:delle\s+domande|del\s+bando))\s+(?:[èe]|viene|sono|vengono)\s+(?:prorogat[oaie]|riapert[oaie])\s+(?:fino\s+)?(?:al|alle\s+ore\s+\d{1,2}[:.]\d{2}\s+del|al\s+giorno)\s*"+DATE,re.I)
MAX_HOURS=re.compile(r"\b(?:fino\s+ad?\s+un\s+massimo\s+di|per\s+un\s+totale\s+massimo\s+di)\s+(?P<n>\d{1,4})\s+ore\b",re.I)
CONTRACT_HOURS=re.compile(r"\b(?:per\s+l[’']incarico\s+affidato\s+e\s+per\s+le\s+ore\s+previste)\s*\((?P<n>\d{1,4})\)",re.I)

def clean(body):
    return " ".join((body or "").split())

def proof(value,m,url):
    return {"value":value,"evidence":m[0][:280],"source":url}

def requirements(row,parts):
    fields=row.setdefault("document_evidence",{})
    preferred=[]; scored=[]; other=[]; logic=[]
    for url,body in parts:
        text=clean(body)
        prefs=list(PREFERRED.finditer(text))
        scores=list(SCORED.finditer(text))
        for m in prefs:
            if EXPERIENCE_REQUIRED.search(m[0]):
                preferred.append(proof("preferred",m,url))
        for m in scores:
            scored.append(proof("scored",m,url))
        for m in EXPERIENCE_REQUIRED.finditer(text):
            if not any(p.start()<=m.start() and m.end()<=p.end() for p in prefs+scores):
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
                   for p in preferred+scored):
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
    if not change or change["type"]=="revoca" or change.get("deadline"):
        return change
    dates={}
    for m in EXTENSION.finditer(clean(body)):
        try:dates[parsed_date(m).isoformat()]=m[0]
        except ValueError:continue
    if len(dates)==1:
        d,e=next(iter(dates.items()))
        change.update(deadline=d,deadline_evidence=e)
    # No automatic reopening: existing amendment/status policy still applies.
    return change

def alternative_evidence(row,original,views,report):
    if not original or not views or not report or report.get("flags"):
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
        confirmed=[(p,d,m) for (p,d),m in dates.items() if len(m)>=2]
        if (not row.get("deadline") and not row.get("deadline_conflicts") and
                len(values)==1 and confirmed):
            page,d,m=confirmed[0]
            evidence=next(iter(m.values()))
            row.update(deadline=d,deadline_evidence=evidence,deadline_source=original,deadline_document_read=True)
            row.setdefault("notice_details",{})["deadline_time"]=application_time(evidence)
            hints["deadline_recovered"]={"page":page,"engines":sorted(m),"source":original}
        elif row.get("deadline") and values-{row["deadline"]}:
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
        result.update(alternative_evidence(row,original,views,report))
    if len(result)>1:row["smart_validation"]=result
    if not fields:row.pop("document_evidence",None)
    return row
