"""Bounded public-link comparison; not an ingestion feed or recall benchmark.

No competitor descriptions or deadlines are saved, no authentication, private API,
or alternate route is used. A missing result is a diagnostic only. Robots errors
and ambiguous/empty layouts are reported rather than interpreted as zero hits.
"""
import json,re,time,os
from pathlib import Path
from datetime import datetime,date,timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit,urljoin
from bs4 import BeautifulSoup
import requests
from acquisition import load_robots
from dedup import url_key
from territory import CAMPANIA,LAZIO
from scanner import public_http_url
from version import VERSION

ROOT=Path(__file__).parent
STATE=ROOT/'monitoring/competition-latest.json'
ARI='https://ricerca-bandi-psicologia.vercel.app'
PSI='https://psigo.it'
UA=f'PsicoAvvisi/{VERSION} (public link comparison; no content republication)'
SCHOOL=re.compile(r'\b(?:istituto comprensivo|istituto scolastico|direzione didattica|circolo didattico|liceo|scuola (?:primaria|secondaria|dell.infanzia)|sportello (?:di ascolto|psicologico) scolastic|mentoring scolastic)\w*',re.I)
DETAIL=re.compile(r'/bandi/concorso/[a-f0-9-]{36}/?\Z',re.I)
JOB=re.compile(r'/lavoro-psicologi/[a-f0-9-]{36}/?\Z',re.I)
LABEL=re.compile(r'^(?:fonte ufficiale|vai al bando ufficiale|consulta (?:la )?fonte ufficiale|vai alla fonte ufficiale|annuncio originale|informazioni e candidatura presso la fonte|sito ufficiale|pagina ufficiale|consulta (?:il )?(?:bando|annuncio) originale)\b',re.I)
AREAS={'Campania':(*CAMPANIA,'Campania'),'Lazio':(*LAZIO,'Lazio')}
LIMIT=15
MONITOR_VERSION=7
RETRY_DAYS=7
MAX_RETRY_REFERENCES=160

def day():
    return datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()

def text(node):
    return ' '.join(node.stripped_strings)

def external(url,base):
    try:
        p=urlsplit(url)
        return (p.scheme=='https' and p.port in (None,443) and public_http_url(url)
                and p.hostname not in (urlsplit(ARI).hostname,urlsplit(PSI).hostname)
                and p.hostname!=urlsplit(base).hostname)
    except ValueError:return False

def links(html,base):
    soup=BeautifulSoup(html,'html.parser')
    for a in soup.select('a[href]'):
        label=text(a) or a.get('aria-label','')
        url=urljoin(base,a['href'])
        if external(url,base) and (LABEL.search(label) or label.startswith(urlsplit(url).hostname or '\x00')
               or label.startswith((urlsplit(url).hostname or '').removeprefix('www.'))):
            # Capture only the closest card with one heading, not all listing text.
            card=next((p for p in a.parents if p.name not in ('html','body') and
                      len(p.select('h1,h2,h3'))==1),None)
            yield url,text(card)[:1200] if card else ''

def scoped(url,context,region,registry):
    if region=='Campania':
        return bool(re.search(r'\b(?:Campania|Napoli|Caserta|Avellino|Benevento|Salerno)\b',context,re.I))
    # Lazio is exclusively compulsory/secondary schools, not universities,
    # clinical practice, generic private work or training courses.
    host=(urlsplit(url).hostname or '').lower()
    return host.endswith('.edu.it') or bool(SCHOOL.search(context)) or any(
        s.get('sector')=='Scuole' and s.get('province') in LAZIO
        and (urlsplit(s.get('url','')).hostname or '').removeprefix('www.')==host.removeprefix('www.')
        for s in registry if host)

def issuer(url,registry):
    key=url_key(url); host=(urlsplit(url).hostname or '').removeprefix('www.')
    matches=[s for s in registry if host and any(
        (urlsplit(base).hostname or '').removeprefix('www.')==host
        for base in [s.get('url',''),*s.get('alternate_start_urls',[])])]
    exact=[s for s in matches if any(url_key(base)==key for base in [s.get('url',''),*s.get('alternate_start_urls',[])])]
    chosen=exact if exact else matches
    return (chosen[0]['id'] if len(chosen)==1 else None,bool(exact))

class PublicReader:
    def __init__(self):
        self.session=requests.Session()
        self.session.headers.update({'User-Agent':UA,'Accept':'text/html,application/xhtml+xml'})
        self.policy={};self.last={};self.requests=0;self.blocked=set();self.browser=os.environ.get('COMPETITION_BROWSER')=='1'
    def close(self):self.session.close()
    def _reserve(self,url):
        parsed=urlsplit(url);base=f'{parsed.scheme}://{parsed.netloc}'
        if base not in (ARI,PSI) or base in self.blocked or self.requests>=85:
            raise RuntimeError('budget_o_accesso_sospeso')
        if base not in self.policy:
            rules,n,error=load_robots(self.session,base+'/robots.txt')
            self.requests+=n;self.policy[base]=rules
            if error:
                self.blocked.add(base);raise RuntimeError('robots_non_accessibile')
        policy=self.policy[base]
        if not policy.can_fetch(url,UA):raise RuntimeError('robots_non_consentito')
        delay=max(1,policy.crawl_delay(UA) or 0)
        if delay>6:raise RuntimeError('crawl_delay_superiore_al_budget')
        time.sleep(max(0,delay-(time.monotonic()-self.last.get(base,0))))
        self.requests+=1;self.last[base]=time.monotonic()
        return True
    def _browser_reserve(self,url):
        try:return self._reserve(url)
        except RuntimeError:return False
    def _denied(self,url):
        p=urlsplit(url);self.blocked.add(f"{p.scheme}://{p.netloc}")
    def rendered(self,url):
        if not self.browser:return ''
        if ARI in self.blocked:return ''
        try:
            from obscura_browser import executable,render
            binary=executable()
            if binary:
                html=render(self,url,ARI,binary,getattr(self,'initial',{}).get(url))
                if ARI in self.blocked:return ''
                if any(links(html,url)):
                    print('Confronto Arianna: Obscura',url)
                    return html
        except Exception as exc:
            print('Obscura indisponibile:',type(exc).__name__)
        if ARI in self.blocked:return ''
        print('Confronto Arianna: Chromium',url)
        from institutional_browser import arianna
        try:return arianna(url,UA,self._browser_reserve,self._denied) or ''
        except Exception:return ''
    def public_jobs(self,region):
        url=PSI+'/lavoro-psicologi'
        # Read the public server-rendered listing first. Its regional metadata
        # can be incomplete, so direct public references are a partial result.
        if not hasattr(self,'job_listing'):self.job_listing=self.get(url)
        html=self.job_listing
        if any(re.search(r'\bRegione\s*:\s*'+re.escape(region)+r'\b',context,re.I)
               or (region=='Campania' and scoped(original,context,region,[]))
               for original,context in links(html,url)):
            return [(url,html)],True
        if not self.browser:return None
        from institutional_browser import jobs
        try:
            result=jobs(url,UA,self._browser_reserve,region,self._denied)
            if PSI in self.blocked:raise RuntimeError('accesso_negato')
            return result
        except RuntimeError:raise
        except Exception as exc:raise RuntimeError('filtro_non_leggibile') from exc
    def get(self,url):
        self._reserve(url)
        parsed=urlsplit(url);base=f'{parsed.scheme}://{parsed.netloc}'
        with self.session.get(url,timeout=(5,10),allow_redirects=False,stream=True) as resp:
            if resp.status_code!=200:
                if resp.status_code in (401,403,429,503):self.blocked.add(base)
                raise RuntimeError('http_'+str(resp.status_code))
            if 'html' not in resp.headers.get('Content-Type','').lower():raise RuntimeError('non_html')
            data=bytearray()
            for chunk in resp.iter_content(65536):
                data.extend(chunk)
                if len(data)>2500000:raise RuntimeError('pagina_troppo_grande')
            html=data.decode(resp.encoding or 'utf-8',errors='replace')
            if base==ARI:self.initial={url:html}
            return html

def detail_urls(html,url,pattern):
    soup=BeautifulSoup(html,'html.parser')
    result=[]
    for a in soup.select('a[href]'):
        target=urljoin(url,a['href']);p=urlsplit(target)
        if p.scheme=='https' and p.netloc==urlsplit(PSI).netloc and pattern.fullmatch(p.path):
            result.append(target)
    return list(dict.fromkeys(result))

def psigo_empty_catalog(html,region):
    """Only trust an explicit, consistent empty state for the requested region."""
    soup=BeautifulSoup(html,'html.parser')
    for node in reversed(soup.select('script,style,template,noscript,[hidden],[aria-hidden="true"]')):
        node.decompose()
    heading=soup.find('h1')
    if not heading or not re.search(r'\b'+re.escape(region)+r'\s*$',text(heading),re.I):
        return False
    content=' '.join(text(soup).casefold().split())
    counts=re.findall(r'\b(\d+) band[oi] nel catalogo\b',content)
    return (counts==['0'] and 'nessun bando disponibile in questa categoria' in content
            and not soup.select('a[href*="/bandi/concorso/"]'))


def collect(reader,registry,today):
    observations={};reports=[]
    def record(url,context,region,label):
        if not scoped(url,context,region,registry):return
        source,listing=issuer(url,registry)
        key=comparison_key(url)
        if not key:return
        row=observations.setdefault(key,{'url':url,'source_id':source,'issuer_listing':listing,'region':region,'observed_in':[]})
        if label not in row['observed_in']:row['observed_in'].append(label)
    def report(label,region,url,pattern=None):
        status='ok';found=0;errors=0
        try:
            html=reader.get(url)
            if pattern:
                details=detail_urls(html,url,pattern)
                if len(details)>LIMIT:status='parziale_limite'
                if not details:
                    status='catalogo_vuoto' if psigo_empty_catalog(html,region) else 'risultati_non_leggibili'
                for target in details[:LIMIT]:
                    try:
                        rows=list(links(reader.get(target),target))
                        if not rows:errors+=1
                        for original,context in rows:
                            record(original,context,region,label);found+=1
                    except Exception:errors+=1
                if errors:status='parziale_dettagli'
            else:
                rows=list(links(html,url))
                if not rows and hasattr(reader,'rendered'):
                    rows=list(links(reader.rendered(url),url))
                if not rows:status='risultati_non_leggibili'
                for original,context in rows[:LIMIT]:
                    record(original,context,region,label);found+=1
                if len(rows)>LIMIT:status='parziale_limite'
        except Exception as exc:
            status=str(exc) if isinstance(exc,RuntimeError) else 'errore_rete'
        reports.append({'portal':label,'region':region,'status':status,'links_read':found,'detail_errors':errors})
    for region in ('Campania','Lazio'):
        report('Filo di Arianna',region,ARI+'/?region='+region)
        report('PsiGo',region,PSI+'/bandi/'+region.lower(),DETAIL)
    # Private jobs: interact only with the public regional filter and visible cards.
    for region in ('Campania','Lazio'):
        status='richiede_filtro_interattivo';found=0;errors=0
        if hasattr(reader,'public_jobs'):
            try:
                result=reader.public_jobs(region)
                if result:
                    details,truncated=result;status='parziale_limite' if truncated else 'ok'
                    if any(target==PSI+'/lavoro-psicologi' and any(
                            re.search(r'\bRegione\s*:\s*'+re.escape(region)+r'\b',ctx,re.I) or scoped(u,ctx,region,registry)
                            for u,ctx in links(body,target)) for target,body in details):status='parziale_elenco'
                    for target,html in details:
                        rows=list(links(html,target))
                        if not rows:errors+=1
                        for original,context in rows:
                            explicit=re.search(r'\bRegione\s*:\s*([\w-]+)',context,re.I)
                            if explicit and explicit[1].casefold()!=region.casefold():continue
                            if region=='Lazio' and target==PSI+'/lavoro-psicologi' and not explicit:continue
                            if scoped(original,context,region,registry):
                                record(original,context,region,'PsiGo – proposte di lavoro');found+=1
                    if errors:status='parziale_dettagli'
                    elif not found and status!='parziale_elenco':status='risultati_non_leggibili'
                elif getattr(reader,'browser',False):status='risultati_non_leggibili'
            except RuntimeError as exc:status=str(exc)
            except Exception:status='errore_rete'
        reports.append({'portal':'PsiGo – proposte di lavoro','region':region,'status':status,'links_read':found,'detail_errors':errors})
    return {'monitor_version':MONITOR_VERSION,'observed_on':today,'reports':reports,'observations':list(observations.values()),'requests':reader.requests}

def comparison_key(url):
    # Compare public aliases without changing archive IDs or saved favourites.
    key=url_key(url)
    m=re.fullmatch(r'sangiovannieruggi\.patisweb\.it/+page/(?:5|75)/details/(\d+)/[^/?]+',key)
    if m:return 'sangiovannieruggi.patisweb.it/details/'+m[1]
    m=re.fullmatch(r'([a-z0-9-]+\.teamtailor\.com)/jobs/(\d+)-[^/?]+',key)
    if m:return m[1]+'/jobs/'+m[2]
    return key

def compare(data,snapshot,today=None):
    today=today or day()
    rows=data.get('notices',[])
    active={}
    for row in rows:
        for u in (row.get('url'),*row.get('alternate_urls',[]),*row.get('documents',[])):
            k=comparison_key(u)
            if k:active.setdefault(k,[]).append(row)
    diagnostics={row.get('id'):row for row in data.get('sources',[])}
    checks=[]
    for entry in snapshot.get('observations',[]):
        matches=active.get(comparison_key(entry['url']),[])
        if entry['issuer_listing']:status='solo_pagina_ente'
        elif any(r.get('status')=='scadenza rilevata' and r.get('deadline_document_read') is True
                 and (r.get('deadline') or '')>=today for r in matches):status='verificato'
        elif matches:status='archivio_altro_stato'
        else:status='mancante'
        reason=None
        if status=='mancante':
            diag=diagnostics.get(entry.get('source_id'))
            if diag and not diag.get('pages'):reason='fonte_non_raggiunta'
            elif entry.get('source_id'):reason='fonte_registrata_senza_corrispondenza'
            else:reason='fonte_da_censire'
        checks.append({**entry,'state':status,'reason':reason})
    return {**snapshot,'observations':checks,'matched':sum(c['state'] in ('verificato','archivio_altro_stato') for c in checks),
            'missing':sum(c['state']=='mancante' for c in checks),'issuer_only':sum(c['state']=='solo_pagina_ente' for c in checks)}

def carry_retries(snapshot,previous):
    """Keep dated official-link leads separate from the current comparison.
    A failed or partial competitor fetch must not erase the recovery queue.
    Retention is bounded; original observation dates are never refreshed
    unless a link is actually observed again.
    """
    now=date.fromisoformat(snapshot['observed_on'])
    current={url_key(row.get('url')) for row in snapshot.get('observations',[])}
    queue={}
    if previous:
        for row in [*previous.get('observations',[]),*previous.get('retry_observations',[])]:
            key=url_key(row.get('url'))
            if not key or key in current or row.get('issuer_listing') or not row.get('source_id'):continue
            try:observed=date.fromisoformat(row.get('observed_on',previous['observed_on']))
            except (KeyError,TypeError,ValueError):continue
            if not now-timedelta(days=RETRY_DAYS)<=observed<=now:continue
            old=queue.get(key)
            if not old or old['observed_on']<observed.isoformat():
                queue[key]={**row,'observed_on':observed.isoformat(),'retry':True}
    return sorted(queue.values(),key=lambda row:(row['observed_on'],row['url']),reverse=True)[:MAX_RETRY_REFERENCES]


def latest():
    try:return json.loads(STATE.read_text(encoding='utf-8'))
    except (OSError,ValueError):return None

def needs_update():
    previous=latest()
    return not previous or previous.get('observed_on')!=day() or previous.get('monitor_version')!=MONITOR_VERSION

def main():
    today=day()
    if not needs_update():
        print('Confronto automatico: controllo già tentato oggi');return
    registry=json.loads((ROOT/'sources.json').read_text())
    reader=PublicReader()
    try:
        snapshot=collect(reader,registry,today)
        snapshot['retry_observations']=carry_retries(snapshot,latest())
    finally:reader.close()
    STATE.parent.mkdir(exist_ok=True)
    temp=STATE.with_suffix('.tmp')
    temp.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    temp.replace(STATE)
    print('Confronto automatico:',json.dumps(snapshot['reports'],ensure_ascii=False))
if __name__=='__main__':main()
