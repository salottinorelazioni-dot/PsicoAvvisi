"""Extract facts only within identifiable role sections of a recruitment document."""
import re

from compensation import collect_hourly
from evidence import DEGREE, PROFESSION, extract_evidence
from notice_details import extract_details
from validity import deadline_candidates

HEADING = re.compile(
    r'^\s*(?P<label>branca\s+[A-ZÀ-Ü][^\n]{2,95}|'
    r'(?:profilo|posizione|figura professionale)\s+(?:[a-z]|\d{1,2}|[IVX]{1,5})\s*[:–—.\-]\s*[^\n]{3,110})\s*$',
    re.I | re.M,
)
RELEVANT = re.compile(r'\b(?:psicologi[aoie]|psicolog\w*|psicoterap\w*|mentoring|counsell?ing|sportello.{0,15}ascolto)\b', re.I)
FORM = re.compile(r'^\s*(?:modulo|fac[ -]?simile|comunicazione di disponibilit[àa] all[’\x27]assegnazione)\b',re.I|re.M)
ASL_SITE = re.compile(r'^[^\w\n]*ASL SALERNO\s*[-–]\s*(.+?)[.\s]*$',re.I|re.M)
EXACT_SITE = re.compile(r'\bsede(?:\s+HUB-BT)?\s+di\s+([A-ZÀ-Ü][\w’\x27-]+(?:\s+(?:(?:di|del|dell[’\x27])\s+)?[A-ZÀ-Ü][\w’\x27-]+){0,4})')
INTERNAL_HOLDERS = re.compile(r'\briservat[oaie]\s+ai\s+titolari\s+di\s+incarico[^.]{0,135}\bpresso\b',re.I)
GROUP = re.compile(r'\b\d{1,3}\s+incaric(?:o|hi)\s+di\s+\d{1,2}\s+ore\s+settimanali\b',re.I)
EXPERIENCE = re.compile(r'\b(?:almeno\s+\d{1,2}\s+(?:anni|mesi)\s+di\s+esperienz\w*|esperienza\s+(?:professionale\s+)?(?:di\s+)?(?:almeno\s+)?\d{1,2}\s+(?:anni|mesi)|senza\s+esperienza(?:\s+pregressa)?)\b',re.I)



# Explicit school calls with a professional allocation table and a separate
# mandatory requirements section for each role. Do not infer the role from
# the project name, the scoring table or the total project budget.
SCHOOL_ARTICLE=re.compile(r'(?im)^[ \t]*art(?:icolo)?\.?\s*(?P<number>[1-9]\d?)\s*[-–—.:]\s*(?P<label>[^\n]+)')
SCHOOL_ROLE_REQUIREMENTS=re.compile(
    r"(?im)^[ \t]*per\s+l['’]\s*esperto\s+(?P<role>[a-zàèéìòù /-]{3,60}?)\s+i\s+requisiti\s+da\s+possedere\s+al\s+momento\s+della\s+candidatura\s+sono\s*:")
SCHOOL_ROLE_ROW=re.compile(
    r'(?im)^[ \t]*(?P<activity>[^\n\d]{6,160}?) {2,}(?P<hours>[1-9]\d{0,3}) {2,}(?P<count>[1-9]\d{0,2}) {2,}(?P<role>psicolog[oa]|psicoterapeuta)[ \t]*$')


def school_role_table_scope(url,layout,municipality=None):
    """Return only the explicitly allocated psychology role; fail closed on
    ambiguous headers, rows, mandatory sections or shared terms."""
    # pdftotext -layout may place an article immediately after a form feed.
    # Preserve page boundaries for role evidence while restoring line anchors.
    layout=layout.replace('\f','\n\f\n')
    articles=list(SCHOOL_ARTICLE.finditer(layout))
    if len(articles)<6 or len({m['number'] for m in articles})!=len(articles):
        return None
    sections={m['number']:(m['label'],layout[m.end():articles[i+1].start() if i+1<len(articles) else len(layout)])
              for i,m in enumerate(articles)}
    if not all(n in sections for n in ('1','2','3','5','6')):
        return None
    intro=layout[:articles[0].start()]
    if not re.search(r'(?im)^[ \t]*EMANA[ \t]*$',intro):
        return None
    if not re.search(r'\bavviso\s+(?:pubblico\s+)?(?:esterno|integrato)\s+per\s+espert\w*\s+per\s+la\s+selezione\b',' '.join(intro.split()),re.I):
        return None
    rows=list(SCHOOL_ROLE_ROW.finditer(intro))
    if len(rows)!=1:
        return None
    allocation=rows[0]
    table_header=intro[max(0,allocation.start()-500):allocation.start()]
    if not all(re.search(p,table_header,re.I) for p in (r'\bnome\s+modulo\b',r'\bdurata\b',r'\(h\)',r'\bfigura\s+richiesta\b',r'\besperto\b')):
        return None
    declared=re.search(r'(?im)^[ \t]*[-•]\s*esperto\s+'+re.escape(allocation['role'])+r'[ \t]*$',intro)
    if not declared:
        return None
    if not re.search(r'requisiti',sections['3'][0],re.I):
        return None
    req=sections['3'][1]
    requirements=list(SCHOOL_ROLE_REQUIREMENTS.finditer(req))
    matching=[m for m in requirements if m['role'].strip().casefold()==allocation['role'].casefold()]
    if len(requirements)<2 or len(matching)!=1:
        return None
    selected=matching[0]
    later=[m.start() for m in requirements if m.start()>selected.start()]
    end=min(later,default=len(req))
    portion=req[selected.end():end].split('\f',1)[0]
    portion=re.split(r'(?im)^[ \t]*(?:i criteri di valutazione|tabella di valutazione)\b',portion,maxsplit=1)[0]
    if not DEGREE.search(' '.join(portion.split())):
        return None
    admission=' '.join(sections['2'][1].split())
    admission_clause=re.search(r"\bil presente avviso è destinato esclusivamente a persone fisiche interne o in subordine esterne alla scuola\b",admission,re.I)
    if not admission_clause:
        return None
    if not re.search(r'corrispettivo|remunerazione|compenso',sections['5'][0],re.I) or not re.search(r'candidature|domand',sections['6'][0],re.I):
        return None
    # A shared rate is inherited only when the text says it applies to all experts.
    rate=re.search(r'\bgli esperti saranno pagati\b[^.\n]{1,250}',sections['5'][1],re.I)
    rates=collect_hourly([(url,rate[0])]) if rate else []
    application=' '.join((sections['6'][0]+' '+sections['6'][1]).split())
    dates=deadline_candidates(application)
    date,quote=next(iter(dates.items())) if len(dates)==1 else (None,None)
    body=' '.join(portion.split())
    fields=extract_evidence([(url,body)],municipality)
    evidence=' '.join(table_header[table_header.lower().rfind('durata'):].split())+' '+ ' '.join(allocation[0].split())
    fields['profession']={'value':allocation['role'],'source':url,'evidence':allocation[0].strip()}
    fields['positions']={'value':int(allocation['count']),'source':url,'evidence':evidence}
    fields['external_access']={'value':'conditional','source':url,'evidence':admission_clause[0]}
    hours=int(allocation['hours'])
    details=extract_details([],quote)
    details['durations']=[{'hours':hours,'source':url,'evidence':evidence}]
    if len(rates)==1 and rates[0].get('kind')!='maximum':
        details['calculated_totals']=[{'amount':round(hours*rates[0]['amount'],2),'kind':'per_position','source':url,
                                       'evidence':evidence+'; '+rates[0]['evidence']}]
    return ([{'title':'Esperto '+allocation['role'],'source':url,'document_evidence':fields,
              'deadline':date,'deadline_evidence':quote,
              'deadline_conflicts':[{'date':d,'evidence':q,'source':url} for d,q in sorted(dates.items())] if len(dates)>1 else [],
              'notice_details':details,'hourly_rates':rates}],{})


def position_scope(url, layout, municipality=None):
    """Return scoped positions and common evidence, or None if headings are ambiguous."""
    headings = list(HEADING.finditer(layout))
    if len(headings) < 2 or len(headings) > 80:
        return None
    intro = ' '.join(layout[:headings[0].start()].split())
    shared_dates = deadline_candidates(intro)
    shared_fields = extract_evidence([(url,intro)])
    positions = []
    if INTERNAL_HOLDERS.search(intro):
        return positions, shared_fields
    for index, heading in enumerate(headings):
        end = headings[index+1].start() if index+1<len(headings) else len(layout)
        label = ' '.join(heading['label'].split())
        body = layout[heading.end():end]
        form = FORM.search(body)
        if form:
            body = body[:form.start()]
        if not (RELEVANT.search(label) or DEGREE.search(body)):
            continue
        groups = list(GROUP.finditer(body)) if label.casefold().startswith('branca ') else []
        segments = [(body, '')]
        if groups:
            segments = [(body[match.start():groups[i+1].start() if i+1<len(groups) else len(body)], match[0])
                        for i, match in enumerate(groups)]
        for segment, group in segments:
            text = ' '.join(f'{label} {segment}'.split())
            parts = [(url,text)]
            fields = extract_evidence(parts,municipality)
            if fields.get('external_access',shared_fields.get('external_access',{})).get('value')=='restricted':
                continue
            profession = PROFESSION.search(label)
            if profession:
                fields['profession'] = {'value':profession[0], 'evidence':label, 'source':url}
            if 'external_access' not in fields and 'external_access' in shared_fields:
                fields['external_access'] = shared_fields['external_access']
            site = ASL_SITE.search(segment)
            destinations = list(dict.fromkeys(match[0] for match in EXACT_SITE.finditer(segment)))
            if site:
                fields['site'] = {'value':site[1], 'evidence':site[0].strip(), 'source':url}
            if destinations:
                fields['destinations'] = {'value':', '.join(destinations[:8]), 'evidence':', '.join(destinations[:8]), 'source':url}
            experience = EXPERIENCE.search(text) or re.search(r'\b(?:comprovata\s+)?esperienza\s+(?:in|nell[’\x27]ambito delle)\s+[a-zà][^.,;]{4,85}',text,re.I)
            if experience:
                fields['experience'] = {'value':experience[0], 'evidence':experience[0], 'source':url}
            dates = {**shared_dates, **deadline_candidates(segment)}
            date, quote = next(iter(dates.items())) if len(dates)==1 else (None,None)
            positions.append({'title':f'{label} · {group}' if group else label, 'source':url,
                              'document_evidence':fields,'deadline':date,'deadline_evidence':quote,
                              'deadline_conflicts':[{'date':d,'evidence':q,'source':url} for d,q in sorted(dates.items())] if len(dates)>1 else [],
                              'notice_details':extract_details(parts,quote),'hourly_rates':collect_hourly(parts)})
    return positions[:45], {field:shared_fields[field] for field in ('publication','portal_publication') if field in shared_fields}


def apply_position_scope(row, scope):
    positions, common = scope
    representative = positions[0] if len(positions)==1 else None
    row['positions'] = positions
    row['document_evidence'] = {**common, **(representative['document_evidence'] if representative else {})}
    row['hourly_rates'] = representative['hourly_rates'] if representative else []
    row['notice_details'] = dict(representative['notice_details']) if representative else {}
    deadlines = {(p['deadline'],p['notice_details']['deadline_time']) for p in positions}
    if len(deadlines)==1 and next(iter(deadlines))[0]:
        first = positions[0]
        row.update(deadline=first['deadline'],deadline_evidence=first['deadline_evidence'],deadline_source=first['source'])
        row['notice_details']['deadline_time'] = first['notice_details']['deadline_time']
    else:
        row.update(deadline=None,deadline_evidence=None,deadline_source=None)
    row.pop('deadline_conflicts',None)
    if representative and representative['deadline_conflicts']:
        row['deadline_conflicts'] = representative['deadline_conflicts']
