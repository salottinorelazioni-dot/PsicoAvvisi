"""Discover a single authorized Cloudflare account and prepare workers.dev.
No billing operations, no secret retrieval, no printing external API payloads.
"""
import os,re,secrets
from pathlib import Path
import requests

API='https://api.cloudflare.com/client/v4'
class SetupError(RuntimeError):pass

def call(token,method,path,body=None):
    if not token:raise SetupError('Secret CLOUDFLARE_API_TOKEN mancante')
    try:
        r=requests.request(method,API+path,headers={'Authorization':'Bearer '+token},
                           json=body,timeout=(5,15),allow_redirects=False)
        d=r.json()
        if not isinstance(d,dict):raise SetupError('Risposta Cloudflare non valida')
        return r.status_code,d
    except (requests.RequestException,ValueError):
        raise SetupError('API Cloudflare non raggiungibile') from None

def discover(token,configured=''):
    if configured:
        if not re.fullmatch(r'[0-9a-fA-F]{32}',configured):raise SetupError('Account ID non valido')
        return configured
    status,d=call(token,'GET','/accounts?per_page=50&page=1')
    rows=d.get('result')
    if status!=200 or d.get('success') is not True or not isinstance(rows,list):
        raise SetupError('Lettura account Cloudflare non autorizzata')
    if len(rows)!=1 or d.get('result_info',{}).get('total_count',len(rows))!=1:
        raise SetupError('Account non univoco: impostare CLOUDFLARE_ACCOUNT_ID')
    account=rows[0].get('id','')
    if not re.fullmatch(r'[a-fA-F0-9]{32}',account):raise SetupError('Account ID non valido')
    return account

def subdomain(token,account):
    path='/accounts/'+account+'/workers/subdomain'
    status,d=call(token,'GET',path)
    result=d.get('result') or {}
    existing=result.get('subdomain','') if isinstance(result,dict) else ''
    if status==200 and d.get('success') is True and re.fullmatch(r'[a-z0-9-]+',existing or ''):
        return existing,False
    missing=(status==200 and d.get('success') is True and not existing) or (
        status==404 and any(isinstance(e,dict) and e.get('code')==10007 for e in d.get('errors',[])))
    if not missing:raise SetupError('Sottodominio non verificabile: nessuna modifica effettuata')
    name='psicoavvisi-'+secrets.token_hex(5)
    status,d=call(token,'PUT',path,{'subdomain':name})
    if status not in (200,201) or d.get('success') is not True or (d.get('result') or {}).get('subdomain')!=name:
        raise SetupError('Creazione sottodominio non confermata; verificare Workers Free nel pannello')
    return name,True

def main():
    try:
        token=os.environ.get('CLOUDFLARE_API_TOKEN','')
        account=discover(token,os.environ.get('CLOUDFLARE_ACCOUNT_ID',''))
        print('::add-mask::'+account)
        print('Account Cloudflare individuato automaticamente.')
        _,created=subdomain(token,account)
        print('Sottodominio workers.dev '+('creato' if created else 'già configurato')+'.')
        with Path(os.environ['GITHUB_ENV']).open('a') as f:f.write('CLOUDFLARE_ACCOUNT_ID='+account+'\n')
        pat=os.environ.get('PSICO_GITHUB_ACTIONS_TOKEN','')
        ready=bool(re.fullmatch(r'github_pat_[A-Za-z0-9_]{20,250}',pat))
        with Path(os.environ['GITHUB_OUTPUT']).open('a') as f:f.write('ready='+str(ready).lower()+'\n')
        if ready:print('Autorizzazione GitHub presente: si procede al collaudo di attivazione.')
        else:print('::notice::Manca soltanto il secret PSICO_GITHUB_ACTIONS_TOKEN. Il polling resta attivo.')
    except (SetupError,KeyError,OSError,TypeError):
        raise SystemExit('Configurazione Cloudflare non confermata. Nessuna credenziale esposta.') from None

if __name__=='__main__':main()
