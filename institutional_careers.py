"""Scoped discovery for public job pages of healthcare/nonprofit employers.

A career listing is only a lead. Geographic and recruitment evidence must
come from the site's own individual page; no third-party titles or dates.
"""
import re
import unicodedata
from urllib.parse import unquote,urlsplit,parse_qs

def norm(text):
    text=unicodedata.normalize('NFKD',str(text or '').casefold().replace('’',' ').replace("'",' '))
    return ' '.join(''.join(c for c in text if not unicodedata.combining(c)).split())

ROLE=re.compile(r'\b(?:psicolog[oaie]|psicoterapeut[aei])\b')
CALL=re.compile(r'\b(?:ricerca (?:di |per )?(?:una? |uno )?|cerc[ah]\w*|selezion\w*|reclut\w*|posizione aperta)\b')
APPLICATION=re.compile(r'\b(?:inviar\w*|invia|inviate|presentar\w*|trasmetter\w*|inoltrar\w*)\s+(?:la (?:propria )?|le (?:proprie )?|il (?:proprio )?|un )?(?:candidatur\w*|curriculum|cv)\b')
OUTCOME=re.compile(r'\b(?:ricerca conclusa|selezione chiusa|posizione chiusa|annuncio scaduto|non piu attiv\w*)\b')

def location(title,source):
    normalized=norm(title)
    matches=[province for place,province in source.get('career_locations',{}).items() if norm(place) in normalized]
    return matches[0] if len(set(matches))==1 else None

def candidate(title,url,source):
    """Use only the employer's known article routes, never guessed URLs."""
    try: target,origin=urlsplit(url),urlsplit(source['url'])
    except ValueError:return None
    if (target.scheme!='https' or target.hostname!=origin.hostname or target.username or target.password
            or not re.fullmatch(source['career_article_path'],target.path)):
        return None
    slug=unquote(target.path.rstrip('/').rsplit('/',1)[-1]).replace('-',' ')
    if source.get('career_teamtailor'):
        heading=title if ROLE.search(norm(title)) else slug
        return heading if ROLE.search(norm(heading)) else None
    if source.get('career_local_issuer'):
        # Generic titles are valid discovery leads only on an explicitly
        # configured employer's own recruitment article paths.
        return title or slug if CALL.search(norm(title+' '+slug)) else None
    heading=title if ROLE.search(norm(title)) and location(title,source) else slug
    normalized=norm(heading)
    if ROLE.search(normalized) and CALL.search(normalized) and location(heading,source):
        return heading
    return None

def assessment(title,body,source):
    province=location(title,source)
    normalized=norm(body)
    application=APPLICATION.search(normalized)
    if source.get('career_teamtailor'):
        # A specific vacancy with explicit recruitment, professional role,
        # application control and job/issuer location in the official body.
        # A generic careers form or an unrelated role is not a vacancy.
        place=re.search(r'\bsede(?: di [a-z0-9 .-]{1,60})?\s*:\s*([^:;]{1,100})',normalized)
        if not place or not ROLE.search(norm(title)) or OUTCOME.search(normalized):
            return None
        province=location(place[1],source)
        if not province or not re.search(r'\b(?:siamo alla ricerca|ricerchiamo|cerchiamo|selezioniamo)\b',normalized):
            return None
        action=re.search(r'\b(?:candidati (?:per questo ruolo|subito)|invia (?:la tua candidatura|il tuo cv))\b',normalized)
        if not action:return None
        return province,action[0]
    if source.get('career_local_issuer'):
        # The employer belongs to the region; do not infer the job's municipality.
        # An explicit relevant recruitment sentence, application instruction,
        # and a psychology qualification are required, not the generic CV form.
        role_call=re.search(r'\b(?:selezion\w*|ricerc\w*|cerc\w*|reclut\w*)\s+(?:un[ao]?\s+)?(?:psicolog[oaie]|psicoterapeut[aei])\b',normalized[:1800])
        if (source.get('province')!='Campania' or not CALL.search(norm(title))
                or not role_call or not application or OUTCOME.search(normalized[:1800])
                or not re.search(r'\blaurea.{0,55}\bpsicologia\b',normalized)
                or re.search(r'\b(?:solo|esclusivamente) candidature spontanee\b',normalized)):
            return None
        return 'Campania', application[0]
    if (not province or location(body[:1500],source)!=province or not ROLE.search(norm(title))
            or not CALL.search(norm(title)) or not application or OUTCOME.search(normalized[:1500])):
        return None
    return province,application[0]

# Publisher-specific structured vacancy format. The province must refer to the
# job location itself, not the employer's legal seat/menu/footer.
VACANCY_PROVINCES={'na':'Napoli','sa':'Salerno','ce':'Caserta','av':'Avellino','bn':'Benevento'}


def vacancy_scope(soup, fallback):
    """Elementor single-post templates can put the *related notices* in the
    first article tag while the real notice has its own post-content widget.
    Only pair a unique title and post-content from the same single-post root.
    """
    roots=soup.select('.elementor-location-single')
    if len(roots)==1:
        headings=roots[0].select('.elementor-widget-theme-post-title h1')
        bodies=roots[0].select('.elementor-widget-theme-post-content')
        if len(headings)==len(bodies)==1:
            return bodies[0],headings[0]
    return fallback,None


def vacancy_table(content, url, source, heading=None):
    if content is None or urlsplit(url).hostname!=urlsplit(source['url']).hostname:
        return None
    if not re.fullmatch(source['vacancy_article_path'],urlsplit(url).path):return None
    heading=heading or content.select_one('h1') or content.select_one('h2')
    if heading is None:return None
    title=' '.join(heading.stripped_strings)
    if not ROLE.search(norm(title)) or not CALL.search(norm(title)):return None
    from datetime import date
    tables=[]
    for table in content.select('table'):
        fields={}
        for row in table.select('tr'):
            cells=row.find_all(['td','th'],recursive=False)
            if len(cells)==2:
                key=norm(' '.join(cells[0].stripped_strings)).rstrip(':')
                value=' '.join(cells[1].stripped_strings).strip()
                if key in fields:fields[key]=None
                else:fields[key]=value
        required=('ruolo','sede di lavoro','contratto di lavoro','scadenza candidature')
        if all(fields.get(k) for k in required):tables.append(fields)
    if len(tables)!=1:return None
    fields=tables[0]
    if not re.fullmatch(r'psicolog[oa](?:\s*[/–-]\s*[oa])?|psicoterapeut[ae](?:\s*[/–-]\s*[ae])?',norm(fields['ruolo'])):return None
    place=fields['sede di lavoro']
    region=re.findall(r'\(([A-Za-z]{2})\)',place)
    if len(region)!=1 or region[0].lower() not in VACANCY_PROVINCES:return None
    closing=re.fullmatch(r'(\d{1,2})/(\d{1,2})/(20\d{2})',fields['scadenza candidature'])
    if not closing:return None
    try:date(int(closing[3]),int(closing[2]),int(closing[1]))
    except ValueError:return None
    body=' '.join(content.stripped_strings)
    if not re.search(r'\b(?:modalita di presentazione della domanda|per candidarsi|modalita di candidatura)\b',norm(body)) or OUTCOME.search(norm(body[:1500])):return None
    return {'title':title,'province':VACANCY_PROVINCES[region[0].lower()], 'location':place,
            'closing':fields['scadenza candidature'],'contract':fields['contratto di lavoro'],
            'rate':fields.get('costo orario') or ''}


def career_pagination(url,source):
    """Only real same-host public pagination links, never fabricate routes."""
    if not source.get('career_teamtailor'):return False
    try:
        p,o=urlsplit(url),urlsplit(source['url'])
        q=parse_qs(p.query)
        return (p.scheme=='https' and p.netloc==o.netloc and not p.username and not p.password
                and p.path in ('/jobs','/jobs/show_more') and set(q)=={'page'}
                and len(q['page'])==1 and q['page'][0] in ('2','3','4','5','6','7'))
    except (ValueError,KeyError):return False


def career_seed_urls(source,today):
    """Recent public references are leads, not proof of an open vacancy."""
    from datetime import date
    if not source.get('career_teamtailor'):return []
    result=[]
    for ref in source.get('career_seed_references',[])[:12]:
        try:
            age=(date.fromisoformat(today)-date.fromisoformat(ref['observed_on'])).days
            target=ref['url']
        except (KeyError,TypeError,ValueError):continue
        if 0<=age<=14 and candidate('',target,source) and target not in result:
            result.append(target)
    return result
