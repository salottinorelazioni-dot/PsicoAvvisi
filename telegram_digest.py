"""Send one opt-in Telegram digest from the published archive."""
import argparse
from datetime import datetime, timedelta, timezone
from getpass import getpass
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
REMINDER_DAYS = 3
TOKEN = re.compile(r'\d+:[\w-]{25,}',re.ASCII)
CHAT_ID = re.compile(r'-?\d+',re.ASCII)
USERNAME = re.compile(r'[a-zA-Z0-9_]{5,32}')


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


def digest_events(rows, state, now, reminders=True):
    recorded={key for entry in state for key in entry['keys']}
    notified={key for entry in state for key in entry['notices']}
    local=now.astimezone(ITALY)
    today=local.date().isoformat()
    clock=local.strftime('%H:%M')
    notified_today=set()
    for entry in state:
        try:
            sent_at=datetime.fromisoformat(entry['date'])
            day=sent_at.astimezone(ITALY).date() if sent_at.tzinfo else local.date()
        except (KeyError, TypeError, ValueError):
            day=local.date()
        if day==local.date():
            notified_today.update(entry['notices'])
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
        destination=next((url for url in (row.get('primary_document_url'),row.get('url'))
                          if url and public_http_url(url)),'')
        if dates and destination and (known or recent(row,now)):
            date,hour=dates[0]
            version=json.dumps(dates,separators=(',',':'))
            candidate.append((1,'Scadenza aggiornata' if known else 'Nuovo bando',row['title'],destination,date,hour,
                              event_keys(keys,'deadline',version),identities))
            try:
                remaining=(datetime.fromisoformat(date).date()-local.date()).days
            except ValueError:
                continue
            if reminders and known and not identities & notified_today and 0<=remaining<=REMINDER_DAYS:
                label='Scade oggi' if remaining==0 else 'In scadenza'
                candidate.append((2,label,row['title'],destination,date,hour,
                                  event_keys(keys,'reminder',date+'|'+hour),identities))
    chosen=[]
    chosen_notices=set()
    size=len('PsicoAvvisi\nBandi e aggiornamenti documentati\n')
    for priority,label,title,url,date,hour,keys,identities in sorted(candidate,key=lambda job:(job[0],job[4] or '',job[3])):
        if recorded & keys or (priority==2 and identities & chosen_notices):
            continue
        detail=f'\nTermine: {date}'+(f' ore {hour}' if hour else '') if date else ''
        title=' '.join(title.split())[:180]
        body=f'{label} · {title}{detail}\n{url}'
        if size+len(body)+2>3800:
            continue
        chosen.append({'keys':sorted(keys),'notices':sorted(identities),'text':body})
        recorded.update(keys)
        chosen_notices.update(identities)
        size+=len(body)+2
        if len(chosen)==MAX_DIGEST:
            break
    return chosen


def iso_date(value):
    return value if isinstance(value,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',value) else ''


def telegram_read(token, method, data=None):
    """Read Bot API metadata without exposing responses or credentials in logs."""
    try:
        reply=requests.post(f'https://api.telegram.org/bot{token}/{method}',
                            json=data or {},timeout=(4,9),allow_redirects=False)
        payload=reply.json()
        if reply.ok and isinstance(payload,dict) and payload.get('ok') is True:
            return payload.get('result')
    except (requests.RequestException,ValueError):
        pass
    return None


def public_config(token, chat):
    if not token:
        return {'status':'missing'}
    if not TOKEN.fullmatch(token):
        return {'status':'unavailable'}
    bot=telegram_read(token,'getMe')
    username=bot.get('username') if isinstance(bot,dict) else None
    if not isinstance(username,str) or not USERNAME.fullmatch(username):
        return {'status':'unavailable'}
    status='chat_missing'
    if chat:
        result=telegram_read(token,'getChat',{'chat_id':chat}) if CHAT_ID.fullmatch(chat) else None
        status='ready' if isinstance(result,dict) and str(result.get('id'))==chat else 'unavailable'
    return {'status':status,'username':username}


def find_chat(token, code):
    updates=telegram_read(token,'getUpdates',{'allowed_updates':['message'],'limit':100,'timeout':0})
    if not isinstance(updates,list):
        return None
    # Match an explicit one-time phrase to the private chat, even if other users sent updates.
    matches={message['chat']['id'] for update in updates
             if (message:=update.get('message',{})).get('text')==f'/start {code}'
             and message.get('chat',{}).get('type')=='private'
             and isinstance(message['chat'].get('id'),int)}
    return next(iter(matches)) if len(matches)==1 else None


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
    cli.add_argument('archive',type=Path,nargs='?')
    cli.add_argument('--state',type=Path,default=Path('telegram_state.json'))
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument('--send',action='store_true')
    mode.add_argument('--public-config',type=Path)
    mode.add_argument('--find-chat',metavar='CODICE')
    args=cli.parse_args()
    token,chat=os.environ.get('PSICO_TELEGRAM_BOT_TOKEN'),os.environ.get('PSICO_TELEGRAM_CHAT_ID')
    if args.public_config:
        config=public_config(token,chat)
        args.public_config.write_text(json.dumps(config)+'\n')
        print('Telegram, verifica della configurazione:',config['status'])
        return
    if args.find_chat:
        if os.environ.get('GITHUB_ACTIONS') or not re.fullmatch(r'[A-Za-z0-9_-]{12,64}',args.find_chat):
            cli.error('Usa un codice da 12 a 64 caratteri su un computer personale.')
        token=token or getpass('Token del bot Telegram: ')
        if not TOKEN.fullmatch(token):
            cli.error('Token non valido.')
        matched=find_chat(token,args.find_chat)
        if matched is None:
            cli.error('Chat privata non identificata. Invia /start con il codice e verifica che il bot sia dedicato.')
        print(matched)
        return
    if args.archive is None:
        cli.error('Indica il file dell’archivio.')
    enabled=bool(args.send and token and chat)
    if enabled and (os.environ.get('GITHUB_REF')!='refs/heads/main' or not TOKEN.fullmatch(token) or not CHAT_ID.fullmatch(chat)):
        cli.error('Invio consentito solo da main con il token del bot e l’identificativo numerico della chat.')
    now=datetime.now(timezone.utc)
    state=json.loads(args.state.read_text()) if args.state.exists() else []
    rows=json.loads(args.archive.read_text())['notices']
    reminders=True
    if enabled:
        from telegram_preferences import matches, ConfigurationError
        from telegram_webhook import preferences as load_preferences
        try:
            preferences=load_preferences(os.environ.get('PSICO_GITHUB_TOKEN',''),token,chat)
        except ConfigurationError:
            print('::warning::Impostazioni Telegram non verificabili; invio sospeso per rispettare le preferenze.')
            return
        if preferences['paused']:
            print('Telegram: notifiche in pausa.')
            return
        rows=[row for row in rows if matches(row,preferences)]
        reminders=preferences['reminders']
    events=digest_events(rows,state,now,reminders=reminders)
    if not enabled:
        print(f'Anteprima Telegram: {len(events)} avvisi. Invio da attivare con i segreti GitHub.')
        return
    result=send_digest(events,state,args.state,token,chat,now)
    print(f'Telegram: {result}. Avvisi in questa elaborazione: {len(events)}.')
    if result in {'uncertain','rejected'}:
        print('::warning::Telegram non ha confermato il riepilogo.')


if __name__=='__main__':
    main()
