"""One official IPA open-data download for BURC school reconciliation, no scan."""
import json
from pathlib import Path
from school_burc import load_references, reference_targets, code_index
from schools import site_url, site_key
from institutional_registry import fetch_ipa_school_sites, IPA_DATASET
from regional import build_sources
def main():
    directory=json.loads(Path('site/schools.json').read_text())
    refs=load_references()
    sources=build_sources(json.loads(Path('sources.json').read_text()),directory,refs)
    current=code_index(directory)
    linked={code for s in sources for code in s.get('burc_reference_codes',[])}
    explicit={s['code'] for s in refs['verified_sites']}
    targets=set().union(*(reference_targets(refs,row['code']) for row in refs['references'] if row['code'] not in linked))
    ipa=fetch_ipa_school_sites(site_url)
    rows=[]
    for code in sorted(targets & current.keys() & ipa.keys() - explicit):
        url=ipa[code]
        if not url.startswith('https://') or '.gov.it' in url.split('/')[2]:
            continue
        rows.append(dict(code=code,url=url))
    print(json.dumps(dict(role='institutional_reference_only',dataset=IPA_DATASET,unlinked=len(refs['references'])-len(linked),
        current_target_codes=len(targets & current.keys()),ipa_exact_https=len(rows),sites=rows,
        regional_scan=False,production=False),ensure_ascii=False))
if __name__=='__main__': main()
