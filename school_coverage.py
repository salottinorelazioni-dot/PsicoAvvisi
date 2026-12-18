"""Publish an offline, factual view of configured school sources and last scan evidence."""
import json
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict
from regional import build_sources
from school_burc import load_references, audit
from schools import PROVINCES, site_key
from territory import LAZIO, CAMPANIA
from version import VERSION, UI_REVISION
from school_recovery import summarize as summarize_school_recovery
ROOT=Path(__file__).resolve().parent

def coverage(manual,directory,refs,archive):
    sources=build_sources(manual,directory,refs)
    stats=audit(sources,directory,refs)
    by_code=defaultdict(list)
    diagnostics={r['id']:r for r in archive.get('sources',[])}
    for src in sources:
        d=diagnostics.get(src['id'])
        url=src.get('url') or ''
        # A previous scan of an obsolete URL must never certify a new URL.
        observed=bool(d and url and d.get('url') and site_key(d['url'])==site_key(url))
        status=d.get('status') if observed else 'not_scanned' if url else 'missing_url'
        for code in src.get('burc_reference_codes',[]):
            by_code[code].append(dict(name=src['name'],url=url,status=status,
                                      last_scan=d.get('last_scan') if observed else None))
    entries=[]
    for row in refs['references']:
        linked=by_code[row['code']]
        entries.append(dict(code=row['code'],name=row['name'],province=PROVINCES.get(row['code'][:2],''),
                            sources=linked,linked=bool(linked),configured=any(s['url'] for s in linked)))
    provinces={}
    for province in ('Avellino','Benevento','Caserta','Napoli','Salerno'):
        rows=[r for r in entries if r['province']==province]
        provinces[province]=dict(total=len(rows),linked=sum(r['linked'] for r in rows),
                                 configured=sum(r['configured'] for r in rows))
    school_sources=[s for s in sources if s.get('sector')=='Scuole']
    regional_coverage={}
    for region,areas in [('Campania',CAMPANIA),('Lazio',LAZIO)]:
        selected=[s for s in school_sources if s.get('province') in areas]
        attempted=[diagnostics[s['id']] for s in selected if s.get('url') and diagnostics.get(s['id'],{}).get('url') and site_key(s['url'])==site_key(diagnostics[s['id']]['url']) and diagnostics[s['id']].get('last_scan')]
        reached=sum(bool(d.get('pages')) for d in attempted)
        with_url=sum(bool(s.get('url')) for s in selected)
        regional_coverage[region]={'configured':len(selected),'with_url':with_url,
            'scanned':len(attempted),'reached':reached,'not_reached':len(attempted)-reached,
            'without_url':len(selected)-with_url,'matches':sum(d.get('matches',0) for d in attempted)}
    return dict(school_regions=regional_coverage,school_recovery=summarize_school_recovery(sources,archive.get('sources',[])),version=VERSION,ui_revision=UI_REVISION,generated_at=datetime.now(timezone.utc).isoformat(),
                last_scan=archive.get('last_scan'),configured_sources=len(sources),
                configured_with_url=sum(bool(s.get('url')) for s in sources),
                reference_count=stats['references'],linked_references=stats['linked_references'],
                linked_with_configured_url=stats['linked_with_configured_url'],not_linked=stats['not_linked'],
                alias_count=stats['documented_alias_references'],supplemental_sources=stats['new_supplemental_sources'],
                provinces=provinces,references=entries,
                review_policy='NB/E5 locale · solo revisione · evidenza documentale obbligatoria',
                validation_status='Validazione indipendente del motore non conclusa')

def main():
    read=lambda p: json.loads((ROOT/p).read_text(encoding='utf-8'))
    result=coverage(read('sources.json'),read('site/schools.json'),load_references(),read('site/data.json'))
    (ROOT/'site/coverage.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='references'},ensure_ascii=False))
if __name__=='__main__': main()
