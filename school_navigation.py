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
