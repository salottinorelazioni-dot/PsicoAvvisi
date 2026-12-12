"""Page-local supporting facts. Never decide admission or compute a deadline."""
import re

RELATIVE = re.compile(
    r'disattivata alle ore (\d{1,2})[.:](\d{2}) del (15|30)[°º] giorno '
    r'successivo alla data di pubblicazione del presente bando su inpa\b', re.I)
HOLIDAY_EXTENSION = re.compile(
    r'\.\s*Qualora detto giorno sia festivo,\s*il termine [èe] prorogato al primo giorno '
    r'successivo non festivo\.',re.I)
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
                extension=HOLIDAY_EXTENSION.match(page[match.end():])
                fact.update(days=int(match[3]),anchor='InPA',review_required=True,
                            time=f'{int(match[1]):02}:{match[2]}')
                if extension:
                    fact['evidence']+=extension[0]
                    fact['holiday_extension']=True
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
    pages=[' '.join(p.split()) for p in layout.split('\f')]
    if items:
        return items
    single=single_position_requirements(url,pages)
    if single:
        return single
    school=school_requirements(url,pages)
    recovered=school_requirements_v2(url,pages)
    known={item['requirement'].casefold() for item in school}
    school.extend(item for item in recovered if item['requirement'].casefold() not in known)
    return school or mobility_requirements(url,pages)


SINGLE_POSITION = re.compile(
    r'\bArt\.\s*1\s+Indizione\s+(?:È|E[’\x27]?) indett[oa] il concorso pubblico,? '
    r'per (?:titoli ed esami|esami|titoli),? per n\.\s*1\s+(?:unità di personale|posto) '
    r'(?:nell[’\x27]|nella\s+|di\s+)(?P<profile>[^.;]{8,180}?)\s+per le esigenze\b', re.I)
SINGLE_REQUIRED = re.compile(
    r'\bRequisiti specifici per l[’\x27]ammissione\s+[^:]{1,250}?'
    r'\brichiesto(?:,\s*a pena di esclusione,)?\s+il possesso dei seguenti requisiti specifici:\s*'
    r'(?:1\)\s*)?Titoli di studio:\s*•\s*$', re.I)


def single_position_requirements(url, pages):
    """Keep separate page anchors for the explicit single position and mandatory OR group."""
    roles=[(number,match) for number,page in enumerate(pages,1)
           for match in SINGLE_POSITION.finditer(page)]
    if len(roles)!=1:
        return []
    profile_page,role=roles[0]
    if not re.search(r'\b(?:psicolog\w*|psicoterap\w*|counsell?ing)\b',role['profile'],re.I):
        return []
    items=[]
    for number,page in enumerate(pages,1):
        for match in DEGREES.finditer(page):
            heading=SINGLE_REQUIRED.search(page[max(0,match.start()-350):match.start()])
            if not heading or not match[0].endswith('.') or '• ovvero ' not in match[0].lower():
                continue
            items.append(dict(source=url,page=number,profile=role['profile'],obligation='mandatory',
                              requirement=match[0],evidence=heading[0]+match[0],
                              profile_page=profile_page,profile_evidence=role[0],scope='single_position'))
    return items if len(items)==1 else []


# Mandatory professional clauses in a single-profile school call. The subject,
# heading and each clause retain independent page anchors.
SCHOOL_PROFILE = re.compile(
    r'\bavviso pubblico per l[’\x27]individuazione di (?:un\s+)?'
    r'professionist[ai]\s+psicolog[oi](?:\s*[-–—]\s*|\s+per\s+(?:il\s+|'
    r'l[’\x27]attivazione e potenziamento del\s+))servizio(?:\s+di)?\s+psicologia scolastica\b',re.I)
SCHOOL_REQUIRED = re.compile(
    r'\bArt\.?\s*\d+\s*[-–—:]?\s*Requisiti di ammissibilit[àa][’\x27]? delle candidature\s+'
    r'Possono partecipare alla selezione di cui al presente Avviso,\s*esclusivamente coloro che siano in '
    r'possesso dei seguenti requisiti:',re.I)
SCHOOL_CLAUSE = re.compile(
    r'(?:Diploma di laurea in psicologia|'
    r'Essere iscritt[oi] da almeno (?:\d{1,2}|uno|due|tre|quattro|cinque|sei|sette|otto|nove|dieci) '
    r'ann[oi] all[’\x27]albo professionale degli Psicologi|'
    r'Essere in regola con il versamento delle quote annuali di iscrizione all[’\x27]Ordine degli Psicologi '
    r'e non risultare sospesi a seguito di provvedimenti deontologici e/o amministrativi|'
    r'Essere titolari di Partita IVA)[.;]?',re.I)
SCHOOL_LIST_MARKER = re.compile(r'(?<!\S)[−•–-]\s+')


def school_requirements(url,pages):
    if not pages:
        return []
    roles=list(SCHOOL_PROFILE.finditer(pages[0]))
    if len(roles)!=1:
        return []
    role=roles[0]
    starts=[]
    offset=0
    for page in pages:
        starts.append((offset,offset+len(page)))
        offset+=len(page)+1
    text=' '.join(pages)
    headings=list(SCHOOL_REQUIRED.finditer(text))
    if len(headings)!=1:
        return []
    heading=headings[0]
    # Require the mandatory list to terminate at a following article, not a
    # table of scored titles or an attached application form.
    following=re.search(r'\bArt\.?\s*\d+\s*[-–—:(]?\s*[A-ZÀ]',text[heading.end():heading.end()+6000],re.I)
    if not following:
        return []
    end=heading.end()+following.start()
    def locate(start,stop):
        return next((i for i,(lo,hi) in enumerate(starts,1) if lo<=start<stop<=hi),None)
    section_page=locate(heading.start(),heading.end())
    if not section_page:
        return []
    markers=list(SCHOOL_LIST_MARKER.finditer(text,heading.end(),end))
    items=[]
    for index,marker in enumerate(markers):
        stop=markers[index+1].start() if index+1<len(markers) else end
        raw=text[marker.end():stop].strip()
        if not SCHOOL_CLAUSE.fullmatch(raw):
            continue
        page=locate(marker.end(),marker.end()+len(raw))
        if not page:
            continue
        items.append(dict(source=url,page=page,profile='psicologo',obligation='mandatory',
                          requirement=raw,evidence=raw,scope='school_mandatory',
                          profile_page=1,profile_evidence=role[0],
                          section_page=section_page,section_evidence=heading[0]))
    return items


MOBILITY_SECTION = re.compile(
    r'è richiesto il possesso dei seguenti requisiti di ammissione: '
    r'(?P<list>a\) essere dipendenti [^;]{1,310}nel profilo di (?P<role>Dirigente Psicologo)'
    r'[^;]{0,90}; (?:[b-z]\) [^;]{1,450}; ){1,15})'
    r'(?P<boundary>[a-z]\) (?:preventivo )?nulla osta\b|Requisiti preferenziali\b)', re.I)


def mobility_requirements(url,pages):
    """Stop before transfer consent. Only project complete, contiguous clauses."""
    sections=[(n,m) for n,page in enumerate(pages,1) for m in MOBILITY_SECTION.finditer(page)]
    if len(sections)!=1:
        return []
    number,match=sections[0]
    clauses=match['list'].rstrip('; ').split('; ')
    if any(not clause.lower().startswith(chr(97+i)+') ') for i,clause in enumerate(clauses)):
        return []
    if re.search(r'\b(?:salvo|deroga|facoltativ\w*|preferenzi\w*|nulla osta|in alternativa|oppure)\b',
                 match['list'],re.I):
        return []
    return [dict(source=url,page=number,profile=match['role'],obligation='mandatory',
                 requirement=clause[3:],scope='mobility',evidence=match[0])
            for clause in clauses if re.match(
                r'(?:essere (?:dipendenti|in possesso|iscritt[oaie])|aver superato|non aver(?:e)?|avere la piena)\b',
                clause[3:],re.I)]

# Separate the article heading, explicit admission sentence and professional
# clauses. Page breaks and repeated page headers must not erase the scope.
SCHOOL_PROFILE_PREAMBLE = re.compile(
    r'\bconsiderat[oa] la necessit[àa] di individuare (?:con urgenza )?un professionista psicologo '
    r'per fornire supporto psicologico\b[^;]{0,650}?\bEMANA\s+'
    r'(?:IL SEGUENTE )?AVVISO (?:INTERNO\s*/\s*ESTERNO|PUBBLICO)\b',re.I)
SCHOOL_HEADING_V2 = re.compile(
    r'\bArt\.?\s*\d+\s*[-–—:(]?\s*Requisiti (?:di ammissibilit[àa][’\x27]? delle candidature|'
    r'e competenze|di ammissione|di accesso)\b',re.I)
SCHOOL_INTRO_V2 = re.compile(
    r'\bPossono partecipare alla selezione di cui al presente Avviso,?\s*'
    r'esclusivamente coloro che siano in possesso dei seguenti requisiti:',re.I)
SCHOOL_CLAUSE_V2 = re.compile(
    r'(?:(?:Diploma di )?laurea(?: magistrale| specialistica| magistrale/specialistica)? in psicologia'
    r'(?: e (?:documentata )?iscrizione all[’\x27]albo (?:professionale )?degli psicologi)?|'
    r'(?:Essere iscritt[oi] da almeno (?:\d{1,2}|uno|due|tre|quattro|cinque|sei|sette|otto|nove|dieci) '
    r'ann[oi] all[’\x27]albo professionale degli Psicologi)|'
    r'Essere in regola con il versamento delle quote annuali di iscrizione all[’\x27]Ordine degli Psicologi '
    r'e non risultare sospesi a seguito di provvedimenti deontologici e/o amministrativi|'
    r'Essere titolari di Partita IVA|'
    r'Possesso (?:di )?partita IVA \(se Associazione o Societ[àa]/Ente\) oppure lavoratore autonomo abituale|'
    r'Esperienz[ae] (?:di lavoro nell[’\x27]ambito della psicologia scolastica|'
    r'nel supporto a (?:bambini in difficolt[àa] di apprendimento e/o in situazione di disagio|'
    r'contesti familiari in difficolt[àa])|'
    r'professionale documentata in ambito scolastico)|'
    r'(?:Possesso di (?:una )?|Essere in possesso di (?:una )?)?polizza (?:R\.?C\.?|RC) professionale (?:valida|in corso di validit[àa]))[.;]',re.I)
SCHOOL_END_V2 = re.compile(
    r'\bART\.?\s*\d+\s*(?:[-–—:(]\s*|\s+)[A-ZÀ][A-ZÀ \x27’]{5,}')
SCHOOL_UNCERTAIN_V2 = re.compile(
    r'^\s*(?:oppure|ovvero|o in alternativa|in alternativa|salvo|a meno che|preferibilmente|'
    r'costituisce titolo preferenziale|(?:max\s+)?punti\b)',re.I)


def school_requirements_v2(url,pages):
    """Recover bounded single-profile professional facts, never infer eligibility."""
    if not pages:
        return []
    roles=list(SCHOOL_PROFILE.finditer(pages[0])) or list(SCHOOL_PROFILE_PREAMBLE.finditer(pages[0]))
    if len(roles)!=1:
        return []
    role=roles[0]
    # Explicit heading and admission language may be on adjacent pages.
    headings=[(n,m) for n,p in enumerate(pages,1) for m in SCHOOL_HEADING_V2.finditer(p)]
    intros=[(n,m) for n,p in enumerate(pages,1) for m in SCHOOL_INTRO_V2.finditer(p)]
    if len(headings)!=1 or len(intros)!=1:
        return []
    hn,h=headings[0]; sn,s=intros[0]
    if not (hn==sn and 0<=s.start()-h.end()<=120 or
            sn==hn+1 and len(pages[hn-1])-h.end()<=180 and s.start()<=350):
        return []
    # Stop at the next numbered article or explicit preferred/scored section.
    # Require a boundary rather than treating an incomplete PDF as a list.
    parts=[]
    closed=False
    for n in range(sn,min(len(pages),sn+4)+1):
        p=pages[n-1]
        start=s.end() if n==sn else 0
        ends=[m.start() for m in SCHOOL_END_V2.finditer(p,start)]
        if ends:
            end=min(ends)
            closed=True
        else:
            end=len(p)
        parts.append((n,p[start:end]))
        if closed:
            break
    if not closed:
        return []
    items=[]
    for n,body in parts:
        for marker in SCHOOL_LIST_MARKER.finditer(body):
            match=SCHOOL_CLAUSE_V2.match(body,marker.end())
            if not match:
                continue
            tail=body[match.end():]
            # Do not silently drop a continuation or alternative group.
            if SCHOOL_UNCERTAIN_V2.match(tail):
                continue
            # A section may include administrative prose and page headers
            # after a complete, explicitly terminated list item.
            items.append(dict(source=url,page=n,profile='psicologo',obligation='mandatory',
                requirement=match[0],evidence=match[0],scope='school_mandatory_v2',
                profile_page=1,profile_evidence=role[0],heading_page=hn,heading_evidence=h[0],
                section_page=sn,section_evidence=s[0]))
    return items
