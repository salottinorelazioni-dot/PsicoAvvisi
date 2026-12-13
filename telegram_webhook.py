"""Safe handoff between GitHub polling and the Cloudflare Worker.
All credentials come from environment secrets. Never print HTTP responses.
"""
import argparse,hashlib,json,os,re,time
from pathlib import Path
from urllib.parse import urlsplit
import requests
from telegram_digest import telegram_read,TOKEN,CHAT_ID
from telegram_preferences import ConfigurationError,github,load,save,validate
from telegram_bot import COMMANDS

WORKER='psicoavvisi-telegram'
HOST=re.compile(r'psicoavvisi-telegram\.[a-z0-9-]+\.workers\.dev')
POLLING='/actions/workflows/telegram-bot.yml'

def derived(bot,chat,purpose):
    return hashlib.sha256(('PsicoAvvisi/worker/v1/'+purpose+'\0'+bot+'\0'+chat).encode()).hexdigest()

def origin(url):
    p=urlsplit(url)
    if p.scheme!='https' or not HOST.fullmatch(p.netloc) or p.path!='/telegram' or p.query or p.fragment:
        raise ConfigurationError('Webhook non riconosciuto')
    return 'https://'+p.netloc

def info(bot):
    data=telegram_read(bot,'getWebhookInfo')
    if not isinstance(data,dict) or not isinstance(data.get('url'),str):
        raise ConfigurationError('Stato webhook non verificabile')
    return data['url']

def worker_call(base,path,bot,chat,method='GET',body=None):
    if origin(base+'/telegram')!=base:raise ConfigurationError('Destinazione non valida')
    try:
        r=requests.request(method,base+path,headers={'Authorization':'Bearer '+derived(bot,chat,'control')},
             json=body,timeout=(4,15),allow_redirects=False)
        if not r.ok:
            if path=='/admin/health' and r.status_code==503:
                try:
                    checks=r.json().get('checks',{})
                    if isinstance(checks,dict):print('Verifica servizi: '+', '.join(k+'='+str(checks.get(k) is True) for k in ('archive','github','bot','chat')))
                except (ValueError,TypeError,AttributeError):pass
            print('Worker '+path+' HTTP '+str(r.status_code))
            raise ConfigurationError('Worker non confermato')
        return r.json()
    except (requests.RequestException,ValueError):
        raise ConfigurationError('Worker non raggiungibile') from None

def wait_worker(base,path,bot,chat,method='GET',body=None):
    # A new workers.dev hostname and its TLS route can take time to propagate.
    # Only idempotent preference import before webhook registration and health reads.
    for attempt in range(5):
        try:return worker_call(base,path,bot,chat,method,body)
        except ConfigurationError:
            if attempt==4:raise
            print('Worker in verifica; nuovo tentativo '+str(attempt+2))
            time.sleep(5*(attempt+1))

def preferences(gh,bot,chat):
    url=info(bot)
    if not url:return load(gh,bot,chat)
    return validate(worker_call(origin(url),'/admin/preferences',bot,chat))

def cloudflare_origin(account,token):
    if not re.fullmatch(r'[a-fA-F0-9]{32}',account) or not token:raise ConfigurationError('Configurazione Cloudflare mancante')
    try:
        r=requests.get('https://api.cloudflare.com/client/v4/accounts/'+account+'/workers/subdomain',
            headers={'Authorization':'Bearer '+token},timeout=(4,12),allow_redirects=False)
        d=r.json();sub=d.get('result',{}).get('subdomain','')
        if not r.ok or d.get('success') is not True or not re.fullmatch(r'[a-z0-9-]+',sub):
            raise ConfigurationError('Sottodominio workers.dev non configurato')
        return origin('https://'+WORKER+'.'+sub+'.workers.dev/telegram')
    except (requests.RequestException,ValueError,TypeError):
        raise ConfigurationError('Cloudflare non verificabile') from None

def prepare(path,bot,chat,pat):
    if not TOKEN.fullmatch(bot) or not CHAT_ID.fullmatch(chat) or int(chat)<=0 or not re.fullmatch(r'github_pat_[A-Za-z0-9_]{20,250}',pat):
        raise ConfigurationError('Segreti Telegram/GitHub mancanti o non validi')
    # Read permission is checked before uploading the token. Write permission is
    # tested by the actual /cerca command, never by a real scan during deploy.
    github(pat,'GET','/actions/workflows/scan.yml/runs?branch=main&per_page=1')
    data={'BOT_TOKEN':bot,'CHAT_ID':chat,'GITHUB_ACTIONS_TOKEN':pat,
          'WEBHOOK_SECRET':derived(bot,chat,'webhook'),'CONTROL_SECRET':derived(bot,chat,'control')}
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as stream:json.dump(data,stream)

def activate(base,bot,chat,gh):
    print('Verifica configurazione Telegram esistente.')
    before=info(bot)
    if before and before!=base+'/telegram':raise ConfigurationError('Esiste un webhook diverso; nessuna modifica')
    if not before:
        prefs=load(gh,bot,chat)
        print('Migrazione preferenze cifrate.')
        if wait_worker(base,'/admin/import',bot,chat,'POST',prefs)!={'ready':True}:
            raise ConfigurationError('Migrazione non confermata')
    print('Collaudo servizi Worker.')
    if wait_worker(base,'/admin/health',bot,chat)!={'ready':True}:
        raise ConfigurationError('Collaudo Worker non riuscito')
    print('Configurazione menu Telegram.')
    if telegram_read(bot,'setMyCommands',{'scope':{'type':'chat','chat_id':int(chat)},
        'commands':[{'command':k,'description':v} for k,v in COMMANDS.items()]}) is not True:
        raise ConfigurationError('Menu Telegram non confermato')
    print('Registrazione webhook dopo collaudo.')
    if telegram_read(bot,'setWebhook',{'url':base+'/telegram','secret_token':derived(bot,chat,'webhook'),
            'max_connections':1,'allowed_updates':['message'],'drop_pending_updates':False}) is not True:
        raise ConfigurationError('Attivazione webhook non confermata')
    if info(bot)!=base+'/telegram':raise ConfigurationError('Webhook non verificato')
    # Poller also checks the webhook as defense in depth. If disabling fails, no getUpdates calls.
    try:github(gh,'PUT',POLLING+'/disable',allowed=(204,))
    except ConfigurationError:print('::warning::Polling non disabilitato; la guardia webhook impedisce doppia ricezione.')
    print('Webhook Telegram verificato. Worker attivo; scansione regionale invariata.')

def rollback(bot,chat,gh):
    url=info(bot)
    if url:
        prefs=validate(worker_call(origin(url),'/admin/preferences',bot,chat))
        save(gh,bot,chat,prefs)
        if telegram_read(bot,'deleteWebhook',{'drop_pending_updates':False}) is not True or info(bot):
            raise ConfigurationError('Disattivazione webhook non confermata')
    github(gh,'PUT',POLLING+'/enable',allowed=(204,))
    print('Polling Telegram ripristinato; preferenze conservate.')

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['prepare','activate','rollback']);p.add_argument('--secrets-file',type=Path);a=p.parse_args()
    bot=os.environ.get('PSICO_TELEGRAM_BOT_TOKEN','');chat=os.environ.get('PSICO_TELEGRAM_CHAT_ID','');gh=os.environ.get('PSICO_GITHUB_TOKEN','')
    try:
        if not TOKEN.fullmatch(bot) or not CHAT_ID.fullmatch(chat) or int(chat)<=0 or not gh:raise ConfigurationError('Configurazione mancante')
        if a.mode=='prepare':
            cloudflare_origin(os.environ.get('CLOUDFLARE_ACCOUNT_ID',''),os.environ.get('CLOUDFLARE_API_TOKEN',''))
            prepare(a.secrets_file,bot,chat,os.environ.get('PSICO_GITHUB_ACTIONS_TOKEN',''))
        elif a.mode=='activate':
            base=cloudflare_origin(os.environ.get('CLOUDFLARE_ACCOUNT_ID',''),os.environ.get('CLOUDFLARE_API_TOKEN',''))
            activate(base,bot,chat,gh)
        else:rollback(bot,chat,gh)
    except (ConfigurationError,OSError,ValueError,TypeError,KeyError):
        raise SystemExit('Configurazione webhook non confermata. Nessuna credenziale esposta. Verifica segreti e stato del workflow.') from None
if __name__=='__main__':main()
