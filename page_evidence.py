"""Page-local supporting facts. Never decide admission or compute a deadline."""
import re

RELATIVE = re.compile(
    r'disattivata alle ore (\d{1,2})[.:](\d{2}) del (15|30)[°º] giorno '
    r'successivo alla data di pubblicazione del presente bando su inpa\b', re.I)
DEGREES = re.compile(
    r'Diploma di Laurea in Psicologia [^;]{1,160};'
    r'(?: (?:• ovvero |[b-d]\. )(?:Laurea |titolo equiparato )[^;]{1,185}?(?:;|(?<!\bD\.M)(?<!\bn)\.(?= [a-z]\.|$| [a-z]+ )))'
    r'{1,6}', re.I)
MANAGER = re.compile(r'\b(?:copertura|assunzione) [^.]{0,60}?(?:n\. ?\d+ )?posti? di dirigente (?:sanitario )?psicologo\b',re.I)


def enrich(row,url,layout):
    pages=[' '.join(p.split()) for p in layout.split('\f')]
    facts=[]
    def anchor(item):
        if not isinstance(item,dict) or item.get('source')!=url:
            return
        quote=' '.join((item.get('evidence') or '').split())
        if len(quote)<10:
            return
        hits=[i for i,p in enumerate(pages,1) if quote in p]
        if len(hits)==1:
            item.setdefault('page',hits[0])
    for item in row.get('document_evidence',{}).values():
        anchor(item)
    for item in [*row.get('hourly_rates',[]),*row.get('notice_details',{}).get('totals',[])]:
        anchor(item)
    if row.get('deadline_source')==url and row.get('deadline'):
        item=dict(source=url,evidence=row.get('deadline_evidence'),value=row['deadline'])
        anchor(item)
        if 'page' in item:
            facts.append(dict(item,kind='deadline'))
    for i,page in enumerate(pages,1):
        for pattern,kind in ((RELATIVE,'relative_deadline'),(DEGREES,'degree_alternatives'),(MANAGER,'manager')):
            match=pattern.search(page)
            if not match:
                continue
            fact=dict(source=url,page=i,evidence=match[0],kind=kind)
            if pattern is RELATIVE:
                if int(match[1])>23 or int(match[2])>59:
                    continue
                fact.update(days=int(match[3]),anchor='InPA',review_required=True,
                            time=f'{int(match[1]):02}:{match[2]}')
            elif pattern is DEGREES:
                prefix=page[max(0,match.start()-150):match.start()]
                if not re.search(r'(?:titoli di studio|uno dei seguenti titoli): (?:• |a\. )$',prefix,re.I):
                    continue
                options=re.split(r' (?:• ovvero |[b-d]\. )',match[0],flags=re.I)
                if len(options)<2 or not match[0].endswith('.'):
                    continue
                fact.update(operator='OR',options=[v.rstrip(';.') for v in options],review_required=True)
            elif row.get('sector')=='Sanità' and not row.get('positions'):
                row['category']='Dirigente psicologo'
            facts.append(fact)
        if len(facts)>=10:
            break
    if facts:
        row['page_evidence']=facts[:10]


def scoped_requirements(url,layout):
    """Emit only explicit role-specific alternatives and adjacent registration."""
    items=[]
    for number,raw in enumerate(layout.split('\f'),1):
        page=' '.join(raw.split())
        for match in DEGREES.finditer(page):
            prefix=page[max(0,match.start()-220):match.start()]
            scope=re.search(r'\b[A-Z]\) (?P<role>(?:funzionario |dirigente )?psicolog[oa]) '
                            r'è richiesto il possesso di uno dei seguenti titoli di studio: a\. $',prefix,re.I)
            if not scope or not match[0].endswith('.') or ' b. ' not in match[0]:
                continue
            common=dict(source=url,page=number,profile=scope['role'],obligation='mandatory')
            items.append(dict(common,requirement='uno dei seguenti titoli di studio: a. '+match[0],
                              evidence=scope[0]+match[0]))
            registration=re.match(r" e\. È inoltre richiesta (l['’]iscrizione all['’]Albo "
                                  r"professionale degli Psicologi, sezione [AB])\.",page[match.end():],re.I)
            if registration:
                items.append(dict(common,requirement=registration[1],evidence=scope[0]+match[0]+registration[0]))
    return items
