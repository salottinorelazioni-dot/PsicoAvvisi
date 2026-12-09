"""Conservative extraction of explicit EUR hourly compensation from notice documents."""
import re
from decimal import Decimal, InvalidOperation

NUMBER=r'(?<![\d.,])(?:\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[,.]\d{1,2})?)(?!\d|[.,]\d)'
CURRENCY=r'(?:€|eur(?:o)?\b)'
QUAL=r'(?:lord[oaie](?:\s+stato|\s+dipendente)?|netti?|netto|netta|omnicomprensiv[oaie]|onnicomprensiv[oaie])'
HOURLY=r"(?:/\s*(?:h\b|or[ae]\b)|\b(?:all['’]\s*ora|l['’]\s*ora|(?:per|ad|a)\s+(?:ogni\s+)?ora\b|orar[ioae]\b))"
PAY=r'\b(?:compens\w*|retribuzion\w*|onorari\w*|corrispettiv\w*|tariff\w*|remunerazion\w*|emolument\w*|import[oi]\s+orar\w*|cost[oi]\s+orari\w*|psicolog\w*|psicoterap\w*|mentor\w*|counsell?\w*|espert\w*|professionist\w*)\b'
PATTERNS=[
 re.compile(r'(?P<amount>'+NUMBER+r')\s*'+CURRENCY+r'\s*(?:'+QUAL+r'\s*)?'+HOURLY,re.I),
 re.compile(CURRENCY+r'\s*(?P<amount>'+NUMBER+r')\s*(?:'+QUAL+r'\s*)?'+HOURLY,re.I),
 re.compile(CURRENCY+r'\s*'+HOURLY+r'\s*[:=]?\s*(?P<amount>'+NUMBER+r')',re.I),
 re.compile(r'\b(?:compens\w*|retribuzion\w*|onorari\w*|corrispettiv\w*|tariff\w*|remunerazion\w*|import[oi]|cost[oi])\s+orar\w*\s*(?:'+QUAL+r'\s*)?(?:pari\s+ad?|determinat[oa]\s+in|di|previst[oaie]|massim[oaie]|è|e|:|=|\s){0,8}\s*'+CURRENCY+r'\s*(?P<amount>'+NUMBER+r')',re.I),
 re.compile(r'\b(?:compens\w*|retribuzion\w*|onorari\w*|corrispettiv\w*|tariff\w*|remunerazion\w*|import[oi]|cost[oi])\s+orar\w*\s*(?:'+QUAL+r'\s*)?(?:pari\s+ad?|determinat[oa]\s+in|di|previst[oaie]|massim[oaie]|è|e|:|=|\s){0,8}\s*(?P<amount>'+NUMBER+r')\s*'+CURRENCY,re.I),
]
def amount_value(raw):
    try:
        if ',' in raw: raw=raw.replace('.','').replace(',','.')
        elif re.fullmatch(r'\d{1,3}(?:\.\d{3})+',raw): raw=raw.replace('.','')
        v=Decimal(raw)
        return float(v) if 0<v<=10000 else None
    except InvalidOperation: return None

def extract_hourly(body,url):
    text=re.sub(r'\s+',' ',body or '').strip()
    # Dispositive section is authoritative when prior remuneration explicitly
    # concerns appointments already made and the new selection states a rate.
    start=re.search(r'\b(?:rende\s+noto|emana|determina)\s+(?:art(?:icolo)?\.?\s*\d+|di\s+avviare)',text,re.I)
    if start and re.search(r'\bincarichi\s+(?:già\s+)?attribuiti\s+a\b',text[:start.start()],re.I):
        operative=text[start.start():]
        if any(p.search(operative) for p in PATTERNS):
            text=operative
    # Repair a misread euro symbol only if explicit textual EUR corroboration exists.
    text=re.sub(r'(\b(?:compenso|corrispettivo|tariffa)\s+orari[oa]\s+(?:pari\s+ad?\s+|di\s+)?)[£]\s*('+NUMBER+r')(?=\s*\([^)]{1,60}\beuro\b[^)]*\))',r'\1€ \2',text,flags=re.I)
    out=[]
    for pat in PATTERNS:
        for m in pat.finditer(text):
            value=amount_value(m['amount'])
            if value is None: continue
            # A bare euro/hour value alone may describe costs or unrelated services.
            before=text[max(0,m.start()-100):m.start()]
            after=text[m.end():m.end()+45]
            context=before+m[0]+after
            if not re.search(PAY,context,re.I): continue
            if re.search(r'\b(?:penal[ei]|sanzion\w*|rimborso\s+spese|costo\s+del\s+materiale)\b',before[-55:],re.I): continue
            # Only label tax treatment when explicitly adjacent to the hourly rate.
            qualifier=re.search(r'(?P<basis>'+QUAL+r')',m[0],re.I)
            if not qualifier:
                qualifier=re.match(r'^\s*(?:\([^)]{1,35}\)\s*)?[,;(]?\s*(?P<basis>'+QUAL+r')\b',after,re.I)
            if not qualifier:
                qualifier=re.search(r'(?P<basis>'+QUAL+r')\s*[:=]?\s*
            basis=' '.join(qualifier['basis'].lower().split()) if qualifier else None
            if re.search(r'\b(?:massim[oaie]|fino\s+a|non\s+superiore\s+a)\b',before[-40:]+m[0],re.I):
                kind='massimo'
            else: kind='indicato'
            item={'amount':value,'currency':'EUR','basis':basis,'kind':kind,'source':url,'evidence':m[0][:160]}
            if not any(x['amount']==value and x['basis']==basis and x['kind']==kind and x['source']==url for x in out): out.append(item)
    # Preserve the second explicit gross basis of the same hourly rate.
    for m in re.finditer(r'\b(?:corrispondent[ei]\s+ad?|equivalent[ei]\s+ad?)\s*'+CURRENCY+r'\s*(?P<amount>'+NUMBER+r')\s*(?:\([^)]{1,60}\)\s*)?lordo\s+dipendente\b',text,re.I):
        if not any(x['basis']=='lordo stato' for x in out):
            continue
        value=amount_value(m['amount'])
        if value is not None and not any(x['amount']==value and x['basis']=='lordo dipendente' for x in out):
            out.append({'amount':value,'currency':'EUR','basis':'lordo dipendente','kind':'indicato','source':url,'evidence':m[0][:160]})
    return out[:12]

def collect_hourly(parts):
    out=[]
    for url,body in parts:
        for item in extract_hourly(body,url):
            if not any(x['amount']==item['amount'] and x['basis']==item['basis'] and x['kind']==item['kind'] and x['source']==item['source'] for x in out):
                out.append(item)
    return out[:20]
,before[-35:],re.I)
            basis=qualifier[0].strip(' ,;(:=') if qualifier else None
            if basis: basis=basis.lower()
            if re.search(r'\b(?:massim[oaie]|fino\s+a|non\s+superiore\s+a)\b',before[-40:]+m[0],re.I):
                kind='massimo'
            else: kind='indicato'
            item={'amount':value,'currency':'EUR','basis':basis,'kind':kind,'source':url,'evidence':m[0][:160]}
            if not any(x['amount']==value and x['basis']==basis and x['kind']==kind and x['source']==url for x in out): out.append(item)
    # Preserve the second explicit gross basis of the same hourly rate.
    for m in re.finditer(r'\b(?:corrispondent[ei]\s+ad?|equivalent[ei]\s+ad?)\s*'+CURRENCY+r'\s*(?P<amount>'+NUMBER+r')\s*(?:\([^)]{1,60}\)\s*)?lordo\s+dipendente\b',text,re.I):
        if not any(x['basis']=='lordo stato' for x in out):
            continue
        value=amount_value(m['amount'])
        if value is not None and not any(x['amount']==value and x['basis']=='lordo dipendente' for x in out):
            out.append({'amount':value,'currency':'EUR','basis':'lordo dipendente','kind':'indicato','source':url,'evidence':m[0][:160]})
    return out[:12]

def collect_hourly(parts):
    out=[]
    for url,body in parts:
        for item in extract_hourly(body,url):
            if not any(x['amount']==item['amount'] and x['basis']==item['basis'] and x['kind']==item['kind'] and x['source']==item['source'] for x in out):
                out.append(item)
    return out[:20]
