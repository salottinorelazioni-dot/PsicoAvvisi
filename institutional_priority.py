"""Prioritization for public institutional discovery, never an eligibility verdict."""
import re
import unicodedata

def normalize(value):
    return ' '.join(unicodedata.normalize('NFKC',value or '').casefold().split())

DIRECT=re.compile(r'\b(?:psico[ -]?log\w*|psicoterap\w*|neuropsicolog\w*|lm\s*[-– ]?\s*51|58\s*/\s*s)\b')
CONTEXT=re.compile(r'\b(?:centro\s+(?:(?:per\s+)?(?:la|le)\s+)?famigli\w*|genitorial\w*|consultor\w*|salute mentale|dipendenze|neuropsichiatr\w*|cure palliative|socio[- ]educativ\w*|psicoeduc\w*|povert[aà] educativa|inclusione sociale|sportell[oi].{0,30}ascolto|counsell?ing|mentoring|scienze cognit\w*|neuroscienze|autismo|centro antiviolenza|comunit[aà] adolescenti)\b')
ISSUER=re.compile(r'\b(?:aziend\w*\s+(?:special\w*|consortil\w*|sanitari\w*|ospedalier\w*)|consorzio\s+(?:sociale|dei servizi sociali)|ambito\s+(?:territoriale|sociale)|servizi\s+(?:sociali|alla persona)|welfare|a\.?s\.?l\.?|irccs|universit[aà])\b')
MULTI=re.compile(r'\b(?:vari\w*\s+profil\w*|divers\w*\s+(?:profil\w*|figur\w*)|pi[uù]\s+profil\w*|profil[io]\s+professional[ie]\s+divers\w*|pluriprofil\w*|\d+\s+unit[aà]\s+di\s+personale)\b')
RECRUIT=re.compile(r'\b(?:concors\w*|selezion\w*|assunzion\w*|reclut\w*|incaric\w*|mobilit[aà]|bors[ae]\s+di\s+(?:studio|ricerca)|procedur\w*\s+comparativ\w*|interpello)\b')
# Explicit non-psychology jobs are deprioritized, never globally discarded.
# "Assistente sociale" alone is not a negative if the call contains several
# profiles or the relevant project is named in the official title.
OTHER=re.compile(r'\b(?:istruttor\w*\s+(?:amministrativ\w*|tecnic\w*|contabil\w*|informatic\w*)|funzionar\w*\s+(?:amministrativ\w*|contabil\w*|tecnic\w*)|impiegat\w*\s+amministrativ\w*|dirigent\w*\s+tecnic\w*|agente\s+di\s+polizia|operai\w*|autist\w*|infermier\w*|medic\w*\s+chirurg\w*|assistente\s+sociale|revisor\w*\s+(?:dei\s+conti|legal\w*)|collaborator\w*\s+tecnic\w*)\b')
# These notices explicitly recruit organizations, or provide services to users,
# rather than employ a professional. Used only for routing, not filtering.
ORGANIZATION=re.compile(r'\b(?:soggett\w*\s+(?:del\s+terzo\s+settore|ospitant\w*|erogator\w*)|enti\s+del\s+terzo\s+settore|co[- ]?progettazione|voucher\s+di\s+servizio|accreditamento\s+(?:dei\s+)?(?:soggetti|enti|prestatori)|iscrizioni?\s+(?:ai|agli|al)\s+(?:nidi|centri))\b')

def rank(title, entity='', professions=''):
    """0 direct, 1 contextual recruitment, 2 plausible broad call, 3 other,
    4 explicit unrelated/organization. This never approves a notice."""
    t=normalize(title)
    if DIRECT.search(t) or DIRECT.search(normalize(professions)):
        return 0
    if ORGANIZATION.search(t):
        return 4
    if CONTEXT.search(t) and RECRUIT.search(t):
        return 1
    if OTHER.search(t) and not MULTI.search(t):
        return 4
    if RECRUIT.search(t) and (MULTI.search(t) or ISSUER.search(normalize(entity))):
        return 2
    return 3

def rank_lead(lead):
    return rank(lead.get('title',''),lead.get('entity',''),lead.get('professions',''))

def reason_for(priority):
    return {
        0:'Profilo o titolo di studio psicologico nel titolo o nei metadati di ricerca',
        1:'Selezione in un contesto pertinente',
        2:'Selezione generica o multiprofilo da approfondire',
    }.get(priority)
