"""Scoped discovery for public job pages of healthcare/nonprofit employers.

A career listing is only a lead. Geographic and recruitment evidence must
come from the site's own individual page; no third-party titles or dates.
"""
import re
import unicodedata
from urllib.parse import unquote,urlsplit

def norm(text):
    text=unicodedata.normalize('NFKD',str(text or '').casefold().replace('’',' ').replace("'",' '))
    return ' '.join(''.join(c for c in text if not unicodedata.combining(c)).split())

ROLE=re.compile(r'\b(?:psicolog[oaie]|psicoterapeut[aei])\b')
CALL=re.compile(r'\b(?:ricerca (?:di |per )?(?:una? |uno )?|cerc[ah]\w*|selezion\w*|reclut\w*|posizione aperta)\b')
APPLICATION=re.compile(r'\b(?:inviar\w*|presentar\w*|trasmetter\w*|inoltrar\w*)\s+(?:la (?:propria )?|le (?:proprie )?|il (?:proprio )?|un )?(?:candidatur\w*|curriculum|cv)\b')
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
    slug=unquote(target.path.rsplit('/',1)[-1]).replace('-',' ')
    heading=title if ROLE.search(norm(title)) and location(title,source) else slug
    normalized=norm(heading)
    if ROLE.search(normalized) and CALL.search(normalized) and location(heading,source):
        return heading
    return None

def assessment(title,body,source):
    province=location(title,source)
    normalized=norm(body)
    application=APPLICATION.search(normalized)
    if (not province or location(body[:1500],source)!=province or not ROLE.search(norm(title))
            or not CALL.search(norm(title)) or not application or OUTCOME.search(normalized[:1500])):
        return None
    return province,application[0]
