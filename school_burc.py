"""Supplementary BURC school references. No guessed domains or extra scans."""
import json
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlsplit
from schools import site_key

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
    for row in refs.get('references',[]):
        raw=row['code']
        for code in reference_targets(refs,raw):
            if code in explicit:
                candidates=[explicit[code]]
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
                new_supplemental_sources=sum(s['id'].startswith('burc-school-') for s in sources),
                verified_site_sources=sum(bool(s.get('burc_verified_school_code')) for s in sources))
