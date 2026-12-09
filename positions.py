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
