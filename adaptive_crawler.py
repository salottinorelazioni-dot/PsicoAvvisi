"""Sector-aware, bounded navigation policy. No network, guessed URLs or classification."""
from dataclasses import dataclass
import re
import unicodedata
from smart_discovery import same_origin
from acquisition import public_attachment

@dataclass(frozen=True)
class Profile:
    name:str
    sections:str=""
    context:str=""
    pagination:bool=True

PROFILES={
    "school":Profile("school",
        r"documenti(?: della scuola)?|avvisi e bandi|bandi e avvisi|progetti p[oó]n|scuola viva|pr campania fse(?:\s*\+)?(?:\s*20(?:21)?\s*[-–]\s*20(?:27)?)?",
        r"\b(?:educazione affettiva|dispersione scolastica|benessere scolastico|mentoring|scuola viva)\b"),
    "health":Profile("health",
        r"borse di (?:studio|ricerca|studio e ricerca)|incarichi libero[- ]professionali|incarichi di lavoro autonomo|specialistica ambulatoriale|turni vacanti|concorsi e avvisi pubblici|mobilit[aà](?: volontaria)?",
        r"\b(?:ricerca clinica|neuropsicolog\w*|salute mentale|cure palliative|dipendenze|neurocognitiv\w*|specialistica ambulatoriale)\b"),
    "university":Profile("university",
        r"assegni di ricerca|contratti di ricerca|borse di ricerca|borse di studio e ricerca|incarichi di insegnamento|bandi di collaborazione|collaborazioni scientifiche|incarichi di lavoro autonomo|selezioni per contratti di ricerca",
        r"\b(?:scienze cognitive|scienze umane|neuroscienze|m[- /]psi|psicolog\w*|cognitiv\w*|counselling|counseling)\b"),
    "local":Profile("local",
        r"avvisi e bandi|bandi e avvisi|selezioni pubbliche|avvisi di manifestazione di interesse|incarichi professionali|servizi sociali|politiche sociali",
        r"\b(?:centro.{0,6}famigli\w*|genitorial\w*|servizi socio.educativi|inclusione sociale|povert[aà] educativa|servizi sociali)\b"),
    "portal":Profile("portal",
        r"opportunit[aà] di lavoro|concorsi e selezioni|avvisi e bandi|bandi e avvisi|offerte di lavoro",
        r"\b(?:psicolog\w*|counsel\w*|mentoring|scienze cognitive)\b"),
    "special":Profile("special",pagination=False),
    "default":Profile("default",pagination=False),
}

def profile_for(source):
    ident=str(source.get("id","")).lower()
    sector=str(source.get("sector","")).lower()
    name=str(source.get("name","")).lower()
    if ident in {"inpa","burc","gazzetta","anac"} or source.get("source_type") in {"inpa_sitemap","burc_issues","unisa_teaching"}:
        return PROFILES["special"]
    if sector=="scuole":
        return PROFILES["school"]
    if sector=="sanità":
        return PROFILES["health"]
    if ident.startswith("uni-") or re.search(r"\b(?:universit[aà]|ateneo)\b",name):
        return PROFILES["university"]
    if ident.startswith(("comune-","ambito-","provincia-")) or re.search(r"\b(?:comune|ambito territoriale|consorzio|azienda speciale)\b",name):
        return PROFILES["local"]
    if sector=="ordine professionale":
        return PROFILES["portal"]
    return PROFILES["default"]

def clean_label(label):
    return " ".join(unicodedata.normalize("NFKC",label or "").casefold().split())

def navigation_reason(profile,label,current,target):
    # No new cross-origin route, document, login, search or guessed endpoint.
    if not profile.sections or not same_origin(current,target) or target==current or public_attachment(target):
        return None
    t=clean_label(label)
    if profile.pagination and t=="pagina successiva":
        return "pagination"
    if re.fullmatch(profile.sections,t,re.I):
        return "section"
    return None

def contextual_candidate(profile,title):
    return bool(profile.context and re.search(profile.context,clean_label(title),re.I))
