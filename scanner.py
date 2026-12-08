"""Bounded institutional crawler. No API keys, no paywall bypass."""
import argparse, hashlib, io, json, re, time, unicodedata
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

ROOT=Path(__file__).parent
UA='PsicoAvvisi/0.1 (public recruitment notice monitor)'
DIRECT=r'\bpsicolog\w*|\bpsicoterap\w*|\blm\s*[-– ]?\s*51\b|\b58\s*/\s*s\b'
INDIRECT=r'mentoring|counsell?ing|counsell?or|consulenza psicopedagogica|supporto psicoeducativo|orientamento individuale|sportell[oi].{0,30}ascolto|dispersione scolastica|sostegno psicologico|educazione emotiva|parent training|supervisione aba|benessere psicologico'
NOTICE=r'\bavvis\w*|\bband[oi]\b|\bselezion\w*|\bconcors\w*|\bincaric\w*|\breclut\w*|turni? vacant\w*|manifestazion[ei] di interesse|interpello'
POST=r'^\s*(?:\W*\d+[ .-]*)?(?:graduatori\w*|convocazion\w*|aggiudicazion\w*|esit[oi]\b|nomina\b|ammissione\b|esclusione\b|verbale\b|revoca\b|liquidazione\b|decreto di nomina|determina di affidamento|calendario prove)'
PORTAL=r'albo (?:online|on.line|pretorio|legale)|amministrazione trasparente|pubblicit[aà] legale|bandi (?:e |di )?concorsi|comunicazioni del ds|concorsi attivi|avvisi di selezione|albo digitale|albo web|albo istituzionale|incarichi e consulenze|consulenti e collaboratori|bandi e gare|pnrr|agenda sud'
MONTHS={x:i+1 for i,x in enumerate('gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split())}
MAX_BYTES=12*1024*1024

def clean(x): return re.sub(r'\s+',' ',x or '').strip()
def norm(x): return unicodedata.normalize('NFKC',clean(x)).lower()
def hit(pattern,x): return bool(re.search(pattern,norm(x),re.I))
def classify(title, body=''):
    if hit(POST,title) or hit(r'\b(?:alunni|studenti) destinatari\b|riservat[oa] al personale interno',title): return None
    t=norm(title); b=norm(body)
    if not hit(NOTICE,t) or hit(r'^(?:bandi di concorso|concorsi attivi|avvisi di selezione|bandi e concorsi)\s*$',t): return None
    if hit(DIRECT,t): return 'alta'
    if hit(DIRECT,b) and not hit(r'\bgraduatorie\b|\bconvocazioni\b',t): return 'alta' if hit(INDIRECT,t) else 'da verificare'
    if hit(INDIRECT,t) or (hit(INDIRECT,b) and hit(r'espert\w*|professionist\w*|incaric\w*|selezion\w*|reclut\w*|avvis\w*',t)): return 'da verificare'
    return None

def deadline(body):
    # Only dates tied to an explicit application deadline. No publication dates.
    raw=norm(body)
    pat=r'(?:scadenza (?:del|della|per la) (?:bando|domanda|presentazione delle domande)|termine (?:ultimo |per la presentazione delle domande )?|(?:domand[ae]|candidatur[ae]).{0,90}?(?:entro|non oltre)|entro e non oltre)\s*[:\-]?\s*(?:il |le ore \d{1,2}[:.]\d{2} del |giorno )?(\d{1,2})\s*(?:[./-]\s*(\d{1,2})\s*[./-]\s*|\s+('+'|'.join(MONTHS)+r')\s+)(20\d{2})'
    dates={}
    for m in re.finditer(pat,raw):
        try: d=date(int(m[4]),int(m[2]) if m[2] else MONTHS[m[3]],int(m[1])); dates[d.isoformat()]=m[0]
        except ValueError: pass
    return next(iter(dates.items())) if len(dates)==1 else (None,None)

def canonical(base,href):
    u=urlsplit(urljoin(base,href)); return urlunsplit((u.scheme,u.netloc,u.path,u.query,'')) if u.scheme in ('http','https') and u.netloc else ''
def soup_links(soup,base):
    for a in soup.select('a[href]'):
        text=clean(a.get_text(' ',strip=True) or a.get('title','') or a.get('aria-label',''))
        url=canonical(base,a['href'])
        if text and url and url!=base: yield text,url

def is_pdf(url): return bool(re.search(r'\.pdf(?:\b|%|/)',url,re.I))

class Crawler:
    def __init__(self,max_requests=180):
        self.session=requests.Session(); self.session.headers['User-Agent']=UA
        self.robots={}; self.last={}; self.count=0; self.max_requests=max_requests; self.cache={}
    def allowed(self,url):
        u=urlsplit(url); host=f'{u.scheme}://{u.netloc}'
        if host not in self.robots:
            rp=RobotFileParser(); rp.set_url(host+'/robots.txt')
            try:
                self.count+=1
                r=self.session.get(rp.url,timeout=(5,8),allow_redirects=False)
                if r.status_code==404 or r.status_code==410: rp.parse([])
                elif r.status_code==200: rp.parse(r.text.splitlines())
                else: rp.disallow_all=True
            except requests.RequestException: rp.disallow_all=True
            self.robots[host]=rp
        return self.robots[host].can_fetch(UA,url)
    def get(self,url):
        if url in self.cache: return self.cache[url]
        if self.count>=self.max_requests: raise RuntimeError('limite richieste raggiunto')
        if not self.allowed(url): raise RuntimeError('robots.txt non accessibile o accesso non consentito')
        if self.count>=self.max_requests: raise RuntimeError('limite richieste raggiunto')
        host=urlsplit(url).netloc; time.sleep(max(0,1.0-(time.monotonic()-self.last.get(host,0))))
        self.count+=1; self.last[host]=time.monotonic()
        with self.session.get(url,timeout=(5,12),stream=True,allow_redirects=False) as r:
            if r.is_redirect:
                dest=canonical(url,r.headers.get('Location',''))
                if not dest or dest==url: raise RuntimeError('redirect non valido')
                self.cache[url]=None
                try:
                    obj=self.get(dest)
                    if obj is None: raise RuntimeError('ciclo di redirect')
                    self.cache[url]=obj; return obj
                except Exception: self.cache.pop(url,None); raise
            r.raise_for_status(); data=bytearray()
            for chunk in r.iter_content(65536):
                data.extend(chunk)
                if len(data)>MAX_BYTES: raise RuntimeError('documento oltre 12 MB')
            if data[:5]==b'%PDF-' or 'application/pdf' in r.headers.get('Content-Type',''):
                reader=PdfReader(io.BytesIO(data)); text=' '.join((p.extract_text() or '') for p in reader.pages[:80]); obj=('pdf',clean(text),[],url)
                if len(text.strip())<80: raise RuntimeError('PDF senza testo: OCR non ancora disponibile')
            else:
                soup=BeautifulSoup(bytes(data),'html.parser')
                for el in soup(['script','style','noscript']): el.decompose()
                obj=('html',clean(soup.get_text(' ',strip=True)),list(soup_links(soup,url)),url)
            self.cache[url]=obj; return obj
    def scan(self,src):
        errors=[]; notices=[]; queue=[(src['url'],0)]; visited=set(); detail=set(); docs=set(); pages=0
        def get(url):
            try: return self.get(url)
            except Exception as e: errors.append({'url':url,'error':str(e)[:180]}); return None
        def add(title,url,body,attachments):
            rating=classify(title,body)
            if not rating: return
            d,e=deadline(body)
            ident=hashlib.sha256((src['id']+'|'+norm(title)).encode()).hexdigest()[:20]
            notices.append({'id':ident,'title':title[:400],'entity':src['name'],'province':src['province'],'sector':src['sector'],'url':url,'documents':attachments,'relevance':rating,'deadline':d,'deadline_evidence':e,'source_id':src['id']})
        while queue and pages<4 and self.count<self.max_requests:
            url,depth=queue.pop(0)
            if url in visited: continue
            visited.add(url); obj=get(url)
            if not obj: continue
            pages+=1; kind,body,links,actual=obj
            if kind=='pdf': continue
            for title,link in sorted(links,key=lambda pair: (not hit(DIRECT,pair[0]),not hit(INDIRECT,pair[0]))):
                if depth<2 and hit(PORTAL,title) and len(title)<65 and len(queue)<12: queue.append((link,depth+1))
                if link in detail or len(detail)>=12 or not hit(NOTICE,title) or hit(POST,title): continue
                if hit(r'\b(?:studenti|alunni) destinatari\b',title): continue
                if not (hit(DIRECT,title) or hit(INDIRECT,title) or hit(r'espert\w*|professionist\w*|turni? vacant\w*|personale esterno|incaric\w* autonom\w*|pnrr|agenda sud|dispersione|orientamento|reclutamento|avviso pubblico|avviso di selezione',title)): continue
                detail.add(link); o=get(link); text=''; attachments=[]
                if o:
                    typ,text,sub,final=o
                    if typ=='pdf': attachments=[link]
                    else:
                        for at,al in sub:
                            if al in docs or len(docs)>=10: continue
                            if is_pdf(al) or hit(r'\b(?:bando|avviso|allegato|documento)\b',at) and hit(r'pdf|download|allegat',al):
                                docs.add(al); doc=get(al)
                                if doc and doc[0]=='pdf': attachments.append(al); text+=' '+doc[1]
                add(title,link,text,attachments)
        if pages and not detail: errors.append({'url':src['url'],'error':'Nessun avviso candidato: struttura o copertura da verificare'})
        if queue or len(detail)>=12 or len(docs)>=10: errors.append({'url':src['url'],'error':'Raggiunto un limite di scansione; copertura non completa'})
        status='error' if pages==0 else 'partial' if errors else 'ok'
        return notices,{'id':src['id'],'name':src['name'],'url':src['url'],'status':status,'pages':pages,'details':len(detail),'documents':len(docs),'matches':len(notices),'errors':errors[:20]}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--max-requests',type=int,default=180); p.add_argument('--sources',type=Path,default=ROOT/'sources.json'); p.add_argument('--out',type=Path,default=ROOT/'site/data.json'); a=p.parse_args()
    sources=json.loads(a.sources.read_text()); c=Crawler(a.max_requests); now=datetime.now(timezone.utc).isoformat(); old={}
    if a.out.exists(): old={r['id']:r for r in json.loads(a.out.read_text()).get('notices',[])}
    diagnostics=[]; found={}; today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    for src in sources:
        rows,diag=c.scan(src); diagnostics.append(diag); print(src['name'],diag['status'],len(rows),flush=True)
        for r in rows:
            previous=old.get(r['id'],{}); r['first_seen']=previous.get('first_seen',now); r['last_seen']=now; found[r['id']]=r
    for k,r in old.items():
        if k not in found: found[k]=r
    for r in found.values():
        r['status']='scaduto' if r.get('deadline') and r['deadline']<today else 'da ricontrollare' if r['last_seen']!=now else 'scadenza rilevata' if r.get('deadline') else 'scadenza da verificare'
    data={'version':'0.1.1','last_scan':now,'requests':c.count,'sources':diagnostics,'notices':sorted(found.values(),key=lambda x:x['last_seen'],reverse=True)[:1500]}
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n'); print('Richieste',c.count,'risultati',len(found))
if __name__=='__main__': main()
