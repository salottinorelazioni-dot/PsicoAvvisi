"""Preview of a free, duplicate-aware Telegram digest. No network or bot credentials."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from dedup import identity_keys


def notification_keys(row):
    return {'id:'+identifier for identifier in (row['id'],*row.get('alias_ids',[]))} | identity_keys(row)


def live_deadlines(row, today, time):
    if row.get('status')!='scadenza rilevata' or row.get('validity_version')!=2 or row.get('replaced_by'):
        return []
    dates=set()
    for position in row.get('positions') or [row]:
        deadline=position.get('deadline')
        hour=(position.get('notice_details') or {}).get('deadline_time')
        external=(position.get('document_evidence') or {}).get('external_access',{})
        if (deadline and deadline>=today and (deadline!=today or not hour or hour>=time)
                and (position.get('deadline_source') or position.get('source')) and position.get('deadline_evidence')
                and not position.get('deadline_conflicts') and external.get('value')!='restricted'):
            dates.add((deadline,hour or ''))
    return sorted(dates)


def select_notices(rows, sent, today, time):
    seen=set(sent)
    results=[]
    for row in rows:
        dates=live_deadlines(row,today,time)
        if not dates:
            continue
        keys=notification_keys(row)
        date,hour=dates[0]
        results.append({'title':row['title'],'url':row['url'],'deadline':date,'deadline_time':hour or None,'keys':sorted(keys)})
    result=[]
    for item in sorted(results,key=lambda item:(item['deadline'],item['deadline_time'] or '',item['url'])):
        if set(item['keys']) & seen:
            continue
        seen.update(item['keys'])
        result.append(item)
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('--already-sent',type=Path)
    args=parser.parse_args()
    archive=json.loads(args.archive.read_text())
    sent=json.loads(args.already_sent.read_text()) if args.already_sent else []
    if not isinstance(sent,list) or not all(isinstance(item,str) for item in sent):
        parser.error('L’elenco delle notifiche già registrate deve essere una lista di chiavi.')
    now=datetime.now(ZoneInfo('Europe/Rome'))
    print(json.dumps(select_notices(archive['notices'],sent,now.date().isoformat(),
                                   now.strftime('%H:%M')),ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
