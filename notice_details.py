"""Extract only explicit contract amounts, hours and application times."""
import re
from compensation import NUMBER,CURRENCY,QUAL,amount_value,extract_hourly
from validity import application_time
TOTAL=r'\b(?:(?:compenso|corrispettivo|importo|onorario)\s+(?:(?:complessiv[oa]|total[ei])(?:\s+massimo)?|per\s+(?:l[’\x27])?incarico)|totale\s+massimo\s+corrisposto|totale\s+complessivo(?=\s+(?:di|pari\s+a)\s*(?:€|eur(?:o)?\b))|importo\s+complessivo\s+per\s+il\s+compenso\s+disponibile\s+in\s+bilancio)\s*(?:(?:'+QUAL+r')\s*)?(?:[èe]\s+)?(?:pari\s+a|di|:|=|\s)*'
HOURS=r'\b(?:durata(?:\s+(?:complessiva|dell[’\x27]incarico))?|monte\s+ore(?:\s+complessivo)?|numero\s+(?:totale\s+)?di\s+ore|totale\s+(?:di\s+)?ore|totale\s+massimo\s+di|ore\s+previste|massimo(?=\s+\d{1,4}\s+(?:ore|h)\b))\s*(?:previst[oa]|pari\s+a|di|n\.?|:|=|\s)*(\d{1,4})\s*(?:ore\b|h\b)?'
ANNUAL=r'\b(?:compenso|corrispettivo|importo|onorario)\s+annu(?:o|ale)\s*(?:'+QUAL+r'\s*)?(?:pari\s+a|di|:|=|\s)*'
WEEKLY=r'\b(?:(?P<minimum>non inferiore alle|almeno)\s+)?(?P<hours>\d{1,2})\s+ore\s+settimanali\b'
MONTH_DURATION=r'\bdurata(?:\s+(?:complessiva|minima|dell[’\x27]incarico))?\s+(?:di|pari a)\s+(?:(?:almeno|minima\s+di)\s+)?(\d{1,2})\s*(?:\([^()]{1,20}\)\s*)?mes[ei]\b'

def extract_details(parts,deadline_evidence=None):
    amounts={}; hours={}; weekly={}; annual={}; months={}; computed=[]; conflicts=[]
    for url,body in parts:
        text=re.sub(r'\s+',' ',body or '')
        for label,target in ((TOTAL,amounts),(ANNUAL,annual)):
            for pat in [label+CURRENCY+r'\s*('+NUMBER+r')',label+r'('+NUMBER+r')\s*'+CURRENCY]:
                for m in re.finditer(pat,text,re.I):
                    value=amount_value(m[1])
                    # amount_value is bounded for hourly rates; allow larger explicitly stated totals.
                    if value is None:
                        try:
                            value=float(m[1].replace('.','').replace(',','.')) if ',' in m[1] else float(m[1].replace('.','') if re.fullmatch(r'\d{1,3}(?:\.\d{3})+',m[1]) else m[1])
                        except ValueError: continue
                    if 0<value<=1000000 and not re.match(r'\s*(?:/ora|/h|per ora|all[’\x27]ora)',text[m.end():],re.I):
                        maximum=bool(re.search(r'\bmassimo\b',m[0],re.I))
                        # Keep tax basis only when it is explicitly adjacent to the amount.
                        # The same numerical amount can have different declared tax bases.
                        q=re.search(QUAL,m[0],re.I)
                        tail=re.match(r'\s*(?:\([^()]{1,45}\)\s*)?(?:[,;:]\s*)?(?P<basis>'+QUAL+r')\b',
                                      text[m.end():],re.I)
                        qualifiers={ ' '.join(x.lower().split()) for x in
                                     ([q[0]] if q else [])+([tail['basis']] if tail else []) }
                        basis=next(iter(qualifiers)) if len(qualifiers)==1 else None
                        evidence=m[0]+(tail[0] if tail else '')
                        # A standalone total needs explicit compensation context in the same clause.
                        if re.match(r'totale complessivo',m[0],re.I):
                            prefix=text[max(0,m.start()-220):m.start()]
                            if not re.search(r'\b(?:compenso|corrispettivo|retribuzione|onorario)\b[^!?;]{0,200}
        for m in re.finditer(HOURS,text,re.I):
            value=int(m[1])
            if re.search(r'\b(?:inserire come|indicare come)\s*$',text[max(0,m.start()-45):m.start()],re.I):
                continue
            # Require hours unit explicitly or a label which already denotes hours.
            if 0<value<=5000 and ('ore' in m[0].lower() or re.search(r'\bh\b',m[0],re.I)):
                hours.setdefault(value,{'hours':value,'source':url,'evidence':m[0][:180], **({'maximum':True} if 'massimo' in m[0].lower() else {})})
        for match in re.finditer(MONTH_DURATION,text,re.I):
            value=int(match[1])
            if value:
                months.setdefault(value,{'months':value,'source':url,'evidence':match[0], **({'minimum':True} if re.search(r'\b(?:minima|almeno)\b',match[0],re.I) else {})})
        for match in re.finditer(WEEKLY,text,re.I):
            value=int(match['hours'])
            if 0<value<=80:
                weekly.setdefault(value,{'hours':value,'source':url,'minimum':bool(match['minimum']),'evidence':match[0]})
        # Derive a maximum only from an explicit ceiling and a unique rate in
        # the same document. Never promote this to a declared total.
        rates={r['amount'] for r in extract_hourly(body,url)}
        maxima=[h for h in hours.values() if h['source']==url and h.get('maximum')]
        if len(rates)==1 and len(maxima)==1:
            h=maxima[0]
            computed.append({'amount':round(next(iter(rates))*h['hours'],2),'kind':'maximum','source':url,'evidence':h['evidence']})
        # Layout-preserving table rows: require explicit labels for hourly
        # and per-edition pay, then a row with duration and two EUR amounts.
        if re.search(r'compenso\s+orario',body,re.I) and re.search(r'compenso\s+per\s+(?:singola\s+)?(?:edizione|percorso)',text,re.I):
            for m in re.finditer(r'(?P<hours>\d{1,4})\s+ore\s+€\s*(?P<rate>'+NUMBER+r')\s+€\s*(?P<total>'+NUMBER+r')',body,re.I):
                rate=amount_value(m['rate']); total=amount_value(m['total'])
                if rate and total:
                    expected=round(int(m['hours'])*rate,2)
                    if abs(expected-total)>0.01:
                        item={'declared':total,'calculated':expected,'hours':int(m['hours']),'hourly':rate,'source':url,'evidence':m[0]}
                        if item not in conflicts: conflicts.append(item)
    details={'totals':list(amounts.values())[:10],'durations':list(hours.values())[:10],
             'deadline_time':application_time(deadline_evidence)}
    if annual:
        details['annual']=list(annual.values())[:10]
    if weekly:
        details['weekly']=list(weekly.values())[:10]
    if months:
        details['months']=list(months.values())[:10]
    if computed: details['calculated_totals']=computed[:10]
    if conflicts: details['compensation_conflicts']=conflicts[:10]
    return details

,prefix,re.I):
                                continue
                        target.setdefault((value,maximum,basis),{'amount':value,'source':url,'evidence':evidence,
                                                          **({'basis':basis} if basis else {}),
                                                          **({'maximum':True} if maximum else {})})
        for m in re.finditer(HOURS,text,re.I):
            value=int(m[1])
            if re.search(r'\b(?:inserire come|indicare come)\s*$',text[max(0,m.start()-45):m.start()],re.I):
                continue
            # Require hours unit explicitly or a label which already denotes hours.
            if 0<value<=5000 and ('ore' in m[0].lower() or re.search(r'\bh\b',m[0],re.I)):
                hours.setdefault(value,{'hours':value,'source':url,'evidence':m[0][:180], **({'maximum':True} if 'massimo' in m[0].lower() else {})})
        for match in re.finditer(MONTH_DURATION,text,re.I):
            value=int(match[1])
            if value:
                months.setdefault(value,{'months':value,'source':url,'evidence':match[0], **({'minimum':True} if re.search(r'\b(?:minima|almeno)\b',match[0],re.I) else {})})
        for match in re.finditer(WEEKLY,text,re.I):
            value=int(match['hours'])
            if 0<value<=80:
                weekly.setdefault(value,{'hours':value,'source':url,'minimum':bool(match['minimum']),'evidence':match[0]})
        # Derive a maximum only from an explicit ceiling and a unique rate in
        # the same document. Never promote this to a declared total.
        rates={r['amount'] for r in extract_hourly(body,url)}
        maxima=[h for h in hours.values() if h['source']==url and h.get('maximum')]
        if len(rates)==1 and len(maxima)==1:
            h=maxima[0]
            computed.append({'amount':round(next(iter(rates))*h['hours'],2),'kind':'maximum','source':url,'evidence':h['evidence']})
        # Layout-preserving table rows: require explicit labels for hourly
        # and per-edition pay, then a row with duration and two EUR amounts.
        if re.search(r'compenso\s+orario',body,re.I) and re.search(r'compenso\s+per\s+(?:singola\s+)?(?:edizione|percorso)',text,re.I):
            for m in re.finditer(r'(?P<hours>\d{1,4})\s+ore\s+€\s*(?P<rate>'+NUMBER+r')\s+€\s*(?P<total>'+NUMBER+r')',body,re.I):
                rate=amount_value(m['rate']); total=amount_value(m['total'])
                if rate and total:
                    expected=round(int(m['hours'])*rate,2)
                    if abs(expected-total)>0.01:
                        item={'declared':total,'calculated':expected,'hours':int(m['hours']),'hourly':rate,'source':url,'evidence':m[0]}
                        if item not in conflicts: conflicts.append(item)
    details={'totals':list(amounts.values())[:10],'durations':list(hours.values())[:10],
             'deadline_time':application_time(deadline_evidence)}
    if annual:
        details['annual']=list(annual.values())[:10]
    if weekly:
        details['weekly']=list(weekly.values())[:10]
    if months:
        details['months']=list(months.values())[:10]
    if computed: details['calculated_totals']=computed[:10]
    if conflicts: details['compensation_conflicts']=conflicts[:10]
    return details

