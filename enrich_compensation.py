"""Read only existing notices missing hourly data; no regional discovery."""
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from scanner import Crawler, ROOT
from version import VERSION
from compensation import collect_hourly
from notice_details import extract_details
from dedup import deduplicate
from validity import verify,set_status
from datetime import datetime
from zoneinfo import ZoneInfo

def enrich_group(rows):
    c=Crawler(max_requests=max(20,12*len(rows)))
    try:
        for row in rows:
            parts=[]; errors=0
            urls=list(dict.fromkeys([row['url']]+row.get('documents',[])))[:6]
            for url in urls:
                try:
                    obj=c.get(url)
                    if obj and obj[1] and (obj[0]=='pdf' or len(obj[2])<=140):
                        parts.append((url,obj[1]))
                        if obj[3]!=url: parts.append((obj[3],obj[1]))
                except Exception:
                    errors+=1
            if parts:
                row['hourly_rates']=collect_hourly(parts)
            verify(row,parts)
            row['compensation_checked']=bool(parts)
            row['notice_details']=extract_details(parts,row.get('deadline_evidence'))
            row['compensation_backfill_attempted']=True
            print('Compenso:',row['id'],len(row['hourly_rates']),'tariffe;',errors,'errori',flush=True)
    finally:
        c.session.close()
def main():
    path=ROOT/'site/data.json'
    data=json.loads(path.read_text())
    groups=defaultdict(list)
    for row in data.get('notices',[]):
        if 'notice_details' not in row or row.get('validity_version')!=2:
            groups[urlsplit(row['url']).netloc.lower().removeprefix('www.')].append(row)
    if groups:
        with ThreadPoolExecutor(max_workers=4) as ex: list(ex.map(enrich_group,groups.values()))
    before=len(data.get('notices',[]))
    data['notices']=deduplicate(data.get('notices',[]))
    print('Duplicati documentali rimossi:',before-len(data['notices']),flush=True)
    today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    last_scan=data.get('last_scan')
    latest_by_source={diag['id']:diag.get('last_scan',last_scan) for diag in data.get('sources',[])}
    for row in data['notices']:
        set_status(row,today,latest_by_source.get(row.get('source_id'),last_scan))
    data['version']=VERSION
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print('Avvisi riletti:',sum(map(len,groups.values())),flush=True)
if __name__=='__main__': main()
