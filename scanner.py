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
from compensation import collect_hourly
from notice_details import extract_details
from dedup import deduplicate,notice_id,primary_document
from validity import deadline, verify, set_status
from acquisition import portal_kind, public_links, rss_links, load_robots, ocr_pdf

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
ROLE=r"""\b(?:psicolog[oaie]|psicoterapeut[aei]|counsell?ors?|mentor)\b|\b(?:sportell[oi]|servizi[oi]|supporto|sostegno|assistenza|consulenza|consulenze|ascolto)\s+(?:di\s+)?(?:psicolog\w*|psicoterap\w*)\b|\bsportell[oi]\s+(?:di\s+|d['’]\s*)ascolto\b"""
ACTIVITY=r"""\b(?:mentoring|counsell?ing)\b"""
RECRUIT=r"""\b(?:band[oi]|avvis\w*|concors\w*|selezion\w*|reclut\w*|interpello|manifestazion[ei] di interesse|turni? vacant\w*|riapertura|proroga)\b"""
ASSIGNMENT=r"""\b(?:incaric\w*|individuazion\w*|conferimento|reclut\w*|selezion\w*|espert\w*|professionist\w*|figure professional\w*|personale esterno|candidat\w*|posti|assunzion\w*|consulent\w*|avviso esterno|avviso integrato|avviso pubblic\w*)\b"""
POST=r"""\b(?:graduatori\w*|convocazion\w*|aggiudicazion\w*|nomina\s+(?:della\s+|dei\s+|di\s+)?(?:commission\w*|vincitor\w*)|approvazione\s+(?:degli\s+)?atti|ammissione\s+(?:con riserva|alle prove)|esclusione\s+(?:dalla|dei)|verbale\b|esit[oi]\s+(?:della|del|selezion\w*|concors\w*)|revoca\b|liquidazione\b|calendario\s+(?:prove|colloqui|attivit\w*|percors\w*)|letter[ae]\s+di\s+incarico|decret\w*\s+(?:di\s+)?(?:conferimento|affidamento|incaric\w*|costituzione|nomina|pubblicazione|approvazione|avvio|indizione)|determina\s+(?:di\s+)?(?:affidamento|indizione)|attestato\s+di\s+valutazione|dichiarazione\s+insussistenza|istituzione\s+commission\w*)\b"""
IRRELEVANT=r"""\b(?:libri\s+di\s+testo|buon[oi]\s+libro|borse\s+di\s+studio\s+per\s+(?:alunni|studenti)|(?:adesione|selezione|reclutamento|iscrizione)\s+(?:di\s+|degli\s+|delle\s+|dei\s+)?(?:alunni|studenti|famiglie)\b|(?:avvis\w*|band[oi])\s+(?:per\s+|alle\s+|agli\s+)(?:alunni|studenti|famiglie)\b|(?:alunni|studenti)\s+destinatari|inizio\s+attivit\w*|variazione\s+(?:data|orario)|personale\s+ata|assistenti\s+amministrativi|docenti\s+accompagnatori|gestione\s+amministrativo.contabile|fornitura\s+libri|acquisto\s+libri)\b|\.zip\b"""
INTERNAL=r"""\b(?:riservat[oaie]\s+(?:al|ai|a)\s+(?:personale|docenti|espert\w*)\s+intern\w*|(?:selezion\w*|avvis\w*|band[oi]|reclut\w*|procedur\w*)\s+(?:esclusivamente\s+)?intern[oaie]\b|(?:personale|docenti|espert\w*|figure professional\w*)\s+intern[oaie]\b|(?:solo|esclusivamente)\s+(?:per\s+)?(?:docenti|personale))"""
EXTERNAL=r"""\b(?:estern[oaie]|liber[oa]\s.profession\w*|apert[oa]\s+a\s+tutti)\b"""
REQUIREMENT=r"""(?:\b(?:laurea|titolo\s+di\s+studio|requisit\w*|classe\s+di\s+laurea|iscrizion\w*\s+all['’ ]*albo)\b.{0,100}\b(?:psicologia|psicolog[oaie]|lm\s*[-– ]?\s*51|58\s*/\s*s)\b|\blm\s*[-– ]?\s*51\b|\b58\s*/\s*s\b)"""
BODYROLE=r"""\b(?:incaric\w*|espert\w*|professionist\w*|selezion\w*|reclut\w*|individuazion\w*|conferimento|profil[oi]|figur[ae])\b.{0,95}"""
GENERIC=r"""\b(?:espert\w*|professionist\w*|incaric\w*|selezion\w*|reclut\w*|avviso pubblico|consulen\w*|interpello)\b"""
FILTER_VERSION=2
def rejected(title):
    t=norm(title).replace('_',' ')
    return hit(POST,t) or hit(IRRELEVANT,t) or (hit(INTERNAL,t) and not hit(EXTERNAL,t))
def classify_detail(title, body=''):
    t=norm(title).replace('_',' '); b=norm(body)
    if rejected(t) or not hit(RECRUIT,t) or hit(r'^(?:bandi di concorso|concorsi attivi|avvisi di selezione|bandi e concorsi)\s*$',t): return None
    if hit(ROLE,t): return ('alta','Psicologia / counseling','Profilo o servizio esplicito nel titolo')
    if hit(ACTIVITY,t) and hit(ASSIGNMENT,t): return ('da verificare','Mentoring' if hit(r'\bmentoring\b',t) else 'Counseling','Selezione professionale nel titolo')
    if not b or not hit(GENERIC,t): return None
    # Generic calls require specific professional evidence in the notice, not navigation or project buzzwords.
    if hit(REQUIREMENT,b): return ('da verificare','Psicologia','Requisito di psicologia rilevato nel documento')
    if hit(BODYROLE+r'(?:'+ROLE+'|'+ACTIVITY+')',b):
        return ('da verificare','Mentoring / counseling' if hit(ACTIVITY,b) else 'Psicologia','Profilo o attività associati a una selezione nel documento')
    # A title specifying a generic recruitment may be confirmed by an explicit counseling project.
    if hit(ASSIGNMENT,t) and hit(r'\bprogett\w*\s+di\s+(?:counsell?ing|mentoring)\b',b):
        return ('da verificare','Mentoring / counseling','Progetto specifico nel documento')
    return None
def classify(title, body=''):
    result=classify_detail(title,body)
    return result[0] if result else None
def retain_notice(row):
    # Legacy records lacking document evidence must be verified again by the crawler.
    if rejected(row['title']): return False
    if row.get('filter_version')==FILTER_VERSION: return True
    return classify_detail(row['title']) is not None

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
        self.robots={}; self.last={}; self.count=0; self.max_requests=max_requests; self.cache={}; self.pdf_hashes={}; self.robots_errors={}; self.ocr_count=0
    def allowed(self,url):
        u=urlsplit(url); host=f'{u.scheme}://{u.netloc}'
        if host not in self.robots:
            rp,n,err=load_robots(self.session,host+'/robots.txt')
            self.count+=n; self.robots[host]=rp; self.robots_errors[host]=err
        return self.robots[host].can_fetch(UA,url)
    def get(self,url):
        if url in self.cache: return self.cache[url]
        if self.count>=self.max_requests: raise RuntimeError('limite richieste raggiunto')
        if not self.allowed(url): raise RuntimeError(self.robots_errors.get(urlsplit(url).scheme+'://'+urlsplit(url).netloc) or 'robots.txt: accesso non consentito')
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
                self.pdf_hashes[url]=hashlib.sha256(data).hexdigest()
                try:
                    reader=PdfReader(io.BytesIO(data)); text=' '.join((p.extract_text() or '') for p in reader.pages[:80])
                except Exception: text=''
                if len(text.strip())<80 and self.ocr_count<2:
                    self.ocr_count+=1; text=ocr_pdf(bytes(data))
                if len(text.strip())<80: raise RuntimeError('PDF non leggibile: OCR non riuscito o limite raggiunto')
                obj=('pdf',clean(text),[],url)
            else:
                soup=BeautifulSoup(bytes(data),'html.parser')
                for el in soup(['script','style','noscript']): el.decompose()
                links=[]
                for title,href in public_links(soup,url):
                    if portal_kind(href):
                        # Preserve Argo hash router identifiers; never invent tenant codes.
                        target=href
                    else: target=canonical(url,href)
                    if target and target!=url: links.append((clean(title),target))
                if re.search(r'<(?:rss|feed)\b',bytes(data[:1000]).decode('utf-8',errors='ignore'),re.I):
                    feed=BeautifulSoup(bytes(data),'xml')
                    links.extend(rss_links(feed,url))
                content=soup.select_one('article, main, [role=main], #content, .entry-content')
                if content:
                    for el in content.select('nav,header,footer,aside,.related-posts,.related,.sidebar,.menu,.widget,.breadcrumbs'): el.decompose()
                text=clean(content.get_text(' ',strip=True)) if content else ''
                obj=('html',text,links,url)
            self.cache[url]=obj; return obj
    def scan(self,src):
        errors=[]; notices=[]; queue=[(src['url'],0)]; visited=set(); detail=set(); docs=set(); pages=0
        def get(url):
            try: return self.get(url)
            except Exception as e: errors.append({'url':url,'error':str(e)[:180]}); return None
        def add(title,url,body,attachments,pay_parts):
            decision=classify_detail(title,body)
            if not decision: return
            rating,category,evidence=decision
            d,e=deadline(body)
            ident=notice_id(src['id'],url)
            primary=primary_document({'url':url,'documents':attachments})
            cached=self.cache.get(primary) if primary else None
            fingerprint=self.pdf_hashes.get(cached[3] if cached else primary)
            row={'id':ident,'title':title[:400],'entity':src['name'],'province':src['province'],'sector':src['sector'],'url':url,'documents':attachments,'relevance':rating,'category':category,'match_reason':evidence,'filter_version':FILTER_VERSION,'primary_hashes':[fingerprint] if fingerprint else [],'hourly_rates':collect_hourly(pay_parts),'compensation_checked':bool(pay_parts),'notice_details':extract_details(pay_parts,e),'deadline':d,'deadline_evidence':e,'source_id':src['id']}
            # Resolve the original URL after a redirect without losing the source link.
            parts=list(pay_parts)
            if self.cache.get(url):
                final=self.cache[url][3]
                parts.extend((url,t) for u,t in pay_parts if u==final and u!=url)
            if primary and self.cache.get(primary):
                final=self.cache[primary][3]
                parts.extend((primary,t) for u,t in pay_parts if u==final and u!=primary)
            verify(row,parts)
            row['notice_details']=extract_details(pay_parts,row.get('deadline_evidence'))
            notices.append(row)
        while queue and pages<7 and self.count<self.max_requests:
            url,depth=queue.pop(0)
            if url in visited: continue
            visited.add(url); obj=get(url)
            if not obj: continue
            pages+=1; kind,body,links,actual=obj
            if kind=='pdf': continue
            for title,link in sorted(links,key=lambda pair: (not bool(portal_kind(pair[1])),not hit(DIRECT,pair[0]),not hit(INDIRECT,pair[0]))):
                if depth<3 and (portal_kind(link) or hit(PORTAL,title) or title=='Notizie recenti RSS' or hit(r'^\s*(?:avvisi|notizie|circolari|novit[aà]|bandi|concorsi|versione navigabile|pagina successiva|successiva)\s*$',title)) and len(title)<100 and len(queue)<24: queue.append((link,depth+1))
                if src['id']=='inpa' and not hit(r'campania|napoli|caserta|benevento|avellino|salerno',title): continue
                if link in detail or len(detail)>=18 or not hit(RECRUIT,title) or rejected(title): continue
                if hit(r'\b(?:studenti|alunni) destinatari\b',title): continue
                if not (hit(DIRECT,title) or hit(INDIRECT,title) or hit(r'espert\w*|professionist\w*|turni? vacant\w*|personale esterno|incaric\w* autonom\w*|pnrr|agenda sud|dispersione|orientamento|reclutamento|avviso pubblico|avviso di selezione',title)): continue
                detail.add(link); o=get(link); text=''; attachments=[]; pay_parts=[]
                if o:
                    typ,text,sub,final=o
                    if typ=='pdf': attachments=[link]; pay_parts.append((final,text))
                    else:
                        # Only use a document page, never the listing itself as evidence.
                        if final in visited or len(sub)>140: text=''
                        if text: pay_parts.append((final,text))
                        for at,al in sub:
                            if al in docs or len(docs)>=16: continue
                            if is_pdf(al) or hit(r'\b(?:bando|avviso|allegato|documento)\b',at) and hit(r'pdf|download|allegat',al):
                                docs.add(al); doc=get(al)
                                if doc and doc[0]=='pdf':
                                    attachments.append(al); text+=' '+doc[1]; pay_parts.append((doc[3],doc[1]))
                add(title,link,text,attachments,pay_parts)
        if pages and not detail: errors.append({'url':src['url'],'error':'Nessun avviso candidato: struttura o copertura da verificare'})
        if queue or len(detail)>=18 or len(docs)>=16: errors.append({'url':src['url'],'error':'Raggiunto un limite di scansione; copertura non completa'})
        status='error' if pages==0 else 'partial' if errors else 'ok'
        return notices,{'id':src['id'],'name':src['name'],'url':src['url'],'status':status,'pages':pages,'details':len(detail),'documents':len(docs),'matches':len(notices),'errors':errors[:20]}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--max-requests',type=int,default=180); p.add_argument('--sources',type=Path,default=ROOT/'sources.json'); p.add_argument('--out',type=Path,default=ROOT/'site/data.json'); a=p.parse_args()
    sources=json.loads(a.sources.read_text()); c=Crawler(a.max_requests); now=datetime.now(timezone.utc).isoformat(); old={}
    if a.out.exists(): old={r['id']:r for r in json.loads(a.out.read_text()).get('notices',[]) if retain_notice(r)}
    diagnostics=[]; found={}; today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    for src in sources:
        rows,diag=c.scan(src); diagnostics.append(diag); print(src['name'],diag['status'],len(rows),flush=True)
        for r in rows:
            previous=old.get(r['id'],{}); r['first_seen']=previous.get('first_seen',now); r['last_seen']=now; found[r['id']]=r
    for k,r in old.items():
        if k not in found: found[k]=r
    merged=deduplicate(found.values())
    for r in merged:
        set_status(r,today,now)
    data={'version':'0.3.0','last_scan':now,'requests':c.count,'sources':diagnostics,'notices':sorted(merged,key=lambda x:x['last_seen'],reverse=True)[:1500]}
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n'); print('Richieste',c.count,'risultati',len(found))
if __name__=='__main__': main()
,title)) and len(title)<100 and len(queue)<24: queue.append((link,depth+1))
                if link in detail or len(detail)>=18 or not hit(RECRUIT,title) or rejected(title): continue
                if hit(r'\b(?:studenti|alunni) destinatari\b',title): continue
                if not (hit(DIRECT,title) or hit(INDIRECT,title) or hit(r'espert\w*|professionist\w*|turni? vacant\w*|personale esterno|incaric\w* autonom\w*|pnrr|agenda sud|dispersione|orientamento|reclutamento|avviso pubblico|avviso di selezione',title)): continue
                detail.add(link); o=get(link); text=''; attachments=[]; pay_parts=[]
                if o:
                    typ,text,sub,final=o
                    if typ=='pdf': attachments=[link]; pay_parts.append((final,text))
                    else:
                        # Only use a document page, never the listing itself as evidence.
                        if final in visited or len(sub)>140: text=''
                        if text: pay_parts.append((final,text))
                        for at,al in sub:
                            if al in docs or len(docs)>=16: continue
                            if is_pdf(al) or hit(r'\b(?:bando|avviso|allegato|documento)\b',at) and hit(r'pdf|download|allegat',al):
                                docs.add(al); doc=get(al)
                                if doc and doc[0]=='pdf':
                                    attachments.append(al); text+=' '+doc[1]; pay_parts.append((doc[3],doc[1]))
                add(title,link,text,attachments,pay_parts)
        if pages and not detail: errors.append({'url':src['url'],'error':'Nessun avviso candidato: struttura o copertura da verificare'})
        if queue or len(detail)>=12 or len(docs)>=10: errors.append({'url':src['url'],'error':'Raggiunto un limite di scansione; copertura non completa'})
        status='error' if pages==0 else 'partial' if errors else 'ok'
        return notices,{'id':src['id'],'name':src['name'],'url':src['url'],'status':status,'pages':pages,'details':len(detail),'documents':len(docs),'matches':len(notices),'errors':errors[:20]}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--max-requests',type=int,default=180); p.add_argument('--sources',type=Path,default=ROOT/'sources.json'); p.add_argument('--out',type=Path,default=ROOT/'site/data.json'); a=p.parse_args()
    sources=json.loads(a.sources.read_text()); c=Crawler(a.max_requests); now=datetime.now(timezone.utc).isoformat(); old={}
    if a.out.exists(): old={r['id']:r for r in json.loads(a.out.read_text()).get('notices',[]) if retain_notice(r)}
    diagnostics=[]; found={}; today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    for src in sources:
        rows,diag=c.scan(src); diagnostics.append(diag); print(src['name'],diag['status'],len(rows),flush=True)
        for r in rows:
            previous=old.get(r['id'],{}); r['first_seen']=previous.get('first_seen',now); r['last_seen']=now; found[r['id']]=r
    for k,r in old.items():
        if k not in found: found[k]=r
    merged=deduplicate(found.values())
    for r in merged:
        set_status(r,today,now)
    data={'version':'0.2.5','last_scan':now,'requests':c.count,'sources':diagnostics,'notices':sorted(merged,key=lambda x:x['last_seen'],reverse=True)[:1500]}
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n'); print('Richieste',c.count,'risultati',len(found))
if __name__=='__main__': main()
