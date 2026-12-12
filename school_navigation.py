"""Prioritize published recruitment routes under the existing school page cap."""
import re
from urllib.parse import urlsplit
from acquisition import portal_kind

ARCHIVE = re.compile(
    r'(?:tutt[ie] (?:gli |le )?|archivio (?:degli |delle )?)?'
    r'(?:avvisi(?: pubblici| e bandi| e news)?|bandi(?: e avvisi| di concorso)?|'
    r'circolari(?: e avvisi)?|comunicazioni(?: e circolari)?|notizie|news)', re.I)


def school_priority(label, current, target):
    """Lower is earlier. Never create URLs or authorize a notice."""
    if portal_kind(target) or re.fullmatch(r'albo (?:pretorio|on[ -]?line|digitale)(?: on[ -]?line)?',label,re.I):
        return 0
    if urlsplit(current).hostname != urlsplit(target).hostname:
        return 4
    if label=='Notizie recenti RSS':
        return 1
    if ARCHIVE.fullmatch(label):
        return 2 if re.search('avvisi|bandi',label,re.I) else 3
    return 4


MORE = re.compile(r'(?:leggi(?: di pi[uù]| tutto| la notizia)?|scopri di pi[uù]|'
                  r'vai (?:alla notizia|al dettaglio)|dettagli|continua|approfondisci)[ …›»→.]*',re.I)


def school_cards(soup,base,canonical):
    """Recover a missing link label only from an unambiguous local notice card."""
    for card in soup.select('article, .card'):
        headings=card.select('h2,h3,h4')
        if len(headings)!=1:
            continue
        title=' '.join(headings[0].stripped_strings)
        if not (10<=len(title)<=400 and re.search(r'psicolog|psicoterap|sportello.{0,24}ascolto',title,re.I)):
            continue
        links=card.select('a[href]')
        urls={canonical(base,a['href']) for a in links}
        if len(urls)!=1:
            continue
        url=urls.pop()
        if not url or url==base or urlsplit(url).hostname!=urlsplit(base).hostname:
            continue
        if all(MORE.fullmatch(' '.join(a.stripped_strings)) or
               not (a.get_text(strip=True) or a.get('title') or a.get('aria-label')) for a in links):
            yield title,url
