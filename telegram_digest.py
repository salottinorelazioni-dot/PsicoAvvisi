"""Send one opt-in Telegram digest from the published archive."""
import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
from zoneinfo import ZoneInfo

import requests

from dedup import url_key
from notify_preview import live_deadlines, notification_keys
from scanner import public_http_url

ACTIONABLE_CHANGES = {'proroga','revoca','riapertura','rettifica'}
ITALY = ZoneInfo('Europe/Rome')
MAX_DIGEST = 8


def fingerprint(value):
    return sha256(value.encode()).hexdigest()


def event_keys(keys, kind, value):
    return {fingerprint(f'{key}|{kind}|{value}') for key in keys}


def recent(row, now):
    try:
        seen=datetime.fromisoformat(row.get('first_seen',''))
        return seen.tzinfo is not None and now-timedelta(days=2)<=seen<=now
    except (ValueError,TypeError):
        return False


def digest_events(rows, state, now):
    recorded={key for entry in state for key in entry['keys']}
    notified={key for entry in state for key in entry['notices']}
    today=now.astimezone(ITALY).date().isoformat()
    clock=now.astimezone(ITALY).strftime('%H:%M')
    candidate=[]
    for row in rows:
        keys=notification_keys(row)
        identities={fingerprint(key) for key in keys}
        known=bool(identities & notified)
        change=row.get('replaced_by') or {}
        kind=change.get('type')
        if known and kind in ACTIONABLE_CHANGES and public_http_url(change.get('url','')):
            version=iso_date(change.get('deadline',''))+'|'+url_key(change['url'])
            candidate.append((0,kind.capitalize(),row['title'],change['url'],change.get('deadline'),None,
                              event_keys(keys,kind,version),identities))
        dates=live_deadlines(row,today,clock)
        if dates and public_http_url(row.get('url','')) and (known or recent(row,now)):
            date,hour=dates[0]
            version=json.dumps(dates,separators=(',',':'))
            candidate.append((1,'Scadenza aggiornata' if known else 'Nuovo bando',row['title'],row['url'],date,hour,
                              event_keys(keys,'deadline',version),identities))
    chosen=[]
    size=len('PsicoAvvisi\nBandi e aggiornamenti documentati\n')
    for priority,label,title,url,date,hour,keys,identities in sorted(candidate,key=lambda job:(job[0],job[4] or '',job[3])):
        if recorded & keys:
            continue
        detail=f'\nTermine: {date}'+(f' ore {hour}' if hour else '') if date else ''
        title=' '.join(title.split())[:180]
        body=f'{label} · {title}{detail}\n{url}'
        if size+len(body)+2>3800:
            continue
        chosen.append({'keys':sorted(keys),'notices':sorted(identities),'text':body})
        recorded.update(keys)
        size+=len(body)+2
        if len(chosen)==MAX_DIGEST:
            break
    return chosen


def iso_date(value):
    return value if isinstance(value,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',value) else ''


def telegram_result(token, chat, message):
    try:
        reply=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',
                            json={'chat_id':chat,'text':message,'link_preview_options':{'is_disabled':True}},
                            timeout=(4,12),allow_redirects=False)
        payload=reply.json()
        if reply.ok and payload.get('ok') is True:
            return 'sent'
        if 400<=reply.status_code<500 and payload.get('ok') is False:
            return 'rejected'
    except (requests.RequestException,ValueError,AttributeError):
        pass
    return 'uncertain'


def save_and_push(path,state,description):
    temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
    temporary.replace(path)
    subprocess.run(['git','add','--',str(path)],check=True)
    subprocess.run(['git','commit','-m',description],check=True)
    subprocess.run(['git','push','origin',f'HEAD:{os.environ["GITHUB_REF"]}'],check=True)


def send_digest(events,state,path,token,chat,now,persist=save_and_push,send=telegram_result):
    if not events:
        return 'empty'
    pending=[{'keys':item['keys'],'notices':item['notices'],'state':'pending','date':now.isoformat()} for item in events]
    queue=[*state,*pending]
    # Commit the attempt first, so retries of a timed-out run cannot deliver the same notice twice.
    persist(path,queue,'Registra il tentativo di notifica Telegram')
    body='PsicoAvvisi\nBandi e aggiornamenti documentati\n\n'+'\n\n'.join(item['text'] for item in events)
    result=send(token,chat,body)
    if result=='rejected':
        persist(path,state,'Consente di riprovare la notifica Telegram rifiutata')
    elif result=='sent':
        for item in pending:
            item['state']='sent'
        persist(path,queue,'Conferma la consegna Telegram')
    return result


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('archive',type=Path)
    cli.add_argument('--state',type=Path,default=Path('telegram_state.json'))
    cli.add_argument('--send',action='store_true')
    args=cli.parse_args()
    token,chat=os.environ.get('PSICO_TELEGRAM_BOT_TOKEN'),os.environ.get('PSICO_TELEGRAM_CHAT_ID')
    enabled=bool(args.send and token and chat)
    if enabled and (os.environ.get('GITHUB_REF')!='refs/heads/main' or not re.fullmatch(r'\d+:[\w-]{25,}',token) or not re.fullmatch(r'-?\d+',chat)):
        cli.error('Invio consentito solo da main con il token del bot e l’identificativo numerico della chat.')
    now=datetime.now(timezone.utc)
    state=json.loads(args.state.read_text()) if args.state.exists() else []
    rows=json.loads(args.archive.read_text())['notices']
    events=digest_events(rows,state,now)
    if not enabled:
        print(f'Anteprima Telegram: {len(events)} avvisi. Invio da attivare con i segreti GitHub.')
        return
    result=send_digest(events,state,args.state,token,chat,now)
    print(f'Telegram: {result}. Avvisi in questa elaborazione: {len(events)}.')
    if result in {'uncertain','rejected'}:
        print('::warning::Telegram non ha confermato il riepilogo.')


if __name__=='__main__':
    main()
