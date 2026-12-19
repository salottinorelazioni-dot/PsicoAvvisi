"""Bounded recovery priorities from public diagnostic references.

Hints are not publication evidence: they only reorder already authorized
official crawls. No new domains, and no bypass of robots or source budgets.
"""
from datetime import date,timedelta
from urllib.parse import urlsplit
import re
from dedup import url_key
from institutional_careers import candidate

RETRY_DAYS=7
MAX_PER_SOURCE=3
RETRY_STATES={'documento da acquisire','scadenza da verificare','da ricontrollare','scadenze in conflitto'}

def fresh_hints(snapshots,sources,archive,today):
    registered={s['id']:s for s in sources}
    known={url_key(u) for row in archive.get('notices',[])
           if row.get('status') not in RETRY_STATES
           for u in (row.get('url'),*row.get('alternate_urls',[]),*row.get('documents',[]))}
    candidates={}
    for snapshot in snapshots:
        if not snapshot:continue
        for row in [*snapshot.get('observations',[]),*snapshot.get('retry_observations',[])]:
            try:observed=date.fromisoformat(row.get('observed_on',snapshot['observed_on']))
            except (KeyError,ValueError,TypeError):continue
            # Legacy observations retain the original two-day window. Only
            # explicit persisted retries can remain in the seven-day queue.
            age_limit=RETRY_DAYS if row.get('retry') is True else 1
            if not today-timedelta(days=age_limit)<=observed<=today:continue
            source=registered.get(row.get('source_id'));url=row.get('url','')
            key=url_key(url)
            if not source or row.get('issuer_listing') or not key or key in known:continue
            if row.get('deadline') and row['deadline']<today.isoformat():continue
            try:
                p=urlsplit(url)
                if p.scheme!='https' or p.username or p.password or p.port not in (None,443):continue
            except ValueError:continue
            if source['id']=='inpa':
                if not (p.hostname in ('www.inpa.gov.it','inpa.gov.it')
                        and p.path=='/bandi-e-avvisi/dettaglio-bando-avviso/'
                        and re.fullmatch(r'concorso_id=[a-fA-F0-9]{16,64}',p.query)):continue
            elif p.query or not (source.get('career_article_path') and candidate('',url,source)):continue
            bucket=candidates.setdefault(source['id'],{})
            item=bucket.setdefault(key,{'url':url,'observed':observed,'portals':set()})
            if observed>item['observed']:
                item.update(url=url,observed=observed)
            item['portals'].update(x for x in row.get('observed_in',[]) if x in ('PsiGo','PsiGo – proposte di lavoro','Filo di Arianna'))
    return {source_id:[item['url'] for item in sorted(bucket.values(),
            key=lambda item:(-len(item['portals']),-item['observed'].toordinal(),item['url']))[:MAX_PER_SOURCE]]
            for source_id,bucket in candidates.items()}
