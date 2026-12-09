"""Verbatim institutional evidence for a notice's eligibility and scope."""
import re

from dedup import url_key
from validity import BURC_PUBLICATION, DATE, parsed_date

DEGREE = re.compile(
    r'\b(?:laurea(?:\s+(?:magistrale|specialistica|triennale))?\s+(?:in|di)\s+(?:psicologia|scienze e tecniche psicologiche)'
    r'|lm\s*[-– ]?\s*51|58\s*/\s*s)\b',re.I,
)
PROFESSION = re.compile(r'\b(?:dirigent\w*\s+(?:sanitari\w*\s+)?psicolog\w*|psicoterapeut[aei]|psicolog[aoie])\b',re.I)
REGISTER = re.compile(r'\biscrizion\w*\s+all[’\x27 ]*albo\s+(?:degli\s+)?psicolog\w*\b',re.I)
SPECIALTY = re.compile(r'\bspecializzazione\s+in\s+(?:psicoterapia|neuropsicologia|psicologia clinica)\b',re.I)
EXTERNAL = re.compile(r'\b(?:personale|esperti|professionisti|candidati)\s+estern[oaie]\b|\bliber[oa][\s-]profession\w*',re.I)
LIMITED = re.compile(r'\b(?:riservat[oaie]\s+esclusivamente|esclusivamente\s+riservat[oaie])\s+(?:a[li]?\s+)?(?:personale|docenti|dipendent\w*)\s+(?:intern\w*|in servizio)\b',re.I)
POSITIONS = re.compile(r'\b(?:n\.?\s*)?([1-9]\d{0,2})\s+(?:post[oi]|incaric[oh]\w*|bors[ae] di studio|unit[àa])\b',re.I)
PUBLISHED = re.compile(r'\b(?:data (?:di )?pubblicazione|pubblicat[oa] il)\s*(?::\s*)?'+DATE,re.I)
ANNOUNCEMENT = re.compile(r'\b(proroga|rettifica|riapertura|revoca)\b',re.I)
ORIGINAL_LINK = re.compile(r'\b(?:bando|avviso)\s+(?:originari[oa]|originale|iniziale)\b',re.I)


def proof(match,url,value=None):
    return {'value':match[0] if value is None else value,'evidence':match[0],'source':url}


def extract_evidence(parts,municipality=None):
    result={}
    dates={}
    bulletin_dates={}
    for url,body in parts:
        text=' '.join(body.split())
        for field,pattern in (('degree',DEGREE),('profession',PROFESSION),('register',REGISTER),('specialization',SPECIALTY)):
            match=pattern.search(text)
            if match and field not in result:
                result[field]=proof(match,url)
        for label,pattern in (('riservato',LIMITED),('esterni',EXTERNAL)):
            match=pattern.search(text)
            if match and ('eligibility' not in result or label=='riservato'):
                result['eligibility']=proof(match,url,label)
        match=POSITIONS.search(text)
        if match and 'positions' not in result:
            result['positions']=proof(match,url,int(match[1]))
        publication_matches=[(match,dates) for match in PUBLISHED.finditer(text)]
        if 'burc.regione.campania.it' in text.lower():
            publication_matches.extend((match,bulletin_dates) for match in BURC_PUBLICATION.finditer(text))
        for match,registry in publication_matches:
            try:
                published=parsed_date(match).isoformat()
                registry.setdefault(published,proof(match,url,published))
            except ValueError:
                continue
        if municipality and 'municipality' not in result:
            match=re.search(r'\b(?:sede di svolgimento|da svolgersi|da svolgere|presso)\b.{0,110}\b'+re.escape(municipality)+r'\b',text,re.I)
            if match:
                result['municipality']=proof(match,url,municipality)
    if len(bulletin_dates)==1:
        result['publication']=next(iter(bulletin_dates.values()))
        if len(dates)==1 and set(dates)!=set(bulletin_dates):
            result['portal_publication']=next(iter(dates.values()))
    elif not bulletin_dates and len(dates)==1:
        result['publication']=next(iter(dates.values()))
    return result


def linked_amendment(title,url,links):
    change=ANNOUNCEMENT.search(title[:100])
    if not change:
        return None
    originals={link for label,link in links if ORIGINAL_LINK.search(label) and url_key(link)!=url_key(url)}
    if len(originals)!=1:
        return None
    return {'type':change[1].lower(),'title':title[:400],'url':url,'original':next(iter(originals))}


def apply_amendments(rows,diagnostics):
    updates={(diag['id'],url_key(update['original'])):update
             for diag in diagnostics for update in diag.get('amendments',[])}
    for row in rows:
        key=row.get('source_id'),url_key(row.get('url'))
        if key in updates:
            row['replaced_by']=updates[key]
