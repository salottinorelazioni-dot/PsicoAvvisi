"""Daily regional scan and bounded refresh of the manually selected institutions."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from time import monotonic
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from pathlib import Path

from dedup import deduplicate, url_key
from evidence import apply_amendments
from scanner import Crawler, ROOT, rejected, retain_notice
from render_public import BrowserBudget
from semantic import SemanticAssessor
from hybrid import HybridAssessor, load_training, review_sort_key
from supervised_model import fit
from schools import refresh, site_key
from territory import in_scope, school_registry_complete, LAZIO, REGIONS
from supervised_archive import apply_supervised_archive
from institutional_review import apply_reviewed_inpa
from institutional_hints import fresh_hints
from institutional_audit import load_audit
from institutional_monitor import latest as latest_comparison
from validity import apply_reviewed_deadlines, semantic_review_current, set_status
from version import VERSION
from school_recovery import configure as configure_school_recovery, select_probe, summarize as summarize_school_recovery
from source_memory import SourceMemory, STATE_KEY
from robots_cache import RobotsCache
from school_burc import load_references, apply_school_references, audit as audit_school_references

# Keyed by the MIM parent code. Bound each correction to the obsolete
# host (or to a missing URL) so a newer registry entry takes precedence.
SCHOOL_SITE_CORRECTIONS = {
    'AVIC86800C': ('icmontella.gov.it', 'https://icpalatuccimontella.edu.it/'),
    'AVIS028006': ('agrariogeometra.gov.it', 'https://agrariogeometra.edu.it/'),
    'BNIC85700T': ('icsangiorgiodelsannio.gov.it', 'https://www.icsangiorgiodelsannio.edu.it/'),
    'BNIS01600Q': ('iisgalileivetrone.gov.it', 'https://www.iisgalileivetrone.edu.it/'),
    'CEPS14000X': ('liceosianiaversa.gov.it', 'https://www.liceosianiaversa.edu.it/'),
    'NAIC8DZ00T': ('icpaoloditarso.gov.it', 'https://www.icpaoloditarso.edu.it/'),
    'NAIC8EE005': ('icdigiacomo-denicola.gov.it', 'https://www.icdigiacomo-denicola.edu.it/'),
    'NAIC8FK008': ('ictassosorrento.gov.it', 'https://www.ictassosorrento.edu.it/'),
    'NAIC8GF006': ('istitutocomprensivotrecase.gov.it', 'https://www.istitutocomprensivotrecase.edu.it/'),
    'NAIC8JA00B': ('', 'https://www.ic1capoluogodonmilani.edu.it/'),
    'NAIC8HZ008': ('', 'https://www.scuolapoerioriviera.edu.it/'),
    'NAIC8HT009': ('', 'https://www.icischia1porto.edu.it/'),
    'NAIC8HU005': ('', 'https://www.24icdantealighieri.edu.it/'),
    'NAIC8HV001': ('', 'https://www.sianiilluminatocirino.edu.it/'),
    'NAIC8HW00R': ('', 'https://www.icpompei1.edu.it/'),
    'NAIC8HX00L': ('', 'https://www.icbruscianocapoluogo.edu.it/'),
    'SAIC8A800L': ('icvicinanza.gov.it', 'https://www.icvicinanza.edu.it/'),
    'SAPS08000T': ('liceomangino.gov.it', 'https://www.liceomangino.edu.it/'),
    'SAIC8CJ003': ('', 'https://www.iisancelkeys.edu.it/'),
}

SCHOOL_OFFICIAL_ALBI = {
    'BNIC85700T': 'https://www.icsangiorgiodelsannio.edu.it/albo-online/',
    'BNIS01600Q': 'https://www.iisgalileivetrone.edu.it/albo-pretorio-online/',
    'CEPS14000X': 'https://www.liceosianiaversa.edu.it/servizio/albo-online/',
    'NAIC8DZ00T': 'https://www.icpaoloditarso.edu.it/albo-online/',
    'NAIC8EE005': 'https://www.icdigiacomo-denicola.edu.it/albo-online/',
    'NAIC8FK008': 'https://www.ictassosorrento.edu.it/albo-pretorio/',
    'NAIC8HT009': 'https://www.icischia1porto.edu.it/albo-online/',
    'NAIC8HU005': 'https://www.24icdantealighieri.edu.it/albo-online/',
    'NAIC8HW00R': 'https://www.icpompei1.edu.it/albo-pretorio-online/',
    'NAIC8HX00L': 'https://www.icbruscianocapoluogo.edu.it/tipologia-documento/albo-online/',
    'SAPS08000T': 'https://www.liceomangino.edu.it/albo-online/',
    'SAIC8CJ003': 'https://www.iisancelkeys.edu.it/albo-online/',
    # Fonte ufficiale: il bando dello sportello psicologico (prot. 11694/2026)
    # compare in Amministrazione Trasparente, mentre /albo-online e' bloccato dai robots.
    'RMSL07000L': 'https://www.liceoripetta.edu.it/amministrazione-trasparente',
}


def host(url):
    return (urlsplit(url).hostname or '').removeprefix('www.')


def build_sources(manual, directory, references=None):
    # Corrections confirmed against institutional documents and school codes.
    # Preserve registry IDs so existing archive and diagnostics remain traceable.
    groups=[]
    corrected=set()
    for group in directory['groups']:
        item={k:v for k,v in group.items() if k!='schools'}
        codes={s.get('institution_code') for s in group.get('schools',[])}
        code=next(iter(codes)) if len(codes)==1 else None
        correction=SCHOOL_SITE_CORRECTIONS.get(code)
        if correction and host(item['url'])==correction[0]:
            item['url']=correction[1]
            corrected.add(item['id'])
        albo=SCHOOL_OFFICIAL_ALBI.get(code)
        if albo and host(albo)==host(item['url']):
            item['alternate_start_urls']=list(dict.fromkeys([*item.get('alternate_start_urls',[]),albo]))
        groups.append(item)
    schools_by_host = defaultdict(list)
    for group in groups:
        if group['url']:
            schools_by_host[host(group['url'])].append(group)
    used = set()
    sources = []
    for source in manual:
        source = dict(source)
        if source['id']=='colletta-avellino' and host(source['url'])=='istitutosuperiorecolletta.edu.it':
            source['url']='https://www.convittocolletta.edu.it/'
            source['name']='Convitto Nazionale Pietro Colletta – Avellino'
        if source['id']=='oprc':
            # Complementary official collections; use the existing bounded
            # crawler and daily schedule, not a second regional scan.
            source['alternate_start_urls']=list(dict.fromkeys([
                *source.get('alternate_start_urls', []),
                'https://oprc.it/servizio-di-psicologia-scolastica/',
                'https://oprc.it/segnalazioni-bandi-psicologia-scolastica/',
            ]))
        if source['sector'] == 'Scuole':
            candidates = [s for s in schools_by_host[host(source['url'])] if s['province'] == source['province']]
            matching = next((s for s in candidates if site_key(s['url']) == site_key(source['url'])), None)
            if not matching and len(candidates) == 1 and urlsplit(candidates[0]['url']).path in ('', '/'):
                matching = candidates[0]
            if matching:
                used.add(matching['id'])
                source['school_registry_id'] = matching['id']
                starts=[matching['url'],*matching.get('alternate_start_urls',[])]
                extra=[url for url in starts if site_key(url)!=site_key(source['url'])]
                if extra:
                    source['alternate_start_urls']=list(dict.fromkeys([*source.get('alternate_start_urls',[]),*extra]))
        sources.append(source)
    sources.extend(group for group in groups if group['id'] not in used)
    primary_by_site={(s['province'],site_key(s['url'])):s for s in sources
                     if s['url'] and s['id'] not in corrected}
    scan_sources=[]
    for source in sources:
        primary=primary_by_site.get((source['province'],site_key(source['url'])))
        if source['id'] in corrected and primary:
            primary.setdefault('shared_school_sources',[]).append(source)
            starts=primary.get('alternate_start_urls',[])+source.get('alternate_start_urls',[])
            if starts:
                primary['alternate_start_urls']=list(dict.fromkeys(starts))
            continue
        scan_sources.append(source)
    result=apply_school_references(scan_sources,directory,references) if references is not None else scan_sources
    result=configure_school_recovery([s for s in result if in_scope(s)],directory)
    for source in result:
        if source['id']=='inpa' and source.get('issuer_recovery'):
            source['issuer_registry']=[{key:item[key] for key in ('name','url','alternate_start_urls','issuer_board_hosts') if key in item}
                for item in manual if item.get('url') and item['sector'] not in ('Scuole','Terzo settore') and item['id'] not in ('inpa','burc','gazzetta','anac','oprc') and in_scope(item)]
    return result


def run_group(sources,browser_budget=None,previous=None,semantic=None,progress=None,source_memory_enabled=False,robots_cache=None):
    rows = []
    diagnostics = []
    count = 0
    for src in sources:
        resources={'robots_requests':0,'robots_avoided_requests':0,'payload_bytes':0,
                   'document_extraction_seconds':0.0,'ocr_calls':0}
        if not src.get('url'):
            diag = {'id':src['id'],'name':src['name'],'url':'','status':'unavailable','pages':0,'details':0,
                    'documents':0,'matches':0,'errors':[{'url':'','error':'Sito web assente nelle anagrafi MIM e Indice PA'}]}
            requests = 0
        else:
            memory=None
            if source_memory_enabled:
                stored=(progress or {}).get(STATE_KEY,{})
                memory=SourceMemory(src,stored.get(src['id']) if isinstance(stored,dict) else None)
            request_limit=136 if src['id']=='inpa' else 70 if src['id']=='gazzetta' else 60
            crawler = Crawler(request_limit,browser_budget,semantic,source_memory=memory,robots_cache=robots_cache)
            try:
                portal_progress=(progress or {}).get(src['id'])
                if src['id']=='inpa' and (progress or {}).get('__inpa_acquisition_version__')!=2:
                    # Old successful reads did not inspect the attachments:
                    # requeue them once, retaining the archived notices.
                    portal_progress={}
                found, diag = crawler.scan(src,previous,portal_progress)
                rows.extend(row for row in found if in_scope(row))
            except Exception as exc:
                diag = {'id':src['id'],'name':src['name'],'url':src['url'],'status':'error','pages':0,'details':0,
                        'documents':0,'matches':0,'errors':[{'url':src['url'],'error':str(exc)[:180]}]}
            finally:
                requests = crawler.count
                resources.update(robots_requests=crawler.robots_http_requests,
                    robots_avoided_requests=crawler.robots_avoided_requests,
                    payload_bytes=crawler.payload_bytes,
                    document_extraction_seconds=round(crawler.extraction_seconds,3),
                    ocr_calls=crawler.ocr_count)
                if memory is not None and 'source_memory_checkpoint' not in diag:
                    diag['source_memory_checkpoint']=memory.checkpoint('unknown',diag['status'])
                crawler.session.close()
        count += requests
        diag.update(province=src['province'], sector=src['sector'], requests=requests,resources=resources)
        if src.get('pilot'):
            diag['pilot'] = True
        if src.get('social_source'):
            diag['social_source']=True
            diag['registry_reference']=src.get('registry_reference')
        if src.get('school_registry_id'):
            diag['school_registry_id'] = src['school_registry_id']
        for key in ('burc_reference_codes','burc_verified_school_code','burc_site_evidence',
                    'burc_ipa_school_codes','burc_ipa_reference_codes','burc_ipa_evidence','burc_ipa_added_url','ipa_recovery'):
            if key in src:
                diag[key]=src[key]
        diagnostics.append(diag)
        for alias in src.get('shared_school_sources',[]):
            diagnostics.append({
                'id':alias['id'],'name':alias['name'],'url':alias['url'],
                'province':alias['province'],'sector':alias['sector'],
                'status':diag['status'],'errors':diag.get('errors',[]),
                'pages':0,'details':0,'documents':0,'matches':0,'requests':0,
                'shared_with':src['id'],
            })
    return rows, diagnostics, count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=16)
    parser.add_argument('--previous-sources', type=Path, help='Limita il controllo alle fonti aggiunte o modificate.')
    parser.add_argument('--institutions-only', action='store_true',
                        help='Aggiorna solo le fonti selezionate e l’anagrafe, senza scansione regionale.')
    parser.add_argument('--school-recovery-limit',type=int,default=0,help='Collaudo mirato di nuove rotte IPA, senza scansione integrale.')
    parser.add_argument('--browser-pages', type=int, default=0, help='Numero massimo di albi JavaScript nel run.')
    parser.add_argument('--semantic-model', type=Path, help='Cartella locale dei pesi del modello semantico.')
    parser.add_argument('--hybrid-review', action='store_true', help='PIB sperimentale: NB + E5 solo revisione, nessuna autorità sul catalogo.')
    parser.add_argument('--source-memory', action='store_true', help='Memoria metadati sperimentale; riuso solo di PDF storici esplicitamente immutabili.')
    parser.add_argument('--shared-robots', action='store_true', help='Cache robots temporanea, limitata al singolo run.')
    parser.add_argument('--registry-only', action='store_true', help='Aggiorna solo l’anagrafe scolastica.')
    args = parser.parse_args()
    started = monotonic()
    directory = refresh(ROOT/'site/schools.json')
    registry_info = {'datasets':directory.get('datasets',[]),'error':directory.get('error'),
                     'fetched_at':directory.get('fetched_at'),'regions':directory.get('regions',[]),'groups':len(directory['groups']),
                     'plessi':sum(len(group['schools']) for group in directory['groups']),
                     'ipa':{k:v for k,v in directory.get('ipa',{}).items() if k!='sites'}}
    print('Anagrafe:', registry_info, flush=True)
    if args.registry_only:
        if not school_registry_complete(directory):
            raise RuntimeError('Anagrafe Lazio non confermata: archivio precedente preservato')
        path=ROOT/'site/data.json'
        data=json.loads(path.read_text())
        data['school_registry']=registry_info
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
        return

    manual = json.loads((ROOT/'sources.json').read_text())
    references=load_references()
    sources=build_sources(manual,directory,references)
    print('BURC school references:',audit_school_references(sources,directory,references),flush=True)
    all_sources=sources
    if args.previous_sources and args.institutions_only:
        previous_sources={source['id']:source for source in json.loads(args.previous_sources.read_text())}
        changed={source['id'] for source in manual if previous_sources.get(source['id'])!=source}
        sources=[source for source in sources if source['id'] in changed]
    elif args.institutions_only:
        selected={source['id'] for source in manual}
        sources=[source for source in sources if source['id'] in selected]
    path = ROOT/'site/data.json'
    previous = json.loads(path.read_text()) if path.exists() else {}
    if args.institutions_only and args.school_recovery_limit:
        probes=select_probe(all_sources,previous.get('sources',[]),args.school_recovery_limit)
        print('Collaudo rotte IPA:',[(s['id'],s['province'],s['ipa_recovery']['kind']) for s in probes],flush=True)
        sources=list({s['id']:s for s in [*sources,*probes]}.values())
    hints=fresh_hints([latest_comparison(),load_audit()],sources,previous,
                       datetime.now(ZoneInfo('Europe/Rome')).date())
    sources=[{**source,'comparison_seed_urls':hints[source['id']]} if source['id'] in hints else source
             for source in sources]
    print('Priorità da confronto (solo fonti ufficiali registrate):', {k:len(v) for k,v in hints.items()},flush=True)
    groups = defaultdict(list)
    for source in sources:
        groups[host(source.get('url','')) or source['id']].append(source)
    state_path = ROOT/'portal_state.json'
    progress = json.loads(state_path.read_text()) if state_path.exists() else {}
    old = {row['id']:row for row in previous.get('notices',[])
           if (args.institutions_only and not rejected(row['title'])) or retain_notice(row)}
    now = datetime.now(timezone.utc).isoformat()
    today = datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    found = {}
    diagnostics = []
    count = 0
    browser_budget=BrowserBudget(max(0,min(8,args.browser_pages)))
    semantic=None
    semantic_error=None
    if args.semantic_model:
        try:
            semantic=SemanticAssessor(args.semantic_model)
        except Exception as exc:
            semantic_error=str(exc)[:180]
            print('Modello semantico non disponibile:',semantic_error,flush=True)
    if args.hybrid_review:
        try:
            semantic=HybridAssessor(fit(load_training()),semantic)
        except Exception as exc:
            semantic_error="Hybrid unavailable: "+str(exc)[:140]
            print(semantic_error,flush=True)
    robots_cache=RobotsCache() if args.shared_robots else None
    with ThreadPoolExecutor(max_workers=max(1,min(16,args.workers))) as executor:
        futures = [executor.submit(run_group,batch,browser_budget,old,semantic,progress,args.source_memory,robots_cache) for batch in groups.values()]
        for future in as_completed(futures):
            rows, diags, requests = future.result()
            count += requests
            for diag in diags:
                diag['last_scan'] = now
            diagnostics.extend(diags)
            for row in rows:
                row['first_seen'] = old.get(row['id'],{}).get('first_seen',now)
                if row.pop('_source_memory_reused',False):
                    row['last_seen'] = old.get(row['id'],{}).get('last_seen',row.get('last_seen',now))
                else:
                    row['last_seen'] = now
                found[row['id']] = row
            if len(diagnostics)%50 < len(diags):
                print('Fonti elaborate',len(diagnostics),'/',len(sources),'richieste',count,flush=True)
    completed = {diag['id'] for diag in diagnostics}
    reviews=[]
    for diag in diagnostics:
        for candidate in diag.pop('semantic_reviews',[]):
            candidate['observed_at']=now
            reviews.append(candidate)
        memory_checkpoint=diag.pop('source_memory_checkpoint',None)
        if memory_checkpoint is not None:
            if not isinstance(progress.get(STATE_KEY),dict):
                progress[STATE_KEY]={}
            progress[STATE_KEY][diag['id']]=memory_checkpoint
        checkpoint = diag.pop('portal_checkpoint',None)
        if checkpoint is not None:
            progress[diag['id']] = checkpoint
            if diag['id']=='inpa':progress['__inpa_acquisition_version__']=2
    if args.institutions_only:
        replaced_schools={diag['school_registry_id'] for diag in diagnostics if diag.get('school_registry_id')}
        diagnostics.extend(diag for diag in previous.get('sources',[]) if diag['id'] not in completed|replaced_schools)
    for key, row in old.items():
        if in_scope(row):found.setdefault(key,row)
    apply_amendments(found.values(),diagnostics)
    merged = [row for row in deduplicate(found.values()) if in_scope(row)]
    apply_reviewed_inpa(merged,today)
    apply_reviewed_deadlines(merged,today,ROOT/'deadline_reviews.json')
    apply_supervised_archive(merged,today,ROOT/'supervised/reviews.json')
    if args.institutions_only:
        reviews.extend(row for row in previous.get('semantic_reviews',[]) if row['source_id'] not in completed)
    known_urls={url_key(url) for row in merged for url in (row['url'],*row.get('alternate_urls',[]),*row.get('documents',[]))}
    unique_reviews={}
    for row in sorted(reviews,key=review_sort_key):
        key=url_key(row['url'])
        if in_scope(row) and semantic_review_current(row,today) and key and key not in known_urls and url_key(row['source']) not in known_urls:
            unique_reviews.setdefault(key,row)
    last_scan = previous.get('last_scan') if args.institutions_only else now
    request_count = previous.get('requests',0) if args.institutions_only else count
    latest_by_source = {diag['id']:diag.get('last_scan',last_scan) for diag in diagnostics}
    for row in merged:
        set_status(row,today,latest_by_source.get(row.get('source_id'),last_scan))
    diagnostics.sort(key=lambda diag:(diag.get('province',''),diag['name']))
    data = {'version':VERSION,'last_scan':last_scan,'requests':request_count,'sources':diagnostics,
            'notices':sorted(merged,key=lambda row:row['last_seen'],reverse=True)[:3000],'school_registry':registry_info,
            'semantic_reviews':list(unique_reviews.values())[:24]}
    if args.institutions_only:
        if 'school_scan_regions' in previous:data['school_scan_regions']=previous['school_scan_regions']
    elif school_registry_complete(directory) and set(LAZIO).issubset({d['province'] for d in diagnostics if d['sector']=='Scuole'}):
        data['school_scan_regions']=list(REGIONS)
    if semantic:
        data['semantic']={'model':'hybrid-1' if isinstance(semantic,HybridAssessor) else 'multilingual-e5-small','documents':semantic.scored,
                          'positive_signal':semantic.positive,'to_review':len(data['semantic_reviews']),'error':semantic.error,
                          'generic_reads':sum(d.get('acquisition',{}).get('generic_read',0) for d in diagnostics if d['id'] in completed),
                          'generic_matches':sum(d.get('acquisition',{}).get('generic_matches',0) for d in diagnostics if d['id'] in completed)}
        if isinstance(semantic,HybridAssessor):
            data['semantic']['hybrid']=semantic.summary()
        if semantic_error:
            data['semantic']['setup_warning']=semantic_error
    elif semantic_error:
        data['semantic']={'error':semantic_error}
    elif args.institutions_only and 'semantic' in previous:
        data['semantic']=previous['semantic']
    resources={k:round(sum(d.get('resources',{}).get(k,0) for d in diagnostics if d['id'] in completed),3)
               for k in ('robots_requests','robots_avoided_requests','payload_bytes','document_extraction_seconds','ocr_calls')}
    data['school_recovery']=summarize_school_recovery(all_sources,diagnostics)
    print('Rotte scolastiche IPA:',data['school_recovery'],flush=True)
    resources.update(source_requests=count,shared_robots=args.shared_robots,
                     source_count=len(completed),elapsed_seconds=round(monotonic()-started,1))
    # Payload is decoded response bytes, not compressed wire size or billing.
    if args.institutions_only:
        if 'regional_resources' in previous:
            data['regional_resources']=previous['regional_resources']
        data['institutional_resources']=resources
        if 'regional_elapsed_seconds' in previous:
            data['regional_elapsed_seconds'] = previous['regional_elapsed_seconds']
        data['institutional_elapsed_seconds'] = round(monotonic()-started,1)
        data['last_institutional_scan'] = now
        data['institutional_requests'] = count
    else:
        data['regional_resources']=resources
        data['regional_elapsed_seconds'] = round(monotonic()-started,1)
    # Retain unscanned registered sources during targeted institutional updates;
    # remove obsolete source memory only on a full regional run.
    if args.source_memory and not args.institutions_only and isinstance(progress.get(STATE_KEY),dict):
        progress[STATE_KEY]={k:v for k,v in progress[STATE_KEY].items() if k in completed}
    temporary_state=state_path.with_suffix('.json.tmp')
    temporary_state.write_text(json.dumps(progress,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
    temporary_state.replace(state_path)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print('Esito fonti:',dict(Counter(d['status'] for d in diagnostics if d['id'] in completed)),flush=True)


if __name__ == '__main__':
    main()
