"""Preview of a free, duplicate-aware Telegram digest. No network or bot credentials."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from dedup import identity_keys


def notification_keys(row):
    return {'id:'+identifier for identifier in (row['id'],*row.get('alias_ids',[]))} | identity_keys(row)


def select_notices(rows, sent, today, time):
    seen=set(sent)
    result=[]
    for row in sorted(rows,key=lambda notice:(notice.get('deadline') or '',notice['id'])):
        deadline=row.get('deadline')
        deadline_time=(row.get('notice_details') or {}).get('deadline_time')
        if (row.get('status')!='scadenza rilevata' or row.get('validity_version')!=2
                or not deadline or deadline<today or (deadline==today and deadline_time and deadline_time<time)
                or not row.get('deadline_source') or not row.get('deadline_evidence')
                or row.get('deadline_conflicts') or row.get('replaced_by')):
            continue
        keys=notification_keys(row)
        if keys & seen:
            continue
        seen.update(keys)
        result.append({'title':row['title'],'url':row['url'],'deadline':deadline,
                       'deadline_time':deadline_time,'keys':sorted(keys)})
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
