"""Application deadline verification; discovery date is never publication date."""
import re
from datetime import date,timedelta
from urllib.parse import urlsplit,unquote
from dedup import primary_document,url_key
MONTHS={x:i+1 for i,x in enumerate('gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split())}
DATE=r'(?P<day>\d{1,2})(?:\s*[./-]\s*(?P<month>\d{1,2})\s*[./-]\s*|\s+(?P<word>'+'|'.join(MONTHS)+r')\s+)(?P<year>20\d{2})(?!\d)'
APPLICATION=r'(?:domand[ae](?:\s+di\s+(?:partecipazione|ammissione))?|candidatur[ae]|istanz[ae](?:\s+di\s+partecipazione)?|richiest[ae]\s+di\s+partecipazione)'
# No generic "scadenza" or "termine" labels: publication end dates and contract durations are not application deadlines.
ANCHOR=r'(?:'+APPLICATION+r'[^;]{0,240}?\b(?:entro(?:\s+e\s+non\s+oltre)?|non\s+oltre)|(?:termine(?:\s+ultimo|\s+perentorio)?|scadenza)\s+(?:per\s+la\s+presentazione\s+(?:delle|della)\s+'+APPLICATION+r'|(?:del|della|delle)\s+(?:bando|'+APPLICATION+r')))'
QUAL=r'\s*[:\-]?\s*(?:(?:il|giorno|del|le|alle|entro)\s+)*(?:(?:le\s+)?ore\s+\d{1,2}[:.]\d{2}\s*(?:del|di|il|giorno)?\s*)?'
PAT=re.compile(ANCHOR+QUAL+DATE,re.I)
INPA_CLOSE=re.compile(r'^data chiusura candidature:\s*'+DATE+r'(?:\s+\d{1,2}:\d{2})?$',re.I)
def deadline(body):
    text=re.sub(r'\s+',' ',body or '').strip().lower()
    dates={}
    inpa_field=INPA_CLOSE.fullmatch(text)
    for m in ([inpa_field] if inpa_field else PAT.finditer(text)):
        try:
            d=date(int(m['year']),int(m['month']) if m['month'] else MONTHS[m['word']],int(m['day']))
            dates[d.isoformat()]=m[0][:280]
        except ValueError: pass
    # Relative deadlines only when an explicit publication date occurs in the same notice.
    if not dates:
        pub=re.compile(r'\b(?:pubblicat[oa]|data\s+di\s+pubblicazione|pubblicazione\s+in\s+data)\s*(?:il|in\s+data|del|:)?\s*'+DATE,re.I)
        publications=set()
        for m in pub.finditer(text):
            try: publications.add(date(int(m['year']),int(m['month']) if m['month'] else MONTHS[m['word']],int(m['day'])))
            except ValueError: pass
        rel=re.compile(APPLICATION+r'[^;]{0,180}?\bentro\s+(?:e\s+non\s+oltre\s+)?(\d{1,2})\s+giorni\s+(?:dalla|dalla\s+data\s+di|dalla\s+data\s+della)\s*pubblicazione',re.I)
        if len(publications)==1:
            for m in rel.finditer(text):
                days=int(m[1])
                if 1<=days<=90 and not re.search(r'giorni\s+lavorativi',m[0]):
                    d=next(iter(publications))
                    dates[(d+timedelta(days=days)).isoformat()]=m[0]+'; pubblicazione esplicita: '+d.isoformat()
    return next(iter(dates.items())) if len(dates)==1 else (None,None)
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
def verify(row,parts,official_article=None):
    # Only the original notice or its identified principal document; generic annexes are excluded.
    allowed={url_key(row.get('url','')),url_key(primary_document(row)),url_key(official_article)}
    allowed.discard('')
    matches={}
    for url,body in parts:
        if url_key(url) not in allowed: continue
        d,e=deadline(body)
        if d: matches[d]=(e,url)
    row['validity_version']=2
    row['publication_year_hint']=publication_hint(row)
    if len(matches)==1:
        d,(e,url)=next(iter(matches.items()))
        row.update(deadline=d,deadline_evidence=e,deadline_source=url)
    else:
        row.update(deadline=None,deadline_evidence=None,deadline_source=None)
    return row
def set_status(row,today,seen):
    d=row.get('deadline')
    if d and d<today: status='scaduto'
    elif row.get('validity_version')!=2 or not d or not row.get('deadline_source') or not row.get('deadline_evidence'): status='scadenza da verificare'
    elif row.get('last_seen')!=seen: status='da ricontrollare'
    else: status='scadenza rilevata'
    row['status']=status
    return row
