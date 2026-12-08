"""One daily run, parallel independent hosts, preserve history and show coverage."""
import json, argparse
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from scanner import Crawler, ROOT, retain_notice, classify_detail, FILTER_VERSION
from schools import refresh
from dedup import deduplicate
def run_group(sources):
    rows=[]; diagnostics=[]; count=0
    for src in sources:
        if not src.get('url'):
            diagnostics.append({'id':src['id'],'name':src['name'],'url':'','status':'unavailable','pages':0,'details':0,'documents':0,'matches':0,'errors':[{'url':'','error':'Sito web assente nell’anagrafe MIM'}],'province':src['province'],'sector':src['sector']})
            continue
        c=Crawler(40)
        try:
            found,d=c.scan(src); rows.extend(found)
        except Exception as e:
            d={'id':src['id'],'name':src['name'],'url':src['url'],'status':'error','pages':0,'details':0,'documents':0,'matches':0,'errors':[{'url':src['url'],'error':str(e)[:180]}]}
        d.update(province=src['province'],sector=src['sector']); diagnostics.append(d); count+=c.count; c.session.close()
    return rows,diagnostics,count
def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--workers',type=int,default=16); args=parser.parse_args()
    directory=refresh(ROOT/'site/schools.json')
    manual=json.loads((ROOT/'sources.json').read_text())
    # Keep manual starting URLs as extra coverage, and use the entire MIM inventory.
    sources=manual+[{k:v for k,v in s.items() if k!='schools'} for s in directory['groups']]
    groups=defaultdict(list)
    for src in sources: groups[urlsplit(src.get('url','')).netloc.lower().removeprefix('www.') or src['id']].append(src)
    path=ROOT/'site/data.json'; previous=json.loads(path.read_text()) if path.exists() else {}
    old={x['id']:x for x in previous.get('notices',[]) if retain_notice(x)}
    now=datetime.now(timezone.utc).isoformat(); today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    found={}; diagnostics=[]; count=0
    with ThreadPoolExecutor(max_workers=max(1,min(16,args.workers))) as ex:
        futures=[ex.submit(run_group,s) for s in groups.values()]
        for fut in as_completed(futures):
            rows,diags,n=fut.result(); count+=n; diagnostics.extend(diags)
            for row in rows:
                row['first_seen']=old.get(row['id'],{}).get('first_seen',now); row['last_seen']=now; found[row['id']]=row
            if len(diagnostics)%50< len(diags): print('Fonti elaborate',len(diagnostics),'/',len(sources),'richieste',count,flush=True)
    for k,row in old.items():
        if k not in found: found[k]=row
    merged=deduplicate(found.values())
    for row in merged:
        row['status']='scaduto' if row.get('deadline') and row['deadline']<today else 'da ricontrollare' if row['last_seen']!=now else 'scadenza rilevata' if row.get('deadline') else 'scadenza da verificare'
    diagnostics.sort(key=lambda d:(d.get('province',''),d['name']))
    # Keep all recent notices, including historical records, within the original size cap.
    data={'version':'0.2.4','last_scan':now,'requests':count,'sources':diagnostics,'notices':sorted(merged,key=lambda x:x['last_seen'],reverse=True)[:3000],'school_registry':{'datasets':directory.get('datasets',[]),'error':directory.get('error'),'fetched_at':directory.get('fetched_at'),'groups':len(directory['groups']),'plessi':sum(len(s['schools']) for s in directory['groups'])}}
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print('Anagrafe:',data['school_registry'],'Esito fonti:',dict(Counter(d['status'] for d in diagnostics)),flush=True)
if __name__=='__main__': main()
