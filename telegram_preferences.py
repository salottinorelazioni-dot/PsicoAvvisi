"""Encrypted single-owner Telegram settings in a separate state branch."""
import base64, hashlib, json
import requests
from territory import LAZIO, LAZIO_AREAS, in_scope

REPOSITORY='salottinorelazioni-dot/PsicoAvvisi'
API='https://api.github.com/repos/'+REPOSITORY
BRANCH='telegram-settings'
PATH='telegram_preferences.enc'
PROVINCES=('Tutte','Avellino','Benevento','Caserta','Napoli','Salerno','Campania','Lazio',*LAZIO)
SECTORS=('Tutti','Scuole','Sanità','Enti pubblici','Ordine professionale','Terzo settore')
DEFAULT={'province':'Tutte','sector':'Tutti','paused':False,'reminders':True}

class ConfigurationError(RuntimeError):pass

def validate(data):
    if not isinstance(data,dict) or set(data)!=set(DEFAULT):
        raise ConfigurationError('Configurazione non valida')
    if data['province'] not in PROVINCES or data['sector'] not in SECTORS:
        raise ConfigurationError('Filtro non valido')
    if type(data['paused']) is not bool or type(data['reminders']) is not bool:
        raise ConfigurationError('Configurazione non valida')
    return dict(data)

def cipher(token,chat):
    from cryptography.fernet import Fernet
    key=hashlib.sha256(('PsicoAvvisi/settings/v1\0'+token+'\0'+chat).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))

def encode(data,token,chat):
    return cipher(token,chat).encrypt(json.dumps(validate(data),sort_keys=True).encode()).decode()

def decode(content,token,chat):
    try:
        return validate(json.loads(cipher(token,chat).decrypt(content.encode())))
    except Exception:
        raise ConfigurationError('Impostazioni non decifrabili; ripristino necessario') from None

def github(token,method,path,body=None,allowed=(200,)):
    if not token:raise ConfigurationError('Autorizzazione GitHub assente')
    try:
        response=requests.request(method,API+path,headers={
            'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json',
            'X-GitHub-Api-Version':'2022-11-28'},json=body,timeout=(4,12),allow_redirects=False)
        if response.status_code not in allowed:raise ConfigurationError('Richiesta GitHub non confermata')
        if response.status_code in (204,404) or not response.content:return response.status_code,None
        return response.status_code,response.json()
    except (requests.RequestException,ValueError):
        raise ConfigurationError('Risposta GitHub non disponibile') from None

def load(token,bot,chat):
    status,data=github(token,'GET','/contents/'+PATH+'?ref='+BRANCH,allowed=(200,404))
    if status==404:
        github(token,'GET','/git/ref/heads/main')
        return dict(DEFAULT)
    try:return decode(base64.b64decode(data['content']).decode(),bot,chat)
    except (ValueError,TypeError,KeyError):raise ConfigurationError('Impostazioni non leggibili') from None

def save(token,bot,chat,data):
    encrypted=encode(data,bot,chat)
    status,_=github(token,'GET','/git/ref/heads/'+BRANCH,allowed=(200,404))
    if status==404:
        _,main=github(token,'GET','/git/ref/heads/main')
        github(token,'POST','/git/refs',{'ref':'refs/heads/'+BRANCH,'sha':main['object']['sha']},allowed=(201,))
    status,existing=github(token,'GET','/contents/'+PATH+'?ref='+BRANCH,allowed=(200,404))
    body={'message':'Aggiorna configurazione cifrata Telegram','branch':BRANCH,
          'content':base64.b64encode(encrypted.encode()).decode()}
    if status==200:body['sha']=existing['sha']
    github(token,'PUT','/contents/'+PATH,body,allowed=(200,201))

def matches(row,prefs):
    area=prefs['province']
    province=row.get('province')
    return (in_scope(row) and (area=='Tutte' or (province in LAZIO_AREAS if area=='Lazio' else province==area)) and
            (prefs['sector']=='Tutti' or row.get('sector')==prefs['sector']))
