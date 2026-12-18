"""Generate a small browsing payload; diagnostics stay in the original archive."""
import json,re
from datetime import date,timedelta,datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from dedup import url_key
from institutional_audit import audit,load_audit
from institutional_monitor import latest as latest_monitor,compare as compare_monitor

def _iso_day(value):
    try:return date.fromisoformat(value)
    except (TypeError,ValueError):return None

def _official_inpa_url(value):
    try:p=urlsplit(value or '')
    except (TypeError,ValueError):return False
    identifier=parse_qs(p.query).get('concorso_id',[])
    return (p.scheme=='https' and p.netloc=='www.inpa.gov.it'
            and p.path=='/bandi-e-avvisi/dettaglio-bando-avviso/'
            and len(identifier)==1 and bool(re.fullmatch(r'[a-zA-Z0-9]{16,64}',identifier[0])))

def review_leads(data,today):
    """Expose only recent credible leads separately, never create notice rows."""
    known={url_key(url) for row in data.get('notices',[])
           for url in [row.get('url'),*row.get('alternate_urls',[])]}
    result={}
    for source in data.get('sources',[]):
        if source.get('id')!='inpa':continue
        for lead in source.get('inpa_unresolved',[]):
            priority=lead.get('priority')
            # Only direct or thematic leads; generic heterogeneous jobs remain
            # in diagnostic backlog until there is stronger evidence.
            if priority not in (0,1) or lead.get('portal_open') is not True:continue
            closing=_iso_day(lead.get('deadline'));checked=_iso_day(lead.get('last_checked'))
            url=lead.get('url')
            if not (closing and checked and closing>=today and today-timedelta(days=1)<=checked<=today
                    and _official_inpa_url(url) and url_key(url) not in known):continue
            row={k:lead[k] for k in ('url','title','entity','province','deadline','deadline_time','last_checked',
                                     'priority','priority_reason','reason','issuer_url') if k in lead}
            row['sector']='Enti pubblici'
            result[url_key(url)]=row
    return sorted(result.values(),key=lambda x:(x['priority'],x['deadline']))[:30]

def institution_summary(sources):
    rows=[s for s in sources if s.get('sector') and s['sector']!='Scuole']
    social=[s for s in rows if s.get('social_source')]
    return {'total':len(rows),'reached':sum(s.get('pages',0)>0 for s in rows),
            'without_errors':sum(s.get('status')=='ok' for s in rows),
            'social_total':len(social),'social_reached':sum(s.get('pages',0)>0 for s in social),
            'social_without_errors':sum(s.get('status')=='ok' for s in social)}

def catalog(data,today=None):
    sources=data.get('sources',[])
    today=today or datetime.now(ZoneInfo('Europe/Rome')).date()
    comparison,indexed=audit(data,load_audit(),today)
    snapshot=latest_monitor()
    monitoring=compare_monitor(data,snapshot,today.isoformat()) if snapshot else None
    return {**{k:v for k,v in data.items() if k not in ('sources','regional_resources','institutional_resources')},
            'sources':[], 'source_summary':{'total':len(sources),'ok':sum(s.get('status')=='ok' for s in sources)},
            'institutional_summary':institution_summary(sources),'institutional_leads':review_leads(data,today)+indexed,'competition_audit':comparison,'competition_monitor':monitoring}

def main():
    directory=Path('site')
    data=json.loads((directory/'data.json').read_text(encoding='utf-8'))
    compact=catalog(data)
    (directory/'catalog.json').write_text(json.dumps(compact,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('Confronto pubblico:',json.dumps(compact['competition_audit'],ensure_ascii=False))

if __name__=='__main__':main()
