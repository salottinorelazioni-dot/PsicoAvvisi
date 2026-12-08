"""MIM registry importer: public and private accredited schools; no personal contacts."""
import csv, io, json, re, hashlib, time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, urljoin
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup
ROOT=Path(__file__).parent
PROVINCES={'AV':'Avellino','BN':'Benevento','CE':'Caserta','NA':'Napoli','SA':'Salerno'}
PROVINCES.update({v.upper():v for v in list(PROVINCES.values())})
BASE='https://dati.istruzione.it/opendata/opendata/'
DATASETS={'statali':('SCUANAGRAFESTAT','DS0400SCUANAGRAFESTAT'),'paritarie':('SCUANAGRAFEPAR','DS0410SCUANAGRAFEPAR')}
def key(s): return re.sub(r'[^a-z0-9]','',s.lower().strip())
def site_url(value):
    s=(value or '').strip()
    if not s or s.upper() in ('NON DISPONIBILE','ND','N/D','NULL','NAN','NON DEFINITO','-'): return ''
    if not re.match(r'^https?://',s,re.I): s='https://'+s
    try:
        p=urlsplit(s)
        if p.scheme not in ('http','https') or not p.hostname or '.' not in p.hostname or p.username or p.password or re.search(r'\s',s): return ''
        return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path or '/',p.query,''))
    except ValueError: return ''
def site_key(s):
    p=urlsplit(s); return re.sub(r'^www\.','',p.netloc.lower())+p.path.rstrip('/')+('?' + p.query if p.query else '')
def parse_csv(content,kind):
    for enc in ('utf-8-sig','cp1252'):
        try: txt=content.decode(enc); break
        except UnicodeDecodeError: continue
    else: raise ValueError('Codifica CSV non supportata')
    if txt.lstrip().startswith('<'): raise ValueError('Il server ha restituito HTML al posto del CSV')
    header=txt.splitlines()[0] if txt.splitlines() else ''
    delimiter=max((',', ';', '\t', '|'),key=header.count)
    reader=csv.DictReader(io.StringIO(txt),delimiter=delimiter)
    cols={key(x) for x in (reader.fieldnames or [])}
    if not {'regione','provincia','codicescuola','denominazionescuola','sitowebscuola'}.issubset(cols): raise ValueError('Tracciato MIM non riconosciuto')
    records=[]
    for row in reader:
        row={key(k):str(v or '').strip() for k,v in row.items() if k}
        if row.get('regione','').upper()!='CAMPANIA': continue
        prov=PROVINCES.get(row.get('provincia','').upper())
        code=row.get('codicescuola','').upper()
        if not prov or not code: continue
        ref=row.get('codiceistitutoriferimento','').upper()
        if not re.fullmatch(r'[A-Z0-9]{10}',ref): ref=code
        records.append({'code':code,'institution_code':ref,'name':row['denominazionescuola'],'institution_name':row.get('denominazioneistitutoriferimento') or row['denominazionescuola'],'province':prov,'municipality':row.get('descrizionecomune',''),'grade':row.get('descrizionetipologiagradoistruzionescuola',''),'kind':kind,'url':site_url(row.get('sitowebscuola')),'year':row.get('annoscolastico','')})
    if not records or set(r['province'] for r in records)!=set(PROVINCES.values()): raise ValueError('CSV Campania incompleto o vuoto')
    return records
def fetch_dataset(kind):
    prefix,ds=DATASETS[kind]
    # The catalog publishes annual distributions; try current academic year first.
    now=datetime.now(); y=now.year if now.month>=9 else now.year-1
    candidates=[]; actual={}
    catalog=BASE+'catalogo/elements1/leaf/?datasetId='+ds
    try:
        resp=requests.get(catalog,timeout=(8,25)); resp.raise_for_status()
        names=set(re.findall(prefix+r'\d{14}\.csv',resp.text,re.I))
        candidates.extend(sorted(names,reverse=True))
        for a in BeautifulSoup(resp.text,'html.parser').select('a[href]'):
            h=a['href']; m=re.search(prefix+r'\d{14}\.csv',h,re.I)
            if m:
                url=urljoin(resp.url,h)
                if urlsplit(url).hostname=='dati.istruzione.it': actual.setdefault(m.group(0),[]).append(url)
    except requests.RequestException: pass
    for yr in (y,y-1):
        candidates.extend([f'{prefix}{yr}{str(yr+1)[-2:]}{yr}0901.csv',f'{prefix}{yr}{str(yr+1)[-2:]}{yr+1}0831.csv'])
    candidates=sorted(set(candidates),reverse=True)
    errors=[]
    for filename in candidates[:6]:
        for url in dict.fromkeys(actual.get(filename,[])+[BASE+'catalog/'+prefix+'/'+filename,BASE+'catalog/'+filename]):
            try:
                resp=requests.get(url,timeout=(8,60)); resp.raise_for_status()
                if len(resp.content)>40*1024*1024: raise ValueError('CSV troppo grande')
                rows=parse_csv(resp.content,kind)
                return rows,{'kind':kind,'url':url,'year':rows[0]['year'],'rows':len(rows)}
            except (requests.RequestException,ValueError) as e: errors.append(str(e)[:140])
    raise RuntimeError(kind+': nessuna distribuzione CSV valida ('+'; '.join(errors[-3:])+')')
def group_schools(rows):
    # A plesso without its own site inherits the site of its parent institution, when known.
    parents={}
    for s in rows:
        k=(s['kind'],s['institution_code'])
        if s['url'] and (k not in parents or s['code']==s['institution_code']): parents[k]=s['url']
    groups={}
    for row in rows:
        s=dict(row); s['url']=s['url'] or parents.get((s['kind'],s['institution_code']),'')
        k=s['province']+'|'+(site_key(s['url']) if s['url'] else s['kind']+'|'+s['institution_code'])
        g=groups.setdefault(k,{'id':'school-'+hashlib.sha256(k.encode()).hexdigest()[:16],'name':s['institution_name'],'province':s['province'],'sector':'Scuole','url':s['url'],'schools':[]})
        if not any(x['code']==s['code'] for x in g['schools']): g['schools'].append({x:s[x] for x in ('code','institution_code','name','municipality','grade','kind')})
    return sorted(groups.values(),key=lambda x:(x['province'],x['name'],x['id']))
def refresh(path):
    old=json.loads(path.read_text()) if path.exists() else {}
    if old.get('groups') and time.time()-old.get('fetched_epoch',0)<7*86400: return old
    try:
        rows=[]; meta=[]
        for kind in DATASETS:
            part,m=fetch_dataset(kind); rows.extend(part); meta.append(m)
        result={'fetched_at':datetime.now(timezone.utc).isoformat(),'fetched_epoch':time.time(),'datasets':meta,'groups':group_schools(rows),'error':None}
    except Exception as e:
        result={**old,'error':str(e),'groups':old.get('groups',[]),'datasets':old.get('datasets',[])}
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return result
