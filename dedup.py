"""Document identity and conservative presentation grouping. Similar titles never delete records."""
import hashlib, re, unicodedata
from urllib.parse import urlsplit, parse_qsl, urlencode, unquote
from collections import defaultdict

def url_key(value):
    try:
        p=urlsplit(value or '')
        if p.scheme not in ('http','https') or not p.hostname: return ''
        host=p.netloc.lower().removeprefix('www.')
        query=urlencode(sorted((k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')))
        fragment=''
        if (host=='burc.regione.campania.it' and p.path.startswith('/eBurcWeb/BurcPdfOutput/Burc_')
                and re.fullmatch(r'page=[1-9]\d*',p.fragment)):
            fragment='#'+p.fragment
        return host+(p.path.rstrip('/') or '/')+('?' +query if query else '')+fragment
    except ValueError: return ''

def tokens(value):
    s=unicodedata.normalize('NFKD',value or '').lower()
    return re.findall(r'[a-z0-9]+',''.join(c for c in s if not unicodedata.combining(c)))

def attachment_names_principal(value):
    name=unquote(value).lower()
    return bool(re.search(r'avviso|bando|selezione',name)
                and not re.search(r'allegat|modul|istanza|domanda|griglia|informativa|curriculum|rettifica|proroga',name))

def primary_document(row):
    url=row.get('url','')
    explicit=row.get('primary_document_url')
    if explicit and explicit in row.get('documents',[]):
        return explicit
    if re.search(r'\.(?:pdf|docx|p7m)$',urlsplit(url).path,re.I): return url
    candidates=[]
    for doc in row.get('documents',[]):
        name=urlsplit(doc).path.rsplit('/',1)[-1]
        if attachment_names_principal(name):
            candidates.append(doc)
    return candidates[0] if len(set(candidates))==1 else ''

def notice_id(source,url):
    return hashlib.sha256((source+'|'+url_key(url)).encode()).hexdigest()[:20]

def identity_keys(row):
    keys=set()
    for u in [row.get('url',''),*row.get('alternate_urls',[]),primary_document(row)]:
        k=url_key(u)
        if k: keys.add('url:'+k)
    for h in row.get('primary_hashes',[]):
        if re.fullmatch(r'[a-f0-9]{64}',h): keys.add('pdf:'+h)
    # Explicit reviewed pairs: same issuing procedure, not title similarity.
    if row.get('source_id')=='ao-dei-colli':
        for name,ids in (
            ('delibera-108-2020',{'c399c622aa124de3ca34','7dc223023c54565851c4'}),
            ('pnrr-alzheimer-2025',{'b1352c948825935752ea','07c98d7a06d94b22eedf'}),
        ):
            if ids.intersection({row.get('id'),*row.get('alias_ids',[])}):
                keys.add('review:'+name)
    return keys

def related_key(row):
    # Group only close titles within the same school. Keep distinct projects, rounds and numbers.
    if row.get('sector')!='Scuole': return 'single:'+row['id']
    entity=' '.join(tokens(row.get('entity','')))
    if not entity: return 'single:'+row['id']
    words=tokens(row.get('title',''))
    # Campus names at the end of otherwise identical titles are presentation variants.
    entity_words={w for w in entity.split() if len(w)>=4}
    while words and words[-1] in entity_words: words.pop()
    stop={'avviso','pubblico','pubblica','bando','per','la','il','lo','le','i','gli','di','del','della','delle','dei','dello','da','a','un','una','selezione','figura'}
    core=[w for w in words if w not in stop]
    if len(core)<2: return 'single:'+row['id']
    return '|'.join((row.get('province',''),entity,' '.join(core)))

def deduplicate(rows):
    groups=[]; index=defaultdict(set)
    # Prefer newest evidence; keep every original link, historic ID and first observation.
    for original in sorted(rows,key=lambda x:(x.get('last_seen',''), bool(x.get('deadline')), bool(x.get('compensation_checked')),x.get('id','')),reverse=True):
        row=dict(original)
        keys=identity_keys(row)
        candidates=set()
        for k in keys: candidates.update(index[k])
        match=None
        for i in sorted(candidates):
            other=groups[i]
            # A common URL is not sufficient when verified issuing protocols differ.
            if row.get('smart_protocol_identity') and other.get('smart_protocol_identity') and row['smart_protocol_identity']!=other['smart_protocol_identity']: continue
            if row.get('deadline') and other.get('deadline') and row['deadline']!=other['deadline']: continue
            # A reopening/extension must not vanish behind a generic notice.
            if bool(re.search(r'\b(?:riapertura|proroga|rettifica)\b',row.get('title',''),re.I))!=bool(re.search(r'\b(?:riapertura|proroga|rettifica)\b',other.get('title',''),re.I)): continue
            match=i; break
        if match is None:
            match=len(groups);groups.append(row)
        else:
            other=groups[match]
            other['alias_ids']=sorted((set(other.get('alias_ids',[]))|set(row.get('alias_ids',[]))|{row['id']})-{other['id']})
            other['alternate_urls']=sorted((set(other.get('alternate_urls',[]))|set(row.get('alternate_urls',[]))|{row.get('url','')})-{other.get('url',''),''})
            other['documents']=list(dict.fromkeys(other.get('documents',[])+row.get('documents',[])))
            other['primary_hashes']=sorted(set(other.get('primary_hashes',[]))|set(row.get('primary_hashes',[])))
            dates=[x for x in (other.get('first_seen'),row.get('first_seen')) if x]
            if dates: other['first_seen']=min(dates)
            # Do not import stale compensation or deadlines into newer evidence.
            if other.get('last_seen')==row.get('last_seen'):
                if not other.get('deadline') and row.get('deadline'):
                    other['deadline']=row['deadline'];other['deadline_evidence']=row.get('deadline_evidence')
                if not other.get('hourly_rates') and row.get('hourly_rates'):
                    other['hourly_rates']=row['hourly_rates']
                if not other.get('compensation_checked') and row.get('compensation_checked'):
                    other['compensation_checked']=True
                    other['notice_details']=row.get('notice_details',{})
            keys|=identity_keys(other)
        for k in keys: index[k].add(match)
    for row in groups: row['related_key']=related_key(row)
    return groups
