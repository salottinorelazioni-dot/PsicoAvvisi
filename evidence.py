"""Verbatim institutional evidence for a notice's eligibility and scope."""
import re

from dedup import url_key
from validity import BURC_PUBLICATION, DATE, deadline, parsed_date

DEGREE = re.compile(
    r'\b(?:laurea(?:\s+(?:magistrale|specialistica|triennale))?\s+(?:in|di)\s+(?:psicologia|scienze e tecniche psicologiche)'
    r'|lm\s*[-– ]?\s*51|58\s*/\s*s)\b',re.I,
)
PROFESSION = re.compile(r'\b(?:dirigent\w*\s+(?:sanitari\w*\s+)?psicolog\w*|psicoterapeut[aei]|psicolog[aoie])\b',re.I)
REGISTER = re.compile(r'\biscrizion\w*\s+all[’\x27 ]*albo\s+(?:degli\s+)?psicolog\w*\b',re.I)
ACTIVITY_EVIDENCE = re.compile(
    r"\b(?:sportell[oi]\s+(?:di\s+|d[’']\s*)ascolto|orientamento individuale|mentoring|"
    r"counsell?ing|supporto (?:psicologico|psicopedagogico)|educazione emotiva|"
    r"supervisione aba|parent training|sostegno psicologico)\b",re.I)
SPECIALTY = re.compile(r'\bspecializzazione\s+in\s+(?:psicoterapia|neuropsicologia|psicologia clinica)\b',re.I)
EXTERNAL = re.compile(r'\b(?:personale|esperti|professionisti|candidati)\s+estern[oaie]\b|\bliber[oa][\s-]profession\w*',re.I)
LIMITED = re.compile(r'\b(?:riservat[oaie]\s+esclusivamente|esclusivamente\s+riservat[oaie])\s+(?:a[li]?\s+)?(?:personale|docenti|dipendent\w*)\s+(?:intern\w*|in servizio)\b',re.I)
POSITIONS = re.compile(r'\b(?:n\.?\s*)?([1-9]\d{0,2})\s+(?:post[oi]|incaric[oh]\w*|bors[ae] di studio|unit[àa])\b',re.I)
PUBLISHED = re.compile(r'\b(?:data (?:di )?pubblicazione|pubblicat[oa] il)\s*(?::\s*)?'+DATE,re.I)
ANNOUNCEMENT = re.compile(r'\b(proroga|rettifica|riapertura|revoca)\b',re.I)
ORIGINAL_LINK = re.compile(r'\b(?:bando|avviso)\s+(?:originari[oa]|originale|iniziale)\b',re.I)


def proof(match,url,value=None):
    return {'value':match[0] if value is None else value,'evidence':match[0],'source':url}


EXPERIENCE_REQUIRED=re.compile(r'\b(?:almeno\s+\d{1,2}\s+(?:anni|mesi)\s+di\s+esperienza|esperienza (?:professionale )?(?:di )?(?:almeno )?\d{1,2}\s+(?:anni|mesi)|(?:documentata|comprovata) esperienza (?:in|nel\w*|professionale))\b',re.I)
NO_EXPERIENCE=re.compile(r"\b(?:non (?:è |e )richiesta (?:alcuna )?esperienza(?: pregressa)?|nessun(?:a| requisito di) esperienza(?: pregressa)?|senza esperienza pregressa)\b",re.I)
NO_SPECIALTY=re.compile(r"\b(?:non (?:è |e )richiesta (?:la )?specializzazione(?: in psicoterapia)?|specializzazione(?: in psicoterapia)? non richiesta)\b",re.I)
DEGREE_ALTERNATIVES=re.compile(r"\b(?:requisiti(?: specifici)?|titol[oi] di studio(?: ammess[oi]| richiest[oi])?|(?:è |e )richiesta una laurea)\b[^.;]{0,80}(?:psicologia|lm\s*[-– ]?\s*51)\b\s*(?:[,/]|\bo\b|\boppure\b|\bovvero\b)\s*(?:(?:laurea(?: magistrale)? in )?(?:pedagogia|sociologia|servizio sociale|scienze dell[’' ]educazione|scienze pedagogiche)|lm\s*[-– ]?\s*(?:50|57|85|87|93))\b",re.I)
DEGREE_EXCLUSIVE=re.compile(r"\b(?:requisiti|titoli di studio|possono partecipare)\b[^.;]{0,100}\b(?:esclusivamente|soltanto)\s+(?:laureat[ie] in|laurea(?: magistrale)? in|la classe)\s+(?:psicologia|lm\s*[-– ]?\s*51)\b",re.I)


def profile_evidence(text,url):
    fields={}
    for key,pattern,value in (('experience',EXPERIENCE_REQUIRED,None),('experience_status',NO_EXPERIENCE,'not-required'),
                              ('specialization_status',NO_SPECIALTY,'not-required'),('degree_scope',DEGREE_ALTERNATIVES,'related'),
                              ('degree_scope',DEGREE_EXCLUSIVE,'exclusive')):
        match=pattern.search(text)
        if match and key not in fields:
            fields[key]=proof(match,url,value)
    return fields


def extract_evidence(parts,municipality=None):
    result={}
    dates={}
    bulletin_dates={}
    for url,body in parts:
        text=' '.join(body.split())
        # Separate registration seniority, VAT and explicitly preferred
        # experience from general experience mentions. Keep verbatim evidence.
        for key,pattern in (
            ('registration_seniority',r'\b(?:essere\s+)?iscritt[oi]\s+da\s+almeno\s+(?:\d{1,2}|uno|due|tre|quattro|cinque|sei|sette|otto|nove|dieci)\s+ann[oi]\s+all[’\x27 ]*albo\s+professionale\s+degli\s+psicologi\b'),
            ('vat_requirement',r'\bessere\s+titolar[ei]\s+di\s+partita\s+iva\b'),
            ('preferred_experience',r'\btitolo\s+preferenziale\s+l[’\x27]esperienza\s+professionale\s+di\s+almeno\s+(?:\d{1,2}|uno|due|tre|quattro|cinque|sei|sette|otto|nove|dieci)\s+anni\b[^.;]{0,140}'),
        ):
            match=re.search(pattern,text,re.I)
            if match: result.setdefault(key,proof(match,url))
        for field,item in profile_evidence(text,url).items():
            result.setdefault(field,item)
        for field,pattern in (('degree',DEGREE),('profession',PROFESSION),('register',REGISTER),('specialization',SPECIALTY),('activity',ACTIVITY_EVIDENCE)):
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
    access=external_access(parts)
    if access:
        result['external_access']=access
    return result


def linked_amendment(title,url,links,body=''):
    change=ANNOUNCEMENT.search(title[:100])
    if not change:
        return None
    originals={link for label,link in links if ORIGINAL_LINK.search(label) and url_key(link)!=url_key(url)}
    if len(originals)!=1:
        return None
    row={'type':change[1].lower(),'title':title[:400],'url':url,'original':next(iter(originals))}
    date,quote=deadline(body)
    if date and row['type']!='revoca':
        row.update(deadline=date,deadline_evidence=quote)
    publication=extract_evidence([(url,body)]).get('publication')
    if publication:
        row['publication']=publication
    return row


def apply_amendments(rows,diagnostics):
    updates={}
    for diag in diagnostics:
        for update in diag.get('amendments',[]):
            updates.setdefault((diag['id'],url_key(update['original'])),[]).append(update)
    for row in rows:
        prior=row.get('amendment_history', [row['replaced_by']] if row.get('replaced_by') else [])
        history={url_key(item['url']):item for item in prior}
        for original in (row.get('url'),*row.get('alternate_urls',[])):
            for item in updates.get((row.get('source_id'),url_key(original)),[]):
                history[url_key(item['url'])]=item
        if history:
            items=sorted(history.values(),key=lambda item:(item.get('publication',{}).get('value',''),item['url']))
            row['amendment_history']=items
            # A revocation dominates when the order is unknown. A later notice still needs verification.
            if any(not item.get('publication') for item in items):
                row['replaced_by']=next((item for item in reversed(items) if item['type'] in ('revoca','annullamento')),items[-1])
            else:
                row['replaced_by']=items[-1]

# These rules describe who can apply. A mention of freelance work or external
# contractors elsewhere in the notice does not establish access to a selection.
INTERNAL_ACCESS_REQUIRED=re.compile(r'\b(?:requisito\s+di\s+accesso[^.;]{0,150}?\bessere\s+docente\s+della\s+scuola\s+in\s+servizio|in\s+aggiunta,\s*essere\s+docente\s+interno\s+per\s+tutto\s+il\s+periodo\s+dell[’\x27]incarico)\b[^.;]{0,65}',re.I)
MANDATORY_INTERNAL=re.compile(r'\b(?:essere\s+(?:personale\s+)?docente\s+in\s+servizio\s+presso|sono\s+ammess[oi]\s+a\s+partecipare\s+(?:solo|soltanto|esclusivamente)\s+(?:i\s+)?docenti\s+interni|possono\s+partecipare\s+(?:solo|soltanto|esclusivamente)\s+(?:i\s+)?docenti\s+interni)\b[^.;]{0,100}',re.I)
EXTERNAL_GROUP = r'(?:candidat[oi]|personale|espert[oi]|soggetti|professionist[ei])\s+estern[oi]'
EXTERNAL_RULES = {
    'conditional': re.compile(
        r'\brivolt[oa] (?:prioritariamente )?al personale interno (?:e|o),? in subordine,? (?:a|al|ai) '+EXTERNAL_GROUP+r'\b|'
        r'\b(?:in (?:assenza|mancanza) di|in caso di (?:assenza|indisponibilit[àa]) di)\s+'
        r'[^.;]{0,80}\bintern\w+\b[^.;]{0,110}'+EXTERNAL_GROUP+r'\b'
        r'|\bprioritariamente\s+rivolt[oa]\s+al\s+personale\s+interno\s+e[,]?\s+in\s+subordine[,]?\s+al\s+personale\s+esterno\b'
        r'|\b(?:solo\s+)?in\s+caso\s+di\s+assenza\s+di\s+candidatur\w*\s+intern\w*\b[^.;]{0,160}\b(?:lavoro\s+autonomo|prestazione\s+occasionale)\b',re.I),
    'restricted': re.compile(
        r'\b(?:(?:riservat[oaie]\s+(?:esclusivamente\s+)?(?:al|ai|a)\s+'
        r'(?:personale|docenti|dipendent\w*)\s+(?:intern\w*|attualmente in servizio))'
        r'|(?:non sono ammess[ie]|sono esclus[ie]|non possono partecipare)\s+(?:(?:il|i)\s+)?'+EXTERNAL_GROUP
        +r'|selezion\w*\s+intern\w*\s+per\s+il\s+reclutamento[,]?\s+tra\s+il\s+personale\s+docente\s+in\s+servizio\s+con\s+contratto\s+a\s+tempo\s+indeterminato\s+presso)\b',re.I),
    'allowed': re.compile(
        r'\b(?:(?<!non )(?:sono ammess[oi]\s+(?:a partecipare\s+(?:alla (?:selezione|procedura)\s+)?)?|possono partecipare\s+|'
        r'rivolt[oa]\s+(?:anche\s+)?(?:al|ai|a)\s+|apert[oa]\s+(?:anche\s+)?(?:al|ai|a)\s+)'
        r'(?:(?:il|i)\s+)?'+EXTERNAL_GROUP+
        r'|(?<!non )sono ammessi a partecipare[^.;]{0,110}\bnon appartenenti al ruolo del personale (?:docente|ricercatore))\b',re.I),
}


def external_access(parts):
    matches = {}
    explicit_internal = None
    for url, body in parts:
        text = ' '.join(body.split())
        strong=INTERNAL_ACCESS_REQUIRED.search(text)
        if strong:
            explicit_internal=proof(strong,url,'restricted')
        mandatory=MANDATORY_INTERNAL.search(text)
        if mandatory:
            matches.setdefault('restricted',proof(mandatory,url,'restricted'))
        for status, pattern in EXTERNAL_RULES.items():
            match = pattern.search(text)
            if match:
                matches.setdefault(status,proof(match,url,status))
    opening = matches.get('conditional') or matches.get('allowed')
    if explicit_internal and not opening:
        return explicit_internal
    if explicit_internal:
        matches['restricted']=explicit_internal
    restriction = matches.get('restricted')
    if opening and restriction:
        if opening['value']!='conditional' or opening['source']!=restriction['source']:
            return {**opening,'value':'conflict','other_source':restriction['source'],'other_evidence':restriction['evidence']}
    return opening or restriction

