"""Fresh diagnostic references may prioritize an existing official crawl.

Never add new domains, trust competitor fields, force a blocked source, or
create a record from a hint. inPA hints must be present in its official index;
career hints must match the configured employer's route and official document.
"""
from datetime import date,timedelta
from urllib.parse import urlsplit
import re
from dedup import url_key
from institutional_careers import candidate

def fresh_hints(snapshots,sources,archive,today):
    registered={s['id']:s for s in sources}
    known={url_key(u) for row in archive.get('notices',[])
           for u in (row.get('url'),*row.get('alternate_urls',[]),*row.get('documents',[]))}
    result={}
    for snapshot in snapshots:
        if not snapshot:continue
        try:observed=date.fromisoformat(snapshot['observed_on'])
        except (KeyError,ValueError,TypeError):continue
        if not today-timedelta(days=1)<=observed<=today:continue
        for row in snapshot.get('observations',[]):
            source=registered.get(row.get('source_id'));url=row.get('url','')
            if not source or row.get('issuer_listing') or not url_key(url) or url_key(url) in known:continue
            if row.get('deadline') and row['deadline']<today.isoformat():continue
            try:p=urlsplit(url)
            except ValueError:continue
            if p.scheme!='https' or p.username or p.password:continue
            if source['id']=='inpa':
                if not (p.hostname in ('www.inpa.gov.it','inpa.gov.it')
                        and p.path=='/bandi-e-avvisi/dettaglio-bando-avviso/'
                        and re.fullmatch(r'concorso_id=[a-fA-F0-9]{16,64}',p.query)):continue
            elif p.query or not (source.get('career_article_path') and candidate('',url,source)):continue
            hints=result.setdefault(source['id'],[])
            if url not in hints and len(hints)<3:hints.append(url)
    return result
