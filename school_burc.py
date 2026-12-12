"""Supplementary BURC school references. No guessed domains or extra scans."""
import json
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlsplit
from schools import site_key, site_url, PROVINCES
from institutional_registry import IPA_DATASET

REFERENCE_PATH=Path(__file__).with_name('school_burc_references.json')

def load_references():
    return json.loads(REFERENCE_PATH.read_text(encoding='utf-8'))

def code_index(directory):
    index=defaultdict(set)
    for group in directory.get('groups',[]):
        for school in group.get('schools',[]):
            for code in (school.get('code'),school.get('institution_code')):
                if code:
                    index[code.upper()].add(group['id'])
    return index

def reference_targets(refs,code):
    alias=refs.get('aliases',{}).get(code)
    return set(alias['current_codes']) if alias else {code}

def resolve_ipa_sites(sources, directory, refs, index, source_ids, explicit):
    """Use exact current MIM school codes and the official IPA URL directory.
    Prefer existing source identity. New domains are official directory entries,
    not automatically evidence of crawler accessibility. Never guess a URL.
    """
    snapshot=refs.get('ipa_registry',{})
    ipa=directory.get('ipa',{})
    # The next successful weekly IPA refresh supersedes the imported snapshot.
    sites=ipa['sites'] if 'sites' in ipa else snapshot.get('sites',{})
    if not isinstance(sites,dict):
        return {}
    groups={g['id']:g for g in directory.get('groups',[])}
    targets=set().union(*(reference_targets(refs,row['code']) for row in refs.get('references',[])))
    resolved={}
    for code in sorted(targets):
        if code in explicit or code not in index:
            continue
        gids=index[code]
        associated={source_ids[g]['id']:source_ids[g] for g in gids if g in source_ids}
        if len(gids)==1 and any(s.get('url') for s in associated.values()):
            # Existing unambiguous records do not need a second source.
            continue
        province=PROVINCES.get(code[:2])
        url=site_url(sites.get(code))
        if not province or not url or not url.startswith('https://'):
            continue
        p=urlsplit(url)
        if p.hostname.endswith('.gov.it'):
            continue
        matched=[s for s in associated.values() if s.get('url') and s.get('province')==province
                 and site_key(s['url'])==site_key(url)]
        if len(matched)==1:
            target=matched[0]
        elif matched:
            continue
        else:
            # Do not assign a site already configured for a different group, or
            # add a second crawler for another path on an existing hostname.
            host=p.hostname.removeprefix('www.')
            same_host=[s for s in sources if s.get('url')
                       and (urlsplit(s['url']).hostname or '').removeprefix('www.')==host]
            same_associated=[s for s in same_host if s['id'] in associated and s.get('province')==province]
            if len(same_associated)==1 and len(same_host)==1 and p.path in ('','/') and not p.query:
                target=same_associated[0]
                target['alternate_start_urls']=list(dict.fromkeys([*target.get('alternate_start_urls',[]),url]))
            elif same_host or p.path not in ('','/') or p.query:
                continue
            else:
                # A new source must have a unique current institutional record,
                # not just an old code, a campus or a fuzzy school-name match.
                exact=[(groups[g],s) for g in gids for s in groups[g]['schools']
                       if s.get('code')==code and s.get('institution_code')==code
                       and s.get('kind')=='statali' and groups[g].get('province')==province]
                if len(exact)!=1:
                    continue
                group,record=exact[0]
                missing=[s for s in associated.values() if not s.get('url') and s.get('province')==province]
                if len(missing)==1:
                    target=missing[0]
                    target['url']=url
                    target['burc_ipa_added_url']=True
                else:
                    target=dict(id='burc-ipa-'+code.lower(),name=record['name'],sector='Scuole',
                                province=province,url=url,burc_ipa_added_url=True)
                    if target['id'] in source_ids:
                        raise ValueError('Duplicate IPA school ID')
                    sources.append(target)
                    source_ids[target['id']]=target
        target['burc_ipa_school_codes']=sorted(set(target.get('burc_ipa_school_codes',[]))|{code})
        target['burc_ipa_evidence']=ipa.get('dataset') or snapshot.get('dataset') or IPA_DATASET
        resolved[code]=target
    return resolved


def apply_school_references(sources,directory,refs):
    """Annotate exact matches, resolve documented successor codes and add only verified URLs.
    Unresolved/ambiguous references stay in the supplementary register; never guess a site.
    Existing source IDs, schedules and requests per source remain unchanged.
    """
    sources=[dict(s) for s in sources]
    index=code_index(directory)
    source_ids={s['id']:s for s in sources}
    for s in sources:
        if s.get('school_registry_id'):
            source_ids[s['school_registry_id']]=s
        for other in s.get('shared_school_sources',[]):
            source_ids[other['id']]=s
    explicit={}
    for entry in refs.get('verified_sites',[]):
        code=entry['code']
        url=entry['url']
        if not entry.get('evidence') or urlsplit(url).scheme!='https' or not urlsplit(url).hostname:
            raise ValueError('Unverified supplemental school URL')
        # An already configured institutional homepage must not be scanned twice.
        same=[s for s in sources if s.get('sector')=='Scuole' and s['province']==entry['province']
              and s.get('url') and site_key(s['url'])==site_key(url)]
        if same:
            target=same[0]
        else:
            missing=[source_ids[g] for g in index.get(code,()) if g in source_ids and not source_ids[g].get('url')]
            if len(missing)==1:
                target=missing[0]
                target['url']=url
            else:
                target=dict(id='burc-school-'+code.lower(),name=entry['name'],sector='Scuole',province=entry['province'],url=url)
                if target['id'] in source_ids:
                    raise ValueError('Duplicate supplemental school ID')
                sources.append(target)
                source_ids[target['id']]=target
        target['burc_verified_school_code']=code
        target['burc_site_evidence']=entry['evidence']
        explicit[code]=target
    ipa_resolved=resolve_ipa_sites(sources,directory,refs,index,source_ids,explicit)
    for row in refs.get('references',[]):
        raw=row['code']
        for code in reference_targets(refs,raw):
            if code in explicit:
                candidates=[explicit[code]]
            elif code in ipa_resolved:
                candidates=[ipa_resolved[code]]
                target=ipa_resolved[code]
                target['burc_ipa_reference_codes']=sorted(set(target.get('burc_ipa_reference_codes',[]))|{raw})
            else:
                ids=index.get(code,set())
                # Several registry rows may share a parent code. Do not select
                # a URL by arbitrary ordering or label it independently verified.
                candidates=[source_ids[g] for g in ids if g in source_ids] if len(ids)==1 else []
            for target in candidates:
                target['burc_reference_codes']=sorted(set(target.get('burc_reference_codes',[]))|{raw})
    return sources

def audit(sources,directory,refs):
    index=code_index(directory)
    direct=sum(row['code'] in index for row in refs['references'])
    aliases=sum(row['code'] in refs['aliases'] for row in refs['references'])
    resolved={code for s in sources for code in s.get('burc_reference_codes',[])}
    reachable={code for s in sources if s.get('url') for code in s.get('burc_reference_codes',[])}
    return dict(references=len(refs['references']),direct_registry_matches=direct,
                direct_multiple_groups=sum(len(index.get(row['code'],()))>1 for row in refs['references']),
                documented_alias_references=aliases,linked_references=len(resolved),
                linked_with_configured_url=len(reachable),not_linked=len(refs['references'])-len(resolved),
                new_supplemental_sources=sum(s['id'].startswith(('burc-school-','burc-ipa-')) for s in sources),
                verified_site_sources=sum(bool(s.get('burc_verified_school_code')) for s in sources),
                ipa_exact_codes=len({code for s in sources for code in s.get('burc_ipa_school_codes',[])}),
                ipa_linked_references=len({code for s in sources for code in s.get('burc_ipa_reference_codes',[])}),
                ipa_added_urls=sum(bool(s.get('burc_ipa_added_url')) for s in sources))
