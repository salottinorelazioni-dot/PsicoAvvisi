"""Extract only explicit contract amounts, hours and application times."""
import re
from compensation import NUMBER,CURRENCY,amount_value
TOTAL=r'\b(?:compenso|corrispettivo|importo|onorario)\s+(?:complessiv[oa]|total[ei]|per\s+(?:l[’\x27])?incarico)\s*(?:lord[oa]\s*)?(?:pari\s+a|di|:|=|\s)*'
HOURS=r'\b(?:durata(?:\s+(?:complessiva|dell[’\x27]incarico))?|monte\s+ore(?:\s+complessivo)?|numero\s+(?:totale\s+)?di\s+ore|totale\s+(?:di\s+)?ore)\s*(?:previst[oa]|pari\s+a|di|n\.?|:|=|\s)*(\d{1,4})\s*(?:ore\b|h\b)?'
TIME=r'\b(?:ore|h)\s+([01]?\d|2[0-3])[:.]([0-5]\d)\b'
def extract_details(parts,deadline_evidence=None):
    amounts={}; hours={}
    for url,body in parts:
        text=re.sub(r'\s+',' ',body or '')
        for pat in [TOTAL+CURRENCY+r'\s*('+NUMBER+r')',TOTAL+r'('+NUMBER+r')\s*'+CURRENCY]:
            for m in re.finditer(pat,text,re.I):
                value=amount_value(m[1])
                # amount_value is bounded for hourly rates; allow larger explicitly stated totals.
                if value is None:
                    try:
                        value=float(m[1].replace('.','').replace(',','.')) if ',' in m[1] else float(m[1].replace('.','') if re.fullmatch(r'\d{1,3}(?:\.\d{3})+',m[1]) else m[1])
                    except ValueError: continue
                if 0<value<=1000000 and not re.match(r'\s*(?:/ora|/h|per ora|all[’\x27]ora)',text[m.end():],re.I):
                    amounts.setdefault(value,{'amount':value,'source':url})
        for m in re.finditer(HOURS,text,re.I):
            value=int(m[1])
            # Require hours unit explicitly or a label which already denotes hours.
            if 0<value<=5000 and ('ore' in m[0].lower() or re.search(r'\bh\b',m[0],re.I)):
                hours.setdefault(value,{'hours':value,'source':url})
    times=set()
    if deadline_evidence:
        for m in re.finditer(TIME,deadline_evidence,re.I): times.add(f'{int(m[1]):02d}:{m[2]}')
        inpa_time=re.fullmatch(r'data chiusura candidature: .+ ([01]?\d|2[0-3]):([0-5]\d)',deadline_evidence,re.I)
        if inpa_time:
            times.add(f'{int(inpa_time[1]):02d}:{inpa_time[2]}')
    return {'totals':list(amounts.values())[:10],'durations':list(hours.values())[:10],'deadline_time':next(iter(times)) if len(times)==1 else None}
