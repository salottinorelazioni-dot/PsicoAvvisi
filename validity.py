"""Application deadline verification; discovery date is never publication date."""
import json
import re
from datetime import date,timedelta
from urllib.parse import urlsplit,unquote
from dedup import primary_document,url_key
MONTHS={x:i+1 for i,x in enumerate('gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split())}
DATE=r'(?P<day>\d{1,2})(?:\s*[./-]\s*(?P<month>\d{1,2})\s*[./-]\s*|\s+(?P<word>'+'|'.join(MONTHS)+r')\s+)(?P<year>20\d{2}|\d{2})(?!\d)'
APPLICATION=r'(?:domand[ae](?:\s+di\s+(?:partecipazione|ammissione))?|candidatur[ae]|istanz[ae](?:\s+di\s+partecipazione)?|richiest[ae]\s+di\s+partecipazione)'
# No generic "scadenza" or "termine" labels: publication end dates and contract durations are not application deadlines.
SAME_SECTION=r'(?:(?!(?:[.!?]\s+(?:art\.|articolo)\s*\d|\b(?:art\.|articolo)\s*\d+\s*[-–—:]))[^;])'
ANCHOR=r'(?:'+APPLICATION+SAME_SECTION+r'{0,240}?\b(?:entro(?:\s+e\s+non\s+oltre)?|non\s+oltre)|(?:termine(?:\s+ultimo|\s+perentorio)?|scadenza)\s+(?:per\s+la\s+presentazione\s+(?:delle|della)\s+'+APPLICATION+r'|(?:del|della|delle)\s+(?:bando|'+APPLICATION+r')))'
CLOCK_HOUR=r'[01]?\d|2[0-3]'
CLOCK_MINUTE=r'[0-5]\d'
CLOCK=rf'(?:(?:{CLOCK_HOUR})\s*[:.,]\s*(?:{CLOCK_MINUTE})|24\s*[:.,]\s*00)(?!\d)'
TIME_MENTION=rf'\b(?:alle\s+(?:ore\s+)?|(?:ore|h)\s+)({CLOCK_HOUR})\s*[:.,]\s*({CLOCK_MINUTE})\b'
DAY_WORDS=r'(?:(?:il|giorno|del|di|le|alle|entro)\s+)*'
CLOCK_TO_DATE=rf'(?:(?:ore|h)\s+(?:{CLOCK}\s*{DAY_WORDS}|(?:{CLOCK_HOUR})\s+{DAY_WORDS}(?:del|di|il|giorno)\s+{DAY_WORDS}))?'
QUAL=rf'\s*[:\-]?\s*{DAY_WORDS}{CLOCK_TO_DATE}'
PAT=re.compile(ANCHOR+QUAL+DATE,re.I)
APPLICATION_CLOSE=re.compile(
    r'\b(?:scadenza\s+(?:per\s+)?(?:invio|presentazione)|termin[ei]\s+(?:di|per\s+la)\s+presentazione)\s+(?:dell[ae]\s+)?'+APPLICATION
    +QUAL+r'(?:(?:il\s+)?termine\s+perentorio\s+(?:del\s+giorno\s+)?)?'+DATE,re.I,
)
SUBMITTED=re.compile(
    rf'\b{APPLICATION}\s*,?\s+(?:redatt[ae]|compilat[ae]|corredat[ae]){SAME_SECTION}{{0,550}}?'
    rf'\b(?:devono|dovrann[oa]|dovrà)\s+(?:pervenire|essere\s+(?:presentat[ae]|inviat[ae]|consegnat[ae]))'
    rf'{SAME_SECTION}{{0,250}}?\b(?:entro(?:\s+e\s+non\s+oltre)?|non\s+oltre){QUAL}{DATE}',re.I,
)
APPLICANT_SUBMISSION=re.compile(
    rf'\b(?:tutti\s+)?(?:gli interessati|i candidati|gli aspiranti)\s+(?:devono|dovranno)\s+'
    rf'(?:far\s+pervenire|consegnare|trasmettere|inviare|presentare){SAME_SECTION}{{0,150}}?'
    rf'\b(?:entro(?:\s+e\s+non\s+oltre)?|non\s+oltre){QUAL}{DATE}'
    rf'(?={SAME_SECTION}{{0,190}}?\b(?:candidatur[ae]|(?:istanz[ae]|domand[ae])\s+(?:di\s+(?:partecipazione|ammissione)|per\s+il\s+conferimento))\b)',re.I,
)
AVAILABILITY_CLOSE=re.compile(r'\bdevono presentare,?\s+perentoriamente,?\s+dal\s+\d{1,2}(?:\s+[a-zà]+(?:\s+20\d{2})?)?\s+al\s+'+DATE+r'\s+inclus[oi]\s+comunicazione di disponibilit[àa]',re.I)
BURC_PUBLICATION=re.compile(r'\bn\.\s*\d{1,3}\s+del\s+'+DATE,re.I)
ORDINALS={'decimo':10,'quindicesimo':15,'ventesimo':20,'trentesimo':30,'quarantacinquesimo':45,'sessantesimo':60}
BURC_RELATIVE=re.compile(
    r'(?:\bentro(?: e non oltre)?\s+(?:il\s+)?|\bdisattivat[ao]\s+alle ore\s+\d{1,2}[:.]\d{2}\s+del\s+)'
    r'(?P<ordinal>\d{1,2}\s*[°º]|'+ '|'.join(ORDINALS)+r')\s+giorno successivo '
    r'(?:alla data di|dalla) pubblicazione.{0,70}?\b(?:sul|nel)\s+(?:burc|bollettino ufficiale)',re.I,
)

def parsed_date(match):
    year=int(match['year'])
    if len(match['year'])==2:
        if not match['month']: raise ValueError('Anno abbreviato senza data numerica')
        year+=2000
    return date(year,int(match['month']) if match['month'] else MONTHS[match['word'].lower()],int(match['day']))


APPLICATION_SECTION=re.compile(r'\b(?:art(?:icolo)?\.?\s*\d+\s*[-–—:.]?\s*)?(?:modalit[aà]\s+(?:di|per\s+la)\s+)?presentazione\s+(?:dell[ae]\s+|dell[’\x27]\s*)?(?:domand[ae]|candidatur[ae]|istanz[ae])\b|\bmodalit[aà]\s+(?:di\s+)?(?:candidatura|reclutamento)\b',re.I)
NEXT_ARTICLE=re.compile(r'\b(?:art\.|articolo)\s*\d+\s*[-–—:.]?\s*(?=[a-zà])',re.I)
SECTION_SUBMISSION=re.compile(r'\b(?:far\s+pervenire|presentar\w*|trasmetter\w*|inviar\w*|consegnar\w*|pervenire|essere\s+inviat\w*)'+SAME_SECTION+r'{0,220}?\b(?:entro(?:\s+e\s+non\s+oltre)?|non\s+oltre)'+QUAL+DATE,re.I)
PROTOCOL=re.compile(r'\b(?:prot(?:ocollo)?\.?|registro\s+protocollo)\s*(?:n\.?\s*)?[-–]?\s*\d[\w./-]*(?:\s+[\w./-]+){0,5}?\s*(?:del|[-–])\s*'+DATE,re.I)
def protocol_evidence(body):
    """The issuing header, not dates in recitals or project codes."""
    head=re.split(r'\b(?:oggetto|il dirigente scolastico|considerato|visto|vista)\b',body or '',maxsplit=1,flags=re.I)[0][:2200]
    head=' '.join(head.split())
    matches={}
    for m in PROTOCOL.finditer(head):
        try: matches[parsed_date(m).isoformat()]=m[0]
        except ValueError: continue
    return next(iter(matches.items())) if len(matches)==1 else (None,None)

INPA_CLOSE=re.compile(r'^data chiusura candidature:\s*'+DATE+r'(?:\s+\d{1,2}:\d{2})?$',re.I)
def deadline_candidates(body,official_burc=False):
    text=re.sub(r'\s+',' ',body or '').strip().lower()
    dates={}
    inpa_field=INPA_CLOSE.fullmatch(text)
    absolute=[match for pattern in (PAT,APPLICATION_CLOSE,SUBMITTED,APPLICANT_SUBMISSION,AVAILABILITY_CLOSE)
              for match in pattern.finditer(text)]
    # Search application sections in addition to standalone phrases. Never use
    # a date without a submission verb and a deadline connector.
    for section in APPLICATION_SECTION.finditer(text):
        segment=text[section.end():section.end()+1400]
        segment=NEXT_ARTICLE.split(segment,maxsplit=1)[0]
        absolute.extend(SECTION_SUBMISSION.finditer(segment))
    for m in ([inpa_field] if inpa_field else absolute):
        try:
            d=parsed_date(m)
            tail=m.string[m.end():]
            hour=re.match(rf'(?:\s*,)?\s+(?:(?:alle\s+(?:ore\s+)?|(?:ore|h)\s+){CLOCK}|(?:{CLOCK_HOUR}):{CLOCK_MINUTE})\b',tail,re.I)
            evidence=m[0]+(hour[0] if hour else '')
            if len(evidence)>280:
                evidence=evidence[:85].rsplit(' ',1)[0]+' … '+evidence[-170:].split(' ',1)[-1]
            dates[d.isoformat()]=evidence
        except ValueError: pass
    # Relative deadlines only when an explicit publication date occurs in the same notice.
    if not dates:
        pub=re.compile(r'\b(?:pubblicat[oa]|data\s+di\s+pubblicazione|pubblicazione\s+in\s+data)\s*(?:il|in\s+data|del|:)?\s*'+DATE,re.I)
        publications=set()
        for m in pub.finditer(text):
            try: publications.add(date(int(m['year']),int(m['month']) if m['month'] else MONTHS[m['word']],int(m['day'])))
            except ValueError: pass
        rel=re.compile(APPLICATION+SAME_SECTION+r'{0,180}?\bentro\s+(?:e\s+non\s+oltre\s+)?(\d{1,2})\s+giorni\s+(?:dalla|dalla\s+data\s+di|dalla\s+data\s+della)\s*pubblicazione',re.I)
        ordinal_rel=re.compile(APPLICATION+SAME_SECTION+r'{0,180}?\bentro\s+(?:e\s+non\s+oltre\s+)?(?:le\s+ore\s+(?:'+CLOCK+r'|(?:'+CLOCK_HOUR+r'))\s+)?(?:del\s+|il\s+)?(?P<ordinal>\d{1,2}\s*[°º]|'+ '|'.join(ORDINALS)+r')\s+giorno\s+(?:successivo\s+)?dalla\s+pubblicazione\b',re.I)
        if len(publications)==1:
            for m in ordinal_rel.finditer(text):
                value=m['ordinal']
                days=ORDINALS.get(value) if value.isalpha() else int(re.match(r'\d+',value)[0])
                if 1<=days<=90:
                    d=next(iter(publications))
                    dates[(d+timedelta(days=days)).isoformat()]=m[0]+'; pubblicazione esplicita: '+d.isoformat()
            for m in rel.finditer(text):
                days=int(m[1])
                if 1<=days<=90 and not re.search(r'giorni\s+lavorativi',m[0]):
                    d=next(iter(publications))
                    dates[(d+timedelta(days=days)).isoformat()]=m[0]+'; pubblicazione esplicita: '+d.isoformat()
    if official_burc:
        publications={}
        for match in BURC_PUBLICATION.finditer(text):
            try:
                publications[parsed_date(match)]=match[0]
            except ValueError:
                continue
        if len(publications)==1:
            published,evidence=next(iter(publications.items()))
            for match in BURC_RELATIVE.finditer(text):
                value=match['ordinal']
                days=ORDINALS.get(value) if value.isalpha() else int(re.match(r'\d+',value)[0])
                # This expression explicitly counts calendar days following publication.
                if 1<=days<=90:
                    limit=published+timedelta(days=days)
                    dates.setdefault(limit.isoformat(),f'{match[0]}; {evidence}')
    return dates

def deadline(body):
    dates=deadline_candidates(body)
    return next(iter(dates.items())) if len(dates)==1 else (None,None)

def application_time(evidence):
    if not evidence:
        return None
    times = {f'{int(match[1]):02d}:{match[2]}' for match in re.finditer(TIME_MENTION,evidence,re.I)}
    if re.search(r'\b(?:alle\s+(?:ore\s+)?|(?:ore|h)\s+)24\s*[:.,]\s*00\b',evidence,re.I) or re.search(r'20\d{2}(?:\s*,)?\s+24:00$',evidence):
        times.add('24:00')
    whole_hour=re.search(rf'\b(?:ore|h)\s+({CLOCK_HOUR})\s+{DAY_WORDS}(?:del|di|il|giorno)\s+{DAY_WORDS}{DATE}',evidence,re.I)
    if whole_hour:
        times.add(f'{int(whole_hour[1]):02d}:00')
    inpa_time = re.fullmatch(rf'data chiusura candidature: .+ ({CLOCK_HOUR}):({CLOCK_MINUTE})',evidence,re.I)
    if inpa_time:
        times.add(f'{int(inpa_time[1]):02d}:{inpa_time[2]}')
    elif not times:
        after_date = re.search(rf'20\d{{2}}(?:\s*,)?\s+({CLOCK_HOUR}):({CLOCK_MINUTE})$',evidence)
        if after_date:
            times.add(f'{int(after_date[1]):02d}:{after_date[2]}')
    return next(iter(times)) if len(times)==1 else None


def apply_reviewed_deadlines(rows, today, path):
    """Reuse documented historical dates where a crawler cannot read the original."""
    reviews = json.loads(path.read_text(encoding='utf-8'))
    reviewed = {(item['source_id'],url_key(item['url'])):item for item in reviews}
    applied = 0
    for row in rows:
        item = reviewed.get((row.get('source_id'),url_key(row.get('url'))))
        if not item:
            item=next((reviewed.get((row.get('source_id'),url_key(u))) for u in row.get('alternate_urls',[]) if reviewed.get((row.get('source_id'),url_key(u)))),None)
        if item and item.get('health_review'):
            review=item['health_review']
            row['health_review']={**review,'evidence':item['evidence'],'source':item['url']}
            closing=review.get('deadline')
            if closing and closing<today and not row.get('deadline') and not row.get('deadline_conflicts') and not row.get('positions') and not row.get('replaced_by') and not row.get('portal_status'):
                row.update(deadline=closing,deadline_evidence=item['evidence'],deadline_source=item['url'],validity_version=2)
                applied+=1
            continue
        if item and item.get('manual_outcome'):
            if not row.get('replaced_by') and not row.get('portal_status') and not row.get('deadline_conflicts') and not row.get('positions') and not (row.get('deadline') and row['deadline']>=today):
                row['manual_review']={key:item[key] for key in ('manual_outcome','reviewed_on','section','evidence','protocol_date','deadline_year') if key in item}
                if item.get('protocol_date'):
                    row['protocol_evidence']={'value':item['protocol_date'],'evidence':item.get('protocol_text',item['evidence']),'source':item['url']}
                if item.get('restricted'):
                    row.setdefault('document_evidence',{})['external_access']={'value':'restricted','evidence':item['restricted'],'source':item['url']}
                if item.get('hourly_amount') and not row.get('hourly_rates'):
                    row['hourly_rates']=[{'amount':item['hourly_amount'],'currency':'EUR','basis':None,'kind':'indicato','source':item['url'],'evidence':item['hourly_evidence']}]
            else:
                row.pop('manual_review',None)
            if not item.get('exact_deadline'):
                continue
        if (not item or row.get('deadline') or row.get('deadline_conflicts') or row.get('positions')
                or row.get('replaced_by') or row.get('portal_status')):
            continue
        closing, evidence = deadline(item['evidence'])
        if not closing or closing>=today:
            continue
        document=item.get('document_url',item['url'])
        if url_key(document)!=url_key(row['url']) and url_key(document)!=url_key(primary_document(row)):
            continue
        review={'section':item['section'],'publication_url':item['publication_url']}
        if item.get('page'):
            review['page']=item['page']
        row.update(deadline=closing, deadline_evidence=evidence, deadline_source=document,
                   validity_version=2, deadline_review=review)
        row.setdefault('notice_details',{})['deadline_time'] = application_time(evidence)
        applied += 1
    return applied


def publication_hint(row):
    # Only a dated URL or an explicitly dated title is a hint, not proof of publication.
    title=row.get('title','')
    years=[]
    m=re.match(r'^\s*(20\d{2})\s+\d{1,2}\s+[a-zà]+|^\s*\d{1,2}\s+[a-zà]+\s+(20\d{2})\b',title,re.I)
    if m: years.append(int(m[1] or m[2]))
    m=re.search(r'ann[oi]\s+scolastic[oi]\s+(20\d{2})\s*[/–-]\s*(20\d{2})',title,re.I)
    if m: years.append(int(m[2]))
    for u in [row.get('url',''),primary_document(row)]:
        path=unquote(urlsplit(u).path)
        m=re.search(r'/wp-content/uploads/(20\d{2})/(?:0[1-9]|1[0-2])/',path)
        if m: years.append(int(m[1]))
        m=re.search(r'/(20\d{2})[-_](20\d{2})/',path)
        if m: years.append(int(m[2]))
    return min(years) if years else None

# Hospital notice pages and the signed notice are complementary sources.
HOSPITAL_PORTAL=re.compile(r'\bscade\s+il\s*'+DATE,re.I)
HOSPITAL_HEADER=re.compile(r'\bdata\s+di\s+scadenza\s*:\s*'+DATE,re.I)
RELATA_CLOSE=re.compile(r'\bscadenza\s+per\s+la\s+presentazione\s+delle\s+domande\s+di\s+partecipazione\s+[èe]\s+fissata\s+per\s+il\s+giorno\s+'+DATE,re.I)
HOSPITAL_PUB=re.compile(r'\b(?:pubblicat[oa]\s+(?:sul\s+sito\s+web\s+aziendale\s+(?:https?://)?www\.[\w.-]+\s+in\s+data\s+|il\s+|in\s+data\s+)|data\s+di\s+pubblicazione\s*:\s*)'+DATE,re.I)
HOSPITAL_REL=re.compile(r'\b(?:entro(?:\s+le\s+ore\s+\d{1,2}[:.]\d{2}(?:\s+e\s+59[’\x27″]*)?\s+del)?\s+(?:il\s+)?|disattivat[ao]\s+alle\s+ore\s+\d{1,2}[:.]\d{2}\s+del\s+)(?P<count>\d{1,2}\s*[°º]|'+ '|'.join(ORDINALS)+r')\s+giorno\s+(?:successivo\s+(?:a\s+quello\s+(?:di|della\s+data\s+di)|alla\s+data\s+di|dalla)|dalla\s+data\s+di)\s+pubblicazione\b',re.I)
def hospital_deadlines(parts):
    """Only trusted parts of the same hospital notice. Explicit dates prevail
    over computed estimates when a non-working-day extension is mentioned."""
    explicit={}; pubs={}; relative=[]
    for url,body in parts:
        text=' '.join((body or '').split())
        for pattern in (HOSPITAL_PORTAL,HOSPITAL_HEADER,RELATA_CLOSE):
            for m in pattern.finditer(text):
                try:
                    tail=re.match(r'\s+alle\s+(?:ore\s+)?\d{1,2}:\d{2}',text[m.end():],re.I)
                    explicit[parsed_date(m).isoformat()]=(m[0]+(tail[0] if tail else ''),url)
                except ValueError: pass
        for m in HOSPITAL_PUB.finditer(text):
            try: pubs[parsed_date(m)]=m[0]
            except ValueError: pass
        for m in HOSPITAL_REL.finditer(text):
            relative.append((url,m,text))
    if explicit: return explicit
    if len(pubs)!=1: return {}
    published,pubtext=next(iter(pubs.items()))
    computed={}
    for url,m,body in relative:
        value=m['count'].strip().lower()
        n=ORDINALS.get(value) if value.isalpha() else int(re.match(r'\d+',value)[0])
        if not n or not 1<=n<=90: continue
        closing=published+timedelta(days=n)
        # Without an explicit date, extensions requiring a holiday calendar
        # are not asserted as verified when the clause may affect the date.
        if re.search(r'(?:festiv[oa]|non lavorativo).{0,100}prorogat',body,re.I):
            continue
        computed[closing.isoformat()]=(m[0]+'; '+pubtext,url)
    return computed

def health_category(row):
    title=row.get('title','')
    review=row.get('health_review',{})
    if review.get('dirigente') or re.search(r'\bdirigent[ei]\s+(?:sanitar[ioae]+\s+)?psicolog[oaie]\b',title,re.I):
        row['category']='Dirigente psicologo'
    if row.get('sector')=='Sanità':
        procedure=review.get('procedure')
        if not procedure:
            for pattern,label in ((r'\bstabilizzazion|\bsuperamento del precariato','Stabilizzazione'),(r'\bmobilit[aà]','Mobilità'),(r'\bbors[ae]\s+di\s+studio','Borsa di studio'),(r'\bincaric\w*\s+professional','Incarico professionale'),(r'\bconcors|\bdirigent','Concorso')):
                if re.search(pattern,title,re.I):
                    procedure=label; break
        if procedure: row['procedure_type']=procedure
    return row

def verify(row,parts,official_article=None):
    # Only the original notice or its identified principal document; generic annexes are excluded.
    allowed={url_key(row.get('url','')),url_key(primary_document(row)),url_key(official_article)}
    allowed.discard('')
    matches={}
    protocols={}
    consulted=set()
    for url,body in parts:
        if url_key(url) not in allowed or not body.strip(): continue
        consulted.add(url_key(url))
        protocol,quote=protocol_evidence(body)
        if protocol:
            protocols[protocol]={'value':protocol,'evidence':quote,'source':url}
        is_burc=url_key(url)==url_key(primary_document(row)) and bool(
            re.search(r'\b(?:fonte\s*:\s*)?https?://(?:www\.)?burc\.regione\.campania\.it\b',body,re.I))
        for d,e in deadline_candidates(body,official_burc=is_burc).items():
            matches[d]=(e,url)
    if row.get('sector')=='Sanità':
        trusted=[(u,b) for u,b in parts if url_key(u) in allowed]
        matches.update(hospital_deadlines(trusted))
    if len(matches)<2:
        # A partial reread cannot resolve an already documented discrepancy.
        for conflict in row.get('deadline_conflicts',[]):
            matches.setdefault(conflict['date'],(conflict['evidence'],conflict['source']))
    row['validity_version']=2
    row.pop('deadline_conflicts',None)
    if len(matches)>1:
        row['deadline_conflicts']=[{'date':d,'evidence':e,'source':url} for d,(e,url) in sorted(matches.items())]
    row['publication_year_hint']=publication_hint(row)
    if len(protocols)==1:
        row['protocol_evidence']=next(iter(protocols.values()))
    if len(matches)==1:
        d,(e,url)=next(iter(matches.items()))
        row.update(deadline=d,deadline_evidence=e,deadline_source=url)
    else:
        row.update(deadline=None,deadline_evidence=None,deadline_source=None)
    primary = url_key(primary_document(row))
    row['deadline_document_read'] = bool(consulted and (matches or not primary or primary in consulted))
    return row
def semantic_review_current(review, today):
    if review.get('deadline_document_read') is not True:
        return False
    if review.get('deadline'):
        return review['deadline']>=today
    conflicts=review.get('deadline_conflicts') or []
    return not conflicts or any(item['date']>=today for item in conflicts)


def set_status(row,today,seen):
    health_category(row)
    d=row.get('deadline')
    positions=row.get('positions',[])
    position_dates=[p['deadline'] for p in positions if p.get('deadline') and p.get('deadline_evidence') and p.get('source')]
    if row.get('replaced_by'): status='revocato' if row['replaced_by']['type']=='revoca' else 'da ricontrollare'
    elif row.get('portal_status') in ('chiuso','sospeso','revocato','annullato'): status=row['portal_status']
    elif d and d<today: status='scaduto'
    elif row.get('deadline_conflicts'): status='scadenze in conflitto'
    elif row.get('manual_review',{}).get('manual_outcome')=='expired' and not d: status='scaduto'
    elif row.get('manual_review',{}).get('manual_outcome')=='restricted': status='riservato agli interni'
    elif positions and any(date>=today for date in position_dates):
        status='scadenza rilevata' if row.get('last_seen')==seen else 'da ricontrollare'
    elif positions and len(position_dates)==len(positions): status='scaduto'
    elif row.get('sector')=='Scuole' and row.get('document_evidence',{}).get('external_access',{}).get('value')=='restricted': status='riservato agli interni'
    elif not d and row.get('sector')=='Scuole' and row.get('protocol_evidence',{}).get('value','9999') < (date.fromisoformat(today)-timedelta(days=365)).isoformat(): status='storico da verificare'
    elif not d and row.get('health_review',{}).get('reference')=='14717c997ce733c9d62e': status='storico da verificare'
    elif not d and row.get('deadline_document_read') is False: status='documento da acquisire'
    elif row.get('validity_version')!=2 or not d or not row.get('deadline_source') or not row.get('deadline_evidence'): status='scadenza da verificare'
    elif row.get('last_seen')!=seen: status='da ricontrollare'
    else: status='scadenza rilevata'
    row['status']=status
    return row
,evidence):
        # 24:00 denotes the end of the stated calendar day, not its start.
        times.add('24:00')
    whole_hour=re.search(rf'\b(?:ore|h)\s+({CLOCK_HOUR})\s+{DAY_WORDS}(?:del|di|il|giorno)\s+{DAY_WORDS}{DATE}',evidence,re.I)
    if whole_hour:
        times.add(f'{int(whole_hour[1]):02d}:00')
    inpa_time = re.fullmatch(rf'data chiusura candidature: .+ ({CLOCK_HOUR}):({CLOCK_MINUTE})',evidence,re.I)
    if inpa_time:
        times.add(f'{int(inpa_time[1]):02d}:{inpa_time[2]}')
    elif not times:
        after_date = re.search(rf'20\d{{2}}(?:\s*,)?\s+({CLOCK_HOUR}):({CLOCK_MINUTE})$',evidence)
        if after_date:
            times.add(f'{int(after_date[1]):02d}:{after_date[2]}')
    return next(iter(times)) if len(times)==1 else None


def apply_reviewed_deadlines(rows, today, path):
    """Reuse documented historical dates where a crawler cannot read the original."""
    reviews = json.loads(path.read_text(encoding='utf-8'))
    reviewed = {(item['source_id'],url_key(item['url'])):item for item in reviews}
    applied = 0
    for row in rows:
        item = reviewed.get((row.get('source_id'),url_key(row.get('url'))))
        if not item:
            item=next((reviewed.get((row.get('source_id'),url_key(u))) for u in row.get('alternate_urls',[]) if reviewed.get((row.get('source_id'),url_key(u)))),None)
        if item and item.get('health_review'):
            review=item['health_review']
            row['health_review']={**review,'evidence':item['evidence'],'source':item['url']}
            closing=review.get('deadline')
            if closing and closing<today and not row.get('deadline') and not row.get('deadline_conflicts') and not row.get('positions') and not row.get('replaced_by') and not row.get('portal_status'):
                row.update(deadline=closing,deadline_evidence=item['evidence'],deadline_source=item['url'],validity_version=2)
                applied+=1
            continue
        if item and item.get('manual_outcome'):
            if not row.get('replaced_by') and not row.get('portal_status') and not row.get('deadline_conflicts') and not row.get('positions') and not (row.get('deadline') and row['deadline']>=today):
                row['manual_review']={key:item[key] for key in ('manual_outcome','reviewed_on','section','evidence','protocol_date','deadline_year') if key in item}
                if item.get('protocol_date'):
                    row['protocol_evidence']={'value':item['protocol_date'],'evidence':item.get('protocol_text',item['evidence']),'source':item['url']}
                if item.get('restricted'):
                    row.setdefault('document_evidence',{})['external_access']={'value':'restricted','evidence':item['restricted'],'source':item['url']}
                if item.get('hourly_amount') and not row.get('hourly_rates'):
                    row['hourly_rates']=[{'amount':item['hourly_amount'],'currency':'EUR','basis':None,'kind':'indicato','source':item['url'],'evidence':item['hourly_evidence']}]
            else:
                row.pop('manual_review',None)
            if not item.get('exact_deadline'):
                continue
        if (not item or row.get('deadline') or row.get('deadline_conflicts') or row.get('positions')
                or row.get('replaced_by') or row.get('portal_status')):
            continue
        closing, evidence = deadline(item['evidence'])
        if not closing or closing>=today:
            continue
        document=item.get('document_url',item['url'])
        if url_key(document)!=url_key(row['url']) and url_key(document)!=url_key(primary_document(row)):
            continue
        review={'section':item['section'],'publication_url':item['publication_url']}
        if item.get('page'):
            review['page']=item['page']
        row.update(deadline=closing, deadline_evidence=evidence, deadline_source=document,
                   validity_version=2, deadline_review=review)
        row.setdefault('notice_details',{})['deadline_time'] = application_time(evidence)
        applied += 1
    return applied


def publication_hint(row):
    # Only a dated URL or an explicitly dated title is a hint, not proof of publication.
    title=row.get('title','')
    years=[]
    m=re.match(r'^\s*(20\d{2})\s+\d{1,2}\s+[a-zà]+|^\s*\d{1,2}\s+[a-zà]+\s+(20\d{2})\b',title,re.I)
    if m: years.append(int(m[1] or m[2]))
    m=re.search(r'ann[oi]\s+scolastic[oi]\s+(20\d{2})\s*[/–-]\s*(20\d{2})',title,re.I)
    if m: years.append(int(m[2]))
    for u in [row.get('url',''),primary_document(row)]:
        path=unquote(urlsplit(u).path)
        m=re.search(r'/wp-content/uploads/(20\d{2})/(?:0[1-9]|1[0-2])/',path)
        if m: years.append(int(m[1]))
        m=re.search(r'/(20\d{2})[-_](20\d{2})/',path)
        if m: years.append(int(m[2]))
    return min(years) if years else None

# Hospital notice pages and the signed notice are complementary sources.
HOSPITAL_PORTAL=re.compile(r'\bscade\s+il\s*'+DATE,re.I)
HOSPITAL_HEADER=re.compile(r'\bdata\s+di\s+scadenza\s*:\s*'+DATE,re.I)
RELATA_CLOSE=re.compile(r'\bscadenza\s+per\s+la\s+presentazione\s+delle\s+domande\s+di\s+partecipazione\s+[èe]\s+fissata\s+per\s+il\s+giorno\s+'+DATE,re.I)
HOSPITAL_PUB=re.compile(r'\b(?:pubblicat[oa]\s+(?:sul\s+sito\s+web\s+aziendale\s+(?:https?://)?www\.[\w.-]+\s+in\s+data\s+|il\s+|in\s+data\s+)|data\s+di\s+pubblicazione\s*:\s*)'+DATE,re.I)
HOSPITAL_REL=re.compile(r'\b(?:entro(?:\s+le\s+ore\s+\d{1,2}[:.]\d{2}(?:\s+e\s+59[’\x27″]*)?\s+del)?\s+(?:il\s+)?|disattivat[ao]\s+alle\s+ore\s+\d{1,2}[:.]\d{2}\s+del\s+)(?P<count>\d{1,2}\s*[°º]|'+ '|'.join(ORDINALS)+r')\s+giorno\s+(?:successivo\s+(?:a\s+quello\s+(?:di|della\s+data\s+di)|alla\s+data\s+di|dalla)|dalla\s+data\s+di)\s+pubblicazione\b',re.I)
def hospital_deadlines(parts):
    """Only trusted parts of the same hospital notice. Explicit dates prevail
    over computed estimates when a non-working-day extension is mentioned."""
    explicit={}; pubs={}; relative=[]
    for url,body in parts:
        text=' '.join((body or '').split())
        for pattern in (HOSPITAL_PORTAL,HOSPITAL_HEADER,RELATA_CLOSE):
            for m in pattern.finditer(text):
                try:
                    tail=re.match(r'\s+alle\s+(?:ore\s+)?\d{1,2}:\d{2}',text[m.end():],re.I)
                    explicit[parsed_date(m).isoformat()]=(m[0]+(tail[0] if tail else ''),url)
                except ValueError: pass
        for m in HOSPITAL_PUB.finditer(text):
            try: pubs[parsed_date(m)]=m[0]
            except ValueError: pass
        for m in HOSPITAL_REL.finditer(text):
            relative.append((url,m,text))
    if explicit: return explicit
    if len(pubs)!=1: return {}
    published,pubtext=next(iter(pubs.items()))
    computed={}
    for url,m,body in relative:
        value=m['count'].strip().lower()
        n=ORDINALS.get(value) if value.isalpha() else int(re.match(r'\d+',value)[0])
        if not n or not 1<=n<=90: continue
        closing=published+timedelta(days=n)
        # Without an explicit date, extensions requiring a holiday calendar
        # are not asserted as verified when the clause may affect the date.
        if re.search(r'(?:festiv[oa]|non lavorativo).{0,100}prorogat',body,re.I):
            continue
        computed[closing.isoformat()]=(m[0]+'; '+pubtext,url)
    return computed

def health_category(row):
    title=row.get('title','')
    review=row.get('health_review',{})
    if review.get('dirigente') or re.search(r'\bdirigent[ei]\s+(?:sanitar[ioae]+\s+)?psicolog[oaie]\b',title,re.I):
        row['category']='Dirigente psicologo'
    if row.get('sector')=='Sanità':
        procedure=review.get('procedure')
        if not procedure:
            for pattern,label in ((r'\bstabilizzazion|\bsuperamento del precariato','Stabilizzazione'),(r'\bmobilit[aà]','Mobilità'),(r'\bbors[ae]\s+di\s+studio','Borsa di studio'),(r'\bincaric\w*\s+professional','Incarico professionale'),(r'\bconcors|\bdirigent','Concorso')):
                if re.search(pattern,title,re.I):
                    procedure=label; break
        if procedure: row['procedure_type']=procedure
    return row

def verify(row,parts,official_article=None):
    # Only the original notice or its identified principal document; generic annexes are excluded.
    allowed={url_key(row.get('url','')),url_key(primary_document(row)),url_key(official_article)}
    allowed.discard('')
    matches={}
    protocols={}
    consulted=set()
    for url,body in parts:
        if url_key(url) not in allowed or not body.strip(): continue
        consulted.add(url_key(url))
        protocol,quote=protocol_evidence(body)
        if protocol:
            protocols[protocol]={'value':protocol,'evidence':quote,'source':url}
        is_burc=url_key(url)==url_key(primary_document(row)) and bool(
            re.search(r'\b(?:fonte\s*:\s*)?https?://(?:www\.)?burc\.regione\.campania\.it\b',body,re.I))
        for d,e in deadline_candidates(body,official_burc=is_burc).items():
            matches[d]=(e,url)
    if row.get('sector')=='Sanità':
        trusted=[(u,b) for u,b in parts if url_key(u) in allowed]
        matches.update(hospital_deadlines(trusted))
    if len(matches)<2:
        # A partial reread cannot resolve an already documented discrepancy.
        for conflict in row.get('deadline_conflicts',[]):
            matches.setdefault(conflict['date'],(conflict['evidence'],conflict['source']))
    row['validity_version']=2
    row.pop('deadline_conflicts',None)
    if len(matches)>1:
        row['deadline_conflicts']=[{'date':d,'evidence':e,'source':url} for d,(e,url) in sorted(matches.items())]
    row['publication_year_hint']=publication_hint(row)
    if len(protocols)==1:
        row['protocol_evidence']=next(iter(protocols.values()))
    if len(matches)==1:
        d,(e,url)=next(iter(matches.items()))
        row.update(deadline=d,deadline_evidence=e,deadline_source=url)
    else:
        row.update(deadline=None,deadline_evidence=None,deadline_source=None)
    primary = url_key(primary_document(row))
    row['deadline_document_read'] = bool(consulted and (matches or not primary or primary in consulted))
    return row
def semantic_review_current(review, today):
    if review.get('deadline_document_read') is not True:
        return False
    if review.get('deadline'):
        return review['deadline']>=today
    conflicts=review.get('deadline_conflicts') or []
    return not conflicts or any(item['date']>=today for item in conflicts)


def set_status(row,today,seen):
    health_category(row)
    d=row.get('deadline')
    positions=row.get('positions',[])
    position_dates=[p['deadline'] for p in positions if p.get('deadline') and p.get('deadline_evidence') and p.get('source')]
    if row.get('replaced_by'): status='revocato' if row['replaced_by']['type']=='revoca' else 'da ricontrollare'
    elif row.get('portal_status') in ('chiuso','sospeso','revocato','annullato'): status=row['portal_status']
    elif d and d<today: status='scaduto'
    elif row.get('deadline_conflicts'): status='scadenze in conflitto'
    elif row.get('manual_review',{}).get('manual_outcome')=='expired' and not d: status='scaduto'
    elif row.get('manual_review',{}).get('manual_outcome')=='restricted': status='riservato agli interni'
    elif positions and any(date>=today for date in position_dates):
        status='scadenza rilevata' if row.get('last_seen')==seen else 'da ricontrollare'
    elif positions and len(position_dates)==len(positions): status='scaduto'
    elif row.get('sector')=='Scuole' and row.get('document_evidence',{}).get('external_access',{}).get('value')=='restricted': status='riservato agli interni'
    elif not d and row.get('sector')=='Scuole' and row.get('protocol_evidence',{}).get('value','9999') < (date.fromisoformat(today)-timedelta(days=365)).isoformat(): status='storico da verificare'
    elif not d and row.get('health_review',{}).get('reference')=='14717c997ce733c9d62e': status='storico da verificare'
    elif not d and row.get('deadline_document_read') is False: status='documento da acquisire'
    elif row.get('validity_version')!=2 or not d or not row.get('deadline_source') or not row.get('deadline_evidence'): status='scadenza da verificare'
    elif row.get('last_seen')!=seen: status='da ricontrollare'
    else: status='scadenza rilevata'
    row['status']=status
    return row
