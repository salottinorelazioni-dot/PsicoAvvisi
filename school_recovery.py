"""Bounded recovery using two official school registries, not guessed domains."""
from collections import defaultdict
from urllib.parse import urlsplit
from schools import site_url,site_key,PROVINCES
from institutional_registry import IPA_DATASET
from territory import CAMPANIA,LAZIO


def host(url):
    return (urlsplit(url or '').hostname or '').removeprefix('www.')


def configure(sources,directory):
    """One current public institution code, one unambiguous source/host.

    MIM remains the primary route. A different root explicitly associated by
    IPA with exactly that institution is an alternate route within the same
    crawler. Missing primary URLs may be restored with the very same evidence.
    No speculative domain migrations or extra crawler per campus.
    """
    ipa=directory.get('ipa',{})
    sites=ipa.get('sites',{})
    if ipa.get('error') or not isinstance(sites,dict):return sources
    srcs={s['id']:s for s in sources}
    mapped={}
    hosts=defaultdict(set)
    for s in sources:
        if s.get('sector')=='Scuole':
            mapped[s['id']]=s['id']
            if s.get('school_registry_id'):mapped[s['school_registry_id']]=s['id']
            for alias in s.get('shared_school_sources',[]):mapped[alias['id']]=s['id']
        for url in [s.get('url',''),*s.get('alternate_start_urls',[])]:
            if host(url):hosts[host(url)].add(s['id'])
    code_sources=defaultdict(set)
    for g in directory.get('groups',[]):
        for school in g.get('schools',[]):
            code=school.get('institution_code','')
            if school.get('kind')=='statali' and code and g['id'] in mapped:
                code_sources[code].add(mapped[g['id']])
    # Reverse IPA mapping also detects targets advertised for two distinct codes.
    ipa_hosts=defaultdict(set)
    for code,raw in sites.items():
        url=site_url(raw)
        if url:ipa_hosts[host(url)].add(code)
    candidates=defaultdict(list)
    for code,owners in code_sources.items():
        if len(owners)!=1:continue
        sid=next(iter(owners));s=srcs[sid]
        if s.get('province')!=PROVINCES.get(code[:2]) or len(code)!=10:continue
        url=site_url(sites.get(code))
        if not url or not url.startswith('https://'):continue
        p=urlsplit(url);target=host(url)
        # Only an official root; never assign another institution's shared
        # board/hosting URL or reuse one host across unrelated codes.
        if p.path not in ('','/') or p.query or target.endswith('.gov.it'):continue
        if len(ipa_hosts[target])!=1 or (hosts[target]-{sid}):continue
        existing=[s.get('url',''),*s.get('alternate_start_urls',[])]
        if any(x and site_key(x)==site_key(url) for x in existing):continue
        candidates[sid].append({'url':url,'institution_code':code,'source':ipa.get('dataset') or IPA_DATASET})
    for sid,items in candidates.items():
        # Avoid conflating merged or conflicting institutions.
        if len(items)!=1:continue
        s=srcs[sid];entry=items[0]
        if s.get('url'):
            s['alternate_start_urls']=list(dict.fromkeys([entry['url'],*s.get('alternate_start_urls',[])]))
            entry['kind']='alternate'
        else:
            s['url']=entry['url'];entry['kind']='restored'
        s['ipa_recovery']=entry
    return sources


def select_probe(sources,diagnostics,limit=12):
    """One bounded, balanced verification run; prefer previously unreadable
    sources and never start the full daily crawl on a code-only release."""
    old={s['id']:s for s in diagnostics}
    def key(s):
        d=old.get(s['id'],{})
        return (bool(d.get('pages')),s['ipa_recovery']['kind']!='restored',d.get('last_scan') or '',s['id'])
    eligible=sorted((s for s in sources if s.get('ipa_recovery') and
        old.get(s['id'],{}).get('ipa_recovery')!=s['ipa_recovery']),key=key)
    camp=[s for s in eligible if s['province'] in CAMPANIA]
    lazio=[s for s in eligible if s['province'] in LAZIO]
    n=max(0,min(24,limit));selected=camp[:(n+1)//2]+lazio[:n//2]
    used={s['id'] for s in selected}
    return selected+[s for s in eligible if s['id'] not in used][:n-len(selected)]


def summarize(sources,diagnostics):
    old={d['id']:d for d in diagnostics}
    result={}
    for name,areas in [('Campania',CAMPANIA),('Lazio',LAZIO)]:
        selected=[s for s in sources if s.get('province') in areas and s.get('ipa_recovery')]
        checked=[old[s['id']] for s in selected if old.get(s['id'],{}).get('ipa_recovery')==s['ipa_recovery']]
        result[name]={'configured':len(selected),'restored_urls':sum(s['ipa_recovery']['kind']=='restored' for s in selected),
            'attempted':sum(bool(d.get('acquisition',{}).get('ipa_route_attempted')) for d in checked),
            'reached':sum(bool(d.get('acquisition',{}).get('ipa_route_reached')) for d in checked),
            'source_recovered':sum(bool(d.get('acquisition',{}).get('ipa_route_reached')) and not d.get('acquisition',{}).get('primary_route_reached') for d in checked),
            'source_matches':sum(d.get('matches',0) for d in checked)}
    return result
