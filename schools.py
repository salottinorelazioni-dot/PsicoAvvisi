"""MIM registry importer: public and private accredited schools; no personal contacts."""
import csv, io, json, re, hashlib, time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from datetime import datetime, timezone
import requests
from institutional_registry import IPA_DATASET, fetch_ipa_school_sites
from territory import CAMPANIA, LAZIO, REGIONS, school_registry_complete
ROOT=Path(__file__).parent
PROVINCES={'AV':'Avellino','BN':'Benevento','CE':'Caserta','NA':'Napoli','SA':'Salerno',
           'FR':'Frosinone','LT':'Latina','RI':'Rieti','RM':'Roma','VT':'Viterbo'}
REGION_PROVINCES={'CAMPANIA':CAMPANIA,'LAZIO':LAZIO}
PROVINCES.update({v.upper():v for v in list(PROVINCES.values())})
BASE='https://dati.istruzione.it/opendata/opendata/'
DATASETS={'statali':('SCUANAGRAFESTAT','DS0400SCUANAGRAFESTAT'),'paritarie':('SCUANAGRAFEPAR','DS0410SCUANAGRAFEPAR')}
def key(s): return re.sub(r'[^a-z0-9]','',s.lower().strip())
def site_url(value):
    s=(value or '').strip()
    if not s or s.upper() in ('NON DISPONIBILE','ND','N/D','NULL','NAN','NON DEFINITO','-'): return ''
    if s.startswith('//'): s='https:'+s
    if not re.match(r'^https?://',s,re.I): s='https://'+s
    try:
        p=urlsplit(s)
        if (p.scheme not in ('http','https') or not p.hostname or p.username or p.password
            or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,63}',p.hostname)
            or re.search(r'[\s\\<>]',s) or p.port not in (None,80,443)): return ''
        return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path or '/',p.query,''))
    except ValueError: return ''
def site_key(s):
    p=urlsplit(s); return re.sub(r'^www\.','',p.netloc.lower())+p.path.rstrip('/')+('?' + p.query if p.query else '')
def parse_csv(content,kind,regions=('CAMPANIA',)):
    for enc in ('utf-8-sig','cp1252'):
        try: txt=content.decode(enc); break
        except UnicodeDecodeError: continue
    else: raise ValueError('Codifica CSV non supportata')
    if txt.lstrip().startswith('<'): raise ValueError('Il server ha restituito HTML al posto del CSV')
    try: dialect=csv.Sniffer().sniff(txt[:8192],delimiters=',;\t|')
    except csv.Error: dialect=csv.excel
    reader=csv.DictReader(io.StringIO(txt),dialect=dialect)
    cols={key(x) for x in (reader.fieldnames or [])}
    if not {'regione','provincia','codicescuola','denominazionescuola','sitowebscuola'}.issubset(cols): raise ValueError('Tracciato MIM non riconosciuto')
    records=[]
    for row in reader:
        row={key(k):str(v or '').strip() for k,v in row.items() if k}
        region=row.get('regione','').upper()
        if region not in regions: continue
        prov=PROVINCES.get(row.get('provincia','').upper())
        if prov not in REGION_PROVINCES[region]: continue
        code=row.get('codicescuola','').upper()
        if not prov or not code: continue
        ref=row.get('codiceistitutoriferimento','').upper()
        if not re.fullmatch(r'[A-Z0-9]{10}',ref): ref=code
        records.append({'code':code,'institution_code':ref,'name':row['denominazionescuola'],'institution_name':row.get('denominazioneistitutoriferimento') or row['denominazionescuola'],'province':prov,'municipality':row.get('descrizionecomune',''),'grade':row.get('descrizionetipologiagradoistruzionescuola',''),'kind':kind,'url':site_url(row.get('sitowebscuola')),'year':row.get('annoscolastico','')})
    expected={p for region in regions for p in REGION_PROVINCES[region]}
    if not records or set(r['province'] for r in records)!=expected: raise ValueError('CSV scolastico incompleto o vuoto per le regioni richieste')
    return records
def fetch_dataset(kind):
    prefix,ds=DATASETS[kind]
    # The catalog publishes annual distributions; try current academic year first.
    now=datetime.now(); y=now.year if now.month>=9 else now.year-1
    candidates=[]
    catalog=BASE+'catalogo/elements1/leaf/?datasetId='+ds
    try:
        resp=requests.get(catalog,timeout=(8,25)); resp.raise_for_status()
        names=set(re.findall(prefix+r'\d{14}\.csv',resp.text,re.I))
        candidates.extend(sorted(names,reverse=True))
    except requests.RequestException: pass
    for yr in (y,y-1):
        candidates.extend([f'{prefix}{yr}{str(yr+1)[-2:]}{yr}0901.csv',f'{prefix}{yr}{str(yr+1)[-2:]}{yr+1}0831.csv'])
    candidates=sorted(set(candidates),reverse=True)
    errors=[]
    for filename in candidates[:6]:
        for url in (BASE+'catalogo/elements1/leaf/'+filename,BASE+'catalog/'+prefix+'/'+filename,BASE+'catalog/'+filename):
            try:
                resp=requests.get(url,timeout=(8,60)); resp.raise_for_status()
                if len(resp.content)>40*1024*1024: raise ValueError('CSV troppo grande')
                rows=parse_csv(resp.content,kind,REGIONS)
                return rows,{'kind':kind,'url':url,'year':rows[0]['year'],'rows':len(rows)}
            except (requests.RequestException,ValueError) as e: errors.append(str(e)[:140])
    raise RuntimeError(kind+': nessuna distribuzione CSV valida ('+'; '.join(errors[-3:])+')')
def group_schools(rows, ipa_sites=None):
    # A plesso without its own site inherits the site of its parent institution, when known.
    parents={}
    for s in rows:
        k=(s['kind'],s['institution_code'])
        if s['url'] and (k not in parents or s['code']==s['institution_code']): parents[k]=s['url']
    ipa_sites=ipa_sites or {}
    groups={}
    for row in rows:
        s=dict(row); s['url']=s['url'] or parents.get((s['kind'],s['institution_code']),'')
        if s['kind']=='statali':
            official=ipa_sites.get(s['institution_code']) or ipa_sites.get(s['code'],'')
            current_host=urlsplit(s['url']).hostname or ''
            official_host=urlsplit(official).hostname or ''
            migration=current_host.endswith('.gov.it') and official_host.endswith('.edu.it')
            if official and (not s['url'] or migration):
                s['url']=official
                s['url_origin']='IPA'
        k=s['province']+'|'+(site_key(s['url']) if s['url'] else s['kind']+'|'+s['institution_code'])
        g=groups.setdefault(k,{'id':'school-'+hashlib.sha256(k.encode()).hexdigest()[:16],'name':s['institution_name'],'province':s['province'],'sector':'Scuole','url':s['url'],'schools':[]})
        if s.get('url_origin'): g.setdefault('url_origin','IPA')
        if not any(x['code']==s['code'] for x in g['schools']): g['schools'].append({x:s[x] for x in ('code','institution_code','name','municipality','grade','kind')})
    return sorted(groups.values(),key=lambda x:(x['province'],x['name'],x['id']))
def refresh(path, force=False):
    old=json.loads(path.read_text()) if path.exists() else {}
    if not force and school_registry_complete(old) and old.get('ipa',{}).get('fetched_epoch') and time.time()-old.get('fetched_epoch',0)<7*86400:
        return old
    epoch=time.time()
    fetched_at=datetime.now(timezone.utc).isoformat()
    ipa=old.get('ipa',{})
    ipa_sites={}
    try:
        ipa_sites=fetch_ipa_school_sites(site_url)
        ipa={'dataset':IPA_DATASET,'fetched_at':fetched_at,'fetched_epoch':epoch,'error':None,'sites':ipa_sites}
    except Exception as exc:
        ipa={**ipa,'dataset':IPA_DATASET,'fetched_epoch':epoch,'error':str(exc)[:180]}
    try:
        rows=[]; meta=[]
        for kind in DATASETS:
            part,m=fetch_dataset(kind); rows.extend(part); meta.append(m)
        # Reuse the last valid IPA links when that catalog is temporarily unavailable.
        if ipa.get('error'):
            ipa_sites={s['institution_code']:g['url'] for g in old.get('groups',[])
                       if g.get('url_origin')=='IPA' for s in g['schools']}
        result={'fetched_at':fetched_at,'fetched_epoch':epoch,'datasets':meta,'regions':list(REGIONS),'groups':group_schools(rows,ipa_sites),'error':None}
    except Exception as exc:
        result={**old,'error':str(exc)[:400],'groups':old.get('groups',[]),'datasets':old.get('datasets',[])}
        if ipa_sites:
            rows=[{**school,'url':group['url'],'province':group['province'],'institution_name':group['name']}
                  for group in result['groups'] for school in group['schools']]
            result['groups']=group_schools(rows,ipa_sites)
    ipa['recovered_groups']=sum(g.get('url_origin')=='IPA' for g in result['groups'])
    result['ipa']=ipa
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return result
