"""Read only existing notices missing hourly data; no regional discovery."""
import argparse
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from scanner import Crawler, ROOT, rejected, needs_recruitment_proof, recruitment_signal, retain_recruitment
from version import VERSION
from compensation import collect_hourly
from notice_details import extract_details
from dedup import deduplicate, primary_document
from supervised_archive import apply_supervised_archive
from institutional_review import apply_reviewed_inpa
from validity import apply_reviewed_deadlines, semantic_review_current, verify, set_status
from datetime import datetime
from zoneinfo import ZoneInfo

def enrich_group(rows):
    c=Crawler(max_requests=max(20,12*len(rows)))
    try:
        for row in rows:
            parts=[]; errors=0
            urls=list(dict.fromkeys(filter(None,[row['url'],primary_document(row),*row.get('documents',[])])))[:6]
            for url in urls:
                try:
                    obj=c.get(url)
                    if obj and obj[1] and (obj[0] in ('pdf','docx') or (obj[0]=='html' and len(obj[2])<=140)):
                        parts.append((url,obj[1]))
                        if obj[3]!=url: parts.append((obj[3],obj[1]))
                        if url==row['url'] and obj[0]=='html' and not primary_document(row):
                            linked_notice=c.notice_page_primary.get(obj[3])
                            if linked_notice:
                                row['primary_document_url']=linked_notice
                                if linked_notice not in row.setdefault('documents',[]):
                                    row['documents'].append(linked_notice)
                                if linked_notice not in urls and len(urls)<6:
                                    urls.append(linked_notice)
                except Exception:
                    errors+=1
            if needs_recruitment_proof(row['title']):
                allowed={row['url'],primary_document(row)}
                trusted=' '.join(text for url,text in parts if url in allowed)
                intent=recruitment_signal(row['title'],trusted)
                if intent and intent['kind']=='document':
                    row['recruitment_evidence']=intent
            if parts:
                row['hourly_rates']=collect_hourly(parts)
            if parts or not row.get('deadline'):
                verify(row,parts)
            if parts:
                row['compensation_checked']=True
                row['notice_details']=extract_details(parts,row.get('deadline_evidence'))
            row['compensation_backfill_attempted']=True
            print('Compenso:',row['id'],len(row['hourly_rates']),'tariffe;',errors,'errori',flush=True)
    finally:
        c.session.close()
def pending_groups(data,reverify_documents=False,reverify_school_deadlines=False):
    """Select existing notices for backfill; no network or mutation."""
    groups=defaultdict(list)
    for row in data.get('notices',[]):
        if row.get('positions') and not needs_recruitment_proof(row['title']):
            continue
        needs_school_deadline = (reverify_school_deadlines and row.get('sector')=='Scuole'
                                 and not row.get('deadline') and not row.get('deadline_conflicts')
                                 and not row.get('replaced_by') and not row.get('portal_status'))
        if ((needs_recruitment_proof(row['title']) and not retain_recruitment(row)) or needs_school_deadline or 'notice_details' not in row or row.get('validity_version')!=2
                or (reverify_documents and not row.get('deadline') and row.get('source_id') not in ('inpa','burc'))):
            groups[urlsplit(row['url']).netloc.lower().removeprefix('www.')].append(row)
    return groups

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--reverify-documents',action='store_true')
    parser.add_argument('--reverify-school-deadlines',action='store_true')
    args=parser.parse_args()
    path=ROOT/'site/data.json'
    data=json.loads(path.read_text())
    filtered=[row for row in data.get('notices',[]) if not rejected(row['title'])]
    print('Comunicazioni e avvisi esclusi:',len(data.get('notices',[]))-len(filtered),flush=True)
    data['notices']=filtered
    groups=pending_groups(data,args.reverify_documents,args.reverify_school_deadlines)
    if groups:
        with ThreadPoolExecutor(max_workers=4) as ex: list(ex.map(enrich_group,groups.values()))
    before_recruitment=len(data.get('notices',[]))
    data['notices']=[row for row in data.get('notices',[]) if retain_recruitment(row)]
    print('Avvisi tematici senza evidenza di reclutamento esclusi:',before_recruitment-len(data['notices']),flush=True)
    before=len(data.get('notices',[]))
    data['notices']=deduplicate(data.get('notices',[]))
    print('Duplicati documentali rimossi:',before-len(data['notices']),flush=True)
    today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    apply_reviewed_inpa(data['notices'],today)
    print('Scadenze documentali già verificate:',apply_reviewed_deadlines(data['notices'],today,ROOT/'deadline_reviews.json'),flush=True)
    print('Verifiche supervisionate storiche:',apply_supervised_archive(data['notices'],today,ROOT/'supervised/reviews.json'),flush=True)
    data['semantic_reviews']=[review for review in data.get('semantic_reviews',[]) if semantic_review_current(review,today)]
    last_scan=data.get('last_scan')
    latest_by_source={diag['id']:diag.get('last_scan',last_scan) for diag in data.get('sources',[])}
    for row in data['notices']:
        set_status(row,today,latest_by_source.get(row.get('source_id'),last_scan))
    data['version']=VERSION
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print('Avvisi riletti:',sum(map(len,groups.values())),flush=True)
if __name__=='__main__': main()
