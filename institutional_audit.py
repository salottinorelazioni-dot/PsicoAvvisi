"""Small dated comparison against independently identified official URLs.

Observations are a diagnostic sample, never training data or verified notices.
An official indexed page is eligible only as a short-lived acquisition lead.
"""
import json
from datetime import date,timedelta
from pathlib import Path
from dedup import url_key
from territory import in_scope,CAMPANIA
ROOT=Path(__file__).parent

def load_audit(path=None):
    if path is None:
        path=max((ROOT/'validation').glob('competition-????-??-??.json'))
    return json.loads(path.read_text(encoding='utf-8'))

def audit(data,snapshot,today):
    known={}
    for row in data.get('notices',[]):
        for url in (row.get('url'),*row.get('alternate_urls',[]),*row.get('documents',[])):
            if url_key(url):known[url_key(url)]=row
    sources={s.get('id'):s for s in data.get('sources',[])}
    day=date.fromisoformat(snapshot['observed_on'])
    checks=[];leads=[]
    for item in snapshot['observations']:
        if not in_scope(item) or not url_key(item['url']):continue
        row=known.get(url_key(item['url']))
        diag=sources.get(item['source_id'],{})
        state=('verified' if row.get('status')=='scadenza rilevata' and row.get('deadline_document_read') is True
               and (row.get('deadline') or '')>=today.isoformat() else 'present_other_status') if row else (
                   'source_unreachable' if diag and not diag.get('pages') else 'not_found')
        checks.append({'source_id':item['source_id'],'title':item['title'],'url':item['url'],'state':state,
                       'observed_in':item['observed_in'],'deadline':item.get('deadline')})
        if (not row and item.get('indexed_official') is True and day<=today<=day+timedelta(days=1)
                and item.get('deadline') and date.fromisoformat(item['deadline'])>=today
                and item['province'] in (*CAMPANIA,'Campania') and item['url'].startswith('https://')
                and diag.get('acquisition',{}).get('acquisition_robots_unavailable')):
            leads.append({**{k:item[k] for k in ('url','title','entity','province','sector','deadline')},
                'kind':'indexed_official','priority':0,'last_checked':day.isoformat(),
                'priority_reason':'Avviso individuato sull’indice della fonte ufficiale',
                'reason':item['summary']})
    return {'observed_on':day.isoformat(),'evaluated_on':today.isoformat(),
            'sample_size':len(checks),'present':sum(c['state'] in ('verified','present_other_status') for c in checks),
            'verified':sum(c['state']=='verified' for c in checks),'checks':checks},leads
