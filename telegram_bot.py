"""Bounded command receiver for the configured private Telegram chat."""
import argparse, json, os
from datetime import datetime,timedelta,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from telegram_digest import telegram_read, TOKEN, CHAT_ID, recent
from telegram_preferences import (ConfigurationError, DEFAULT, PROVINCES, SECTORS,
                                  github, load, save, REPOSITORY)
from notify_preview import live_deadlines
from scanner import public_http_url
from territory import LAZIO_AREAS, in_scope

SITE='https://salottinorelazioni-dot.github.io/PsicoAvvisi/'
WORKFLOW='/actions/workflows/scan.yml'
COMMANDS={'start':'Menu principale','bandi':'Bandi aperti','nuovi':'Nuovi bandi',
          'scuole':'Bandi scolastici','sanita':'Bandi sanitari','napoli':'Bandi Napoli','lazio':'Bandi scolastici Lazio',
          'scadenze':'Scadenze nei prossimi 7 giorni','cerca':'Avvia ricerca regionale',
          'stato':'Stato della ricerca','impostazioni':'Preferenze notifiche','aiuto':'Comandi disponibili'}
BUTTONS={'Bandi aperti':'/bandi','Nuovi bandi':'/nuovi','Scuole':'/scuole','Sanità':'/sanita',
         'Napoli':'/napoli','Lazio (scuole)':'/lazio','Scadenze':'/scadenze','Nuova ricerca':'/cerca',
         'Stato ricerca':'/stato','Impostazioni':'/impostazioni','Menu':'/start'}
MENU={'keyboard':[['Bandi aperti','Nuovi bandi'],['Scuole','Sanità'],['Napoli','Lazio (scuole)'],
                  ['Scadenze','Stato ricerca'],['Nuova ricerca','Impostazioni']],
      'resize_keyboard':True,'is_persistent':True}
ROME=ZoneInfo('Europe/Rome')

def authorized(update,chat):
    msg=update.get('message') or {}
    return (msg.get('chat',{}).get('type')=='private'
            and str(msg.get('chat',{}).get('id'))==chat
            and str(msg.get('from',{}).get('id'))==chat
            and not msg.get('from',{}).get('is_bot')
            and isinstance(msg.get('text'),str))

def listing(archive,command,now):
    local=now.astimezone(ROME)
    today=local.date().isoformat()
    end=(local.date()+timedelta(days=7)).isoformat()
    result=[]
    for row in archive['notices']:
        if not in_scope(row):continue
        if command=='/lazio' and row.get('province') not in LAZIO_AREAS:continue
        if command=='/scuole' and row.get('sector')!='Scuole':continue
        if command=='/sanita' and row.get('sector')!='Sanità':continue
        if command=='/napoli' and row.get('province')!='Napoli':continue
        if command=='/nuovi' and not recent(row,now):continue
        dates=live_deadlines(row,today,local.strftime('%H:%M'))
        if not dates or (command=='/scadenze' and dates[0][0]>end):continue
        url=next((x for x in (row.get('primary_document_url'),row.get('url')) if x and public_http_url(x)),None)
        if not url:continue
        title=' '.join(row.get('title','Avviso').split())[:160]
        place=' · '.join(str(row.get(k,'') or '') for k in ('province','entity')).strip(' ·')[:120]
        d,h=dates[0]
        result.append((d,h,title,place,url))
    result=sorted(set(result))
    if not result:return 'Nessun bando aperto con scadenza verificata per questa selezione.\n'+SITE
    out=f'{len(result)} bandi verificati (massimo 8 mostrati)'
    for d,h,title,place,url in result[:8]:
        part=f'\n\n{title}\n{place}\nScadenza: {d}'+(f' ore {h}' if h else '')+'\n'+url
        if len(out)+len(part)+len(SITE)>3600:break
        out+=part
    return out+'\n\nArchivio completo: '+SITE

def runs(gh):
    _,result=github(gh,'GET',WORKFLOW+'/runs?branch=main&per_page=20')
    rows=result.get('workflow_runs') if isinstance(result,dict) else None
    if not isinstance(rows,list):raise ConfigurationError('Stato ricerca non disponibile')
    return rows

def active(rows):
    return next((r for r in rows if r.get('status')!='completed'),None)

def scan_status(gh,archive):
    current=active(runs(gh))
    scan=archive.get('last_scan')
    try: stamp=datetime.fromisoformat(scan).astimezone(ROME).strftime('%d/%m/%Y %H:%M')
    except (ValueError,TypeError):stamp='non disponibile'
    return ('Scansione o pubblicazione in corso.' if current else 'Nessuna scansione o pubblicazione in corso.')+'\nUltima scansione registrata: '+stamp

def trigger(gh,now):
    rows=runs(gh)
    if active(rows):return 'Una scansione o pubblicazione è già in corso. Usa Stato ricerca.'
    for r in rows:
        if r.get('event')!='workflow_dispatch':continue
        try:
            if now-datetime.fromisoformat(r['created_at'].replace('Z','+00:00'))<timedelta(minutes=15):
                return 'Una richiesta manuale è stata registrata negli ultimi 15 minuti. Controlla lo stato prima di riprovare.'
        except (ValueError,KeyError,TypeError):continue
    github(gh,'POST',WORKFLOW+'/dispatches',{'ref':'main','inputs':{'mode':'force_scan'}},allowed=(200,204))
    return 'Nuova ricerca richiesta a GitHub. I risultati arriveranno dopo la scansione e la pubblicazione.'

def settings_menu(p):
    return ('Notifiche automatiche: '+('in pausa' if p['paused'] else 'attive')+
            '\nProvincia: '+p['province']+'\nSettore: '+p['sector']+
            '\nPromemoria: '+('attivi' if p['reminders'] else 'disattivati')+
            '\nLazio: solo scuole. Scegli un filtro per le notifiche automatiche; usa il menu per consultare i bandi.',
            {'keyboard':[['Provincia: '+x for x in PROVINCES[i:i+2]] for i in range(0,len(PROVINCES),2)]+
                        [['Settore: '+x] for x in (('Scuole',) if p['province'] in LAZIO_AREAS else SECTORS)]+[['Pausa notifiche','Riprendi notifiche'],
                         ['Promemoria sì','Promemoria no'],['Ripristina filtri','Menu']],
             'resize_keyboard':True})

def reply(text,archive,gh,bot,chat,now):
    command=BUTTONS.get(text,text).strip()
    if command.startswith('/'):command=command.split()[0].split('@')[0].lower()
    if command in ('/start','/aiuto'):
        return ('Benvenuto in PsicoAvvisi. Usa il menu per consultare i bandi verificati, controllare le scadenze o chiedere una nuova ricerca.\n'+SITE,MENU)
    if command in ('/bandi','/nuovi','/scuole','/sanita','/napoli','/lazio','/scadenze'):
        return listing(archive,command,now),MENU
    if command=='/stato':return scan_status(gh,archive),MENU
    if command=='/cerca':return trigger(gh,now),MENU
    if command=='Ripristina filtri':
        prefs=dict(DEFAULT);save(gh,bot,chat,prefs);return settings_menu(prefs)
    if (command=='/impostazioni' or command.startswith(('Provincia: ','Settore: ')) or
        command in ('Pausa notifiche','Riprendi notifiche','Promemoria sì','Promemoria no')):
        prefs=load(gh,bot,chat)
        if command=='/impostazioni':return settings_menu(prefs)
        if command.startswith('Provincia: ') and command[11:] in PROVINCES:
            prefs['province']=command[11:]
            if prefs['province'] in LAZIO_AREAS:prefs['sector']='Scuole'
        elif command.startswith('Settore: ') and command[9:] in SECTORS:
            if prefs['province'] in LAZIO_AREAS and command[9:]!='Scuole':return settings_menu(prefs)
            prefs['sector']=command[9:]
        elif command=='Pausa notifiche':prefs['paused']=True
        elif command=='Riprendi notifiche':prefs['paused']=False
        elif command=='Promemoria sì':prefs['reminders']=True
        elif command=='Promemoria no':prefs['reminders']=False
        else:return 'Filtro non riconosciuto.',MENU
        save(gh,bot,chat,prefs)
        return settings_menu(prefs)
    return 'Comando non riconosciuto. Usa il menu.',MENU

def process(bot,chat,gh,archive,now,setup=False,read=telegram_read,respond=reply):
    if setup:
        if read(bot,'setMyCommands',{'scope':{'type':'chat','chat_id':int(chat)},
             'commands':[{'command':k,'description':v} for k,v in COMMANDS.items()]}) is not True:
            raise ConfigurationError('Menu Telegram non confermato')
    updates=read(bot,'getUpdates',{'allowed_updates':['message'],'limit':20,'timeout':0})
    if not isinstance(updates,list):raise ConfigurationError('Ricezione Telegram non disponibile')
    updates=sorted((u for u in updates if type(u.get('update_id')) is int),key=lambda u:u['update_id'])
    handled=0;searched=False;last=None;unconfirmed=False
    for update in updates:
        last=update['update_id']
        if not authorized(update,chat):continue
        msg=update['message']['text'].strip()
        command=BUTTONS.get(msg,msg).split()[0].split('@')[0].lower() if msg else ''
        try:
            stale=(command=='/cerca' and (not isinstance(update['message'].get('date'),int)
                   or not 0<=now.timestamp()-update['message']['date']<=1800))
            if stale:
                answer,keyboard='Richiesta di scansione non recente. Premi di nuovo Nuova ricerca se necessario.',MENU
            elif command=='/cerca' and searched:
                answer,keyboard='Richiesta già elaborata in questo ciclo.',MENU
            else:
                if command=='/cerca':searched=True
                answer,keyboard=respond(msg,archive,gh,bot,chat,now)
        except ConfigurationError:
            answer,keyboard='Operazione non confermata. Controlla lo stato prima di riprovare. Per impostazioni non leggibili usa Ripristina filtri.',MENU
        delivery=read(bot,'sendMessage',{'chat_id':int(chat),'text':answer[:3900],
             'reply_markup':keyboard,'link_preview_options':{'is_disabled':True}})
        if isinstance(delivery,dict) and isinstance(delivery.get('message_id'),int):
            handled+=1
        else:
            unconfirmed=True
    if last is not None:
        if not isinstance(read(bot,'getUpdates',{'offset':last+1,'allowed_updates':['message'],'limit':1,'timeout':0}),list):
            raise ConfigurationError('Conferma ricezione non disponibile')
    if unconfirmed:raise ConfigurationError('Consegna di una o più risposte non confermata')
    return handled

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--setup',action='store_true')
    args=parser.parse_args()
    bot=os.environ.get('PSICO_TELEGRAM_BOT_TOKEN','')
    chat=os.environ.get('PSICO_TELEGRAM_CHAT_ID','')
    gh=os.environ.get('PSICO_GITHUB_TOKEN','')
    if os.environ.get('GITHUB_REPOSITORY')!=REPOSITORY or os.environ.get('GITHUB_REF')!='refs/heads/main':
        print('Telegram: esecuzione non autorizzata.');return
    if not TOKEN.fullmatch(bot) or not CHAT_ID.fullmatch(chat) or int(chat)<=0 or not gh:
        print('Telegram: configurazione privata mancante o non valida.');return
    try:
        archive=json.loads(Path('site/data.json').read_text())
        # A registered webhook and getUpdates are mutually exclusive.
        webhook=telegram_read(bot,'getWebhookInfo')
        if not isinstance(webhook,dict) or not isinstance(webhook.get('url'),str):
            raise ConfigurationError('Stato webhook non verificabile')
        if webhook['url']:
            print('Telegram: webhook attivo; polling non eseguito.')
            return
        count=process(bot,chat,gh,archive,datetime.now(timezone.utc),args.setup)
        print(f'Telegram: {count} comandi autorizzati elaborati.')
    except (ConfigurationError,OSError,ValueError):
        raise SystemExit('Telegram: operazione non confermata; nessuna credenziale esposta.') from None

if __name__=='__main__':main()
