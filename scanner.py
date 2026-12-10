"""Bounded institutional crawler. No API keys, no paywall bypass."""
import argparse, hashlib, ipaddress, json, re, time, unicodedata
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup
from compensation import collect_hourly
from notice_details import extract_details
from positions import apply_position_scope, position_scope
from semantic import REVIEW_MARGIN
from dedup import attachment_names_principal,deduplicate,notice_id,primary_document
from evidence import ANNOUNCEMENT, apply_amendments, extract_evidence, linked_amendment, MANDATORY_INTERNAL
from validity import apply_reviewed_deadlines, deadline, verify, set_status, semantic_review_current
from acquisition import (portal_kind, public_links, rss_links, load_robots, ocr_pdf, ocr_pdf_pages,
                         school_listing, institutional_listing, public_attachment, school_section)
from documents import extract_document, looks_like_attachment, MAX_CONTENT_BYTES
from smart_discovery import scoped_links, recover, failure_category, access_challenge, document_base
from adaptive_crawler import profile_for, navigation_reason, contextual_candidate
from source_memory import MemoryDeferred
from smart_validator import validate as smart_validate, validate_amendment, co_published_amendment, match_verified_cancellations, cancellation_fact, protocol_identity, CANCEL_ACT_TITLE, VERSION as SMART_VALIDATOR_VERSION
from render_public import render_public
from institutional_portals import (
    GOV_HOST, BURC_HOSTS, MAX_BURC_BYTES, MAX_BURC_PAGES, BURC_ISSUE_LIMIT,
    INPA_HOSTS, INPA_SITEMAP, INPA_DETAIL_LIMIT, PROVINCES,
    gazzetta_page, inpa_sitemap_entries, inpa_metadata, burc_pdf, burc_links, burc_pages, burc_notices,
    pending_entries, record_read,
)
from institutional_portals import UNISA_TEACHING, unisa_teaching_page
from version import VERSION

ROOT=Path(__file__).parent
UA=f'PsicoAvvisi/{VERSION} (public recruitment notice monitor)'
DIRECT=r'\bpsicolog\w*|\bpsicoterap\w*|\blm\s*[-– ]?\s*51\b|\b58\s*/\s*s\b'
INDIRECT=r'mentoring|counsell?ing|counsell?or|consulenza psicopedagogica|supporto psicoeducativo|orientamento individuale|sportell[oi].{0,30}ascolto|dispersione scolastica|sostegno psicologico|educazione emotiva|parent training|supervisione aba|benessere psicologico'
NOTICE=r'\bavvis\w*|\bband[oi]\b|\bselezion\w*|\bconcors\w*|\bincaric\w*|\breclut\w*|turni? vacant\w*|manifestazion[ei] di interesse|interpello'
POST=r'^\s*(?:\W*\d+[ .-]*)?(?:graduatori\w*|convocazion\w*|aggiudicazion\w*|esit[oi]\b|nomina\b|ammissione\b|esclusione\b|verbale\b|revoca\b|liquidazione\b|decreto di nomina|determina di affidamento|calendario prove)'
PORTAL=r'albo (?:online|on.line|pretorio|legale)|amministrazione trasparente|pubblicit[aà] legale|bandi (?:e |di )?concorsi|comunicazioni del ds|concorsi attivi|avvisi di selezione|albo digitale|albo web|albo istituzionale|incarichi e consulenze|consulenti e collaboratori|bandi e gare|pnrr|agenda sud|progetti (?:della )?regione campania|progetti fse|progetti europei|fse\+?'
MONTHS={x:i+1 for i,x in enumerate('gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split())}
MAX_BYTES=MAX_CONTENT_BYTES

def clean(x): return re.sub(r'\s+',' ',x or '').strip()
def norm(x):
    text=unicodedata.normalize('NFKC',clean(x)).lower()
    return re.sub(r'\bpsico-\s*(?=log\w*\b|terap\w*\b)','psico',text)
def hit(pattern,x): return bool(re.search(pattern,norm(x),re.I))
ROLE=r"""\b(?:psicolog[oaie]|psicoterapeut[aei]|counsell?ors?|mentor)\b|\b(?:sportell[oi]|servizi[oi]|supporto|sostegno|assistenza|consulenza|consulenze|ascolto)\s+(?:di\s+)?(?:psicolog\w*|psicoterap\w*)\b|\bsportell[oi]\s+(?:di\s+|d['’]\s*)ascolto\b"""
ACTIVITY=r"""\b(?:mentoring|counsell?ing)\b"""
RECRUIT=r"""\b(?:band[oi]|avvis\w*|concors\w*|selezion\w*|reclut\w*|interpello|manifestazion[ei] di interesse|turni? vacant\w*|riapertura|proroga)\b"""
ASSIGNMENT=r"""\b(?:incaric\w*|individuazion\w*|conferimento|reclut\w*|selezion\w*|espert\w*|professionist\w*|figure professional\w*|personale esterno|candidat\w*|posti|assunzion\w*|consulent\w*|avviso esterno|avviso integrato|avviso pubblic\w*)\b"""
POST=r"""\b(?:graduatori\w*|convocazion\w*|aggiudicazion\w*|nomina\s+(?:della\s+|dei\s+|di\s+)?(?:commission\w*|vincitor\w*)|approvazione\s+(?:degli\s+)?atti|ammissione\s+(?:con riserva|alle prove)|esclusione\s+(?:dalla|dei)|verbale\b|esit[oi]\s+(?:della|del|selezion\w*|concors\w*)|revoca\b|liquidazione\b|calendario\s+(?:prove|colloqui|attivit\w*|percors\w*)|letter[ae]\s+di\s+incarico|decret\w*\s+(?:di\s+)?(?:conferimento|affidamento|incaric\w*|costituzione|nomina|pubblicazione|approvazione|avvio|indizione)|determina\s+(?:di\s+)?(?:affidamento|indizione)|attestato\s+di\s+valutazione|dichiarazione\s+insussistenza|istituzione\s+commission\w*)\b"""
IRRELEVANT=r"""\b(?:libri\s+di\s+testo|buon[oi]\s+libro|borse\s+di\s+studio\s+per\s+(?:alunni|studenti)|(?:adesione|selezione|reclutamento|iscrizione)\s+(?:di\s+|degli\s+|delle\s+|dei\s+)?(?:alunni|studenti|famiglie)\b|(?:avvis\w*|band[oi])\s+(?:per\s+|alle\s+|agli\s+)(?:alunni|studenti|famiglie)\b|(?:alunni|studenti)\s+destinatari|inizio\s+attivit\w*|variazione\s+(?:data|orario)|personale\s+ata|assistenti\s+amministrativi|docenti\s+accompagnatori|gestione\s+amministrativo.contabile|fornitura\s+libri|acquisto\s+libri)\b"""
INTERNAL=r"""\b(?:riservat[oaie]\s+(?:al|ai|a)\s+(?:personale|docenti|espert\w*)\s+intern\w*|(?:selezion\w*|avvis\w*|band[oi]|reclut\w*|procedur\w*)\s+(?:esclusivamente\s+)?intern[oaie]\b|(?:personale|docenti|espert\w*|figure professional\w*)\s+intern[oaie]\b|(?:solo|esclusivamente)\s+(?:per\s+)?(?:docenti|personale))"""
EXTERNAL=r"""\b(?:estern[oaie]|liber[oa]\s.profession\w*|apert[oa]\s+a\s+tutti)\b"""
REQUIREMENT=r"""(?:\b(?:laurea|titolo\s+di\s+studio|requisit\w*|classe\s+di\s+laurea|iscrizion\w*\s+all['’ ]*albo)\b.{0,100}\b(?:psicologia|psicolog[oaie]|lm\s*[-– ]?\s*51|58\s*/\s*s)\b|\blm\s*[-– ]?\s*51\b|\b58\s*/\s*s\b)"""
BODYROLE=r"""\b(?:incaric\w*|espert\w*|professionist\w*|selezion\w*|reclut\w*|individuazion\w*|conferimento|profil[oi]|figur[ae])\b.{0,95}"""
GENERIC=r"""\b(?:concors\w*|bors[ae] di (?:studio|ricerca)|espert\w*|professionist\w*|incaric\w*|selezion\w*|reclut\w*|avviso pubblico|consulen\w*|interpello)\b"""
DEGREE_LIST=r"\b(?:laure[ae]|titol[oi] di studio|classi di laurea)\s+(?:magistral\w*\s+)?(?:ammess\w*|richiest\w*)\s*[:–-]?\s*[^.;]{0,100}\b(?:psicologia|l\s*[-– ]?\s*24)\b"
EXCLUSIVE_INTERNAL=r"\b(?:riservat[oaie] esclusivamente (?:a[lil]{0,2} )?|(?:esclusivamente|solo) (?:per )?)(?:personale|docenti|dipendent\w*)\s+(?:intern\w*|in servizio presso (?:questo|questa|la presente|il presente))"
SERVICE_UPDATE=r'\b(?:riapertura|attivazione|avvio|ripresa|prosecuzione|sospensione|chiusura)\b'
PUBLIC_SERVICE=r'\b(?:sportell[oi]|servizi[oi]|sostegno|supporto)\b'
RECRUITMENT_TERMS=r'\b(?:selezion\w*|reclut\w*|conferimento|incaric\w*|individuazione|candidatur\w*|scadenza|termini)\b'
PROCEDURE_UPDATE=r'\b(?:nessuna banca dati|pubblicazione (?:della |delle )?banc[hae] dat[io]|istruzioni per la prova)\b'
# A procedural act and admission to a training course are not new professional calls.
ANNULMENT_TITLE=r"^\s*(?:(?:decret\w*|determin\w*|provvediment\w*|avvis\w*|comunicazion\w*)\s+(?:(?:di|del|dell['’])\s*)?)?annullament\w*\s+(?:in\s+autotutela\s+)?(?:del|della|dell['’]|di|procedur\w*|avvis\w*|band\w*)"
COURSE_ADMISSION_TITLE=r"\b(?:ammissione|accesso|iscrizione)\s+(?:al|alla|ai|alle|ad\s+un|a)\s+(?:cors[oi]\s+(?:di\s+)?(?:perfezionamento|formazione|specializzazione|laurea)|master\b)"
FILTER_VERSION=2
def rejected(title):
    t=norm(title).replace('_',' ')
    # An explicit new call may mention the former revocation in a trailing
    # context phrase; do not strip unrelated post-selection markers.
    if re.match(r'^\s*nuov[oa]\s+(?:avviso|bando)\b',t):
        t=re.sub(r'\s+(?:a seguito (?:di|della)|dopo(?: la)?)\s+(?:revoca|annullamento)(?:\s+del precedente (?:avviso|bando))?\s*$', '',t)
    service_only=hit(SERVICE_UPDATE,t) and hit(PUBLIC_SERVICE,t) and not hit(RECRUITMENT_TERMS,t)
    sponsorship=bool(re.search(r'manifestazion\w*\s+d[’\x27]\s*interesse\s+a\s+supporto\s+del\s+progetto',t,re.I))
    return sponsorship or service_only or hit(ANNULMENT_TITLE,t) or hit(COURSE_ADMISSION_TITLE,t) or hit(PROCEDURE_UPDATE,t) or hit(POST,t) or hit(IRRELEVANT,t) or (hit(INTERNAL,t) and not hit(EXTERNAL,t))
ADDITIONAL_RECRUITMENT=r'\b(?:bors[ae] di (?:ricerca|studio)|conferimento (?:di |dell[’\x27])?incaric\w*|procedur\w* comparativ\w*)\b'


# A topic is not a recruitment procedure. Keep discovery permissive; require
# evidence of a professional opportunity before entering the public archive.
RECRUIT_INTENT=r"\b(?:selezion\w*|reclut\w*|conferimento|individuazion\w*|assunzion\w*|concors\w*|procedur\w*\s+comparativ\w*|manifestazion\w*\s+d(?:i|['’])\s*interesse|turni?\s+vacant\w*|mobilit[aà]\s+volontaria|stabilizzazion\w*|bors[ae]\s+di\s+(?:studio|ricerca)|incaric\w*\s+(?:professional\w*|di\s+insegnamento|specialistica\s+ambulatoriale)|avviso\s+(?:esterno|integrato))\b"
DIRECT_CALL=r"\b(?:bando\s+(?:di\s+avviso\s+)?(?:per\s+)?|avviso\s+pubblico\s+per\s+(?:un[ao]?\s+)?)(?:n\.\s*\d+\s+)?(?:psicolog[oaie]|psicoterapeut[aei]|counsell?ors?|mentor)\b|\bavviso\s+pubblico\s+a\s+tempo\s+(?:determinato|indeterminato)\b"
PROFESSIONAL_APPLICATION=r"\b(?:domand[ae]|istanz[ae]|candidatur[ae])\s+(?:di\s+partecipazione|di\s+ammissione|per\s+(?:l['’]\s*)?incaric\w*)\b|\b(?:presentar\w*|inviar\w*|trasmetter\w*)\s+(?:la\s+propria\s+)?candidatur\w*\b"
SERVICE_COMMUNICATION=r"\b(?:sar[aà]|saranno|[eè]|sono)\s+(?:gi[aà]\s+)?attiv[oaie]\b|\b(?:attivit[aà]|servizi[oi]|sportell[oi])\s+sar[aà]\s+a\s+cura\b|\b(?:prenotazion\w*|prenotar\w*)\s+(?:dei\s+|de[gl]li\s+|per\s+i\s+)?(?:colloqui|incontri|appuntament\w*)\b|\b(?:gli\s+)?(?:studenti|studentesse|alunni|famiglie)\s+(?:interessat\w*\s+)?potranno\s+(?:rivolgersi|prenotar\w*|acceder\w*)\b"
SERVICE_TOPIC=ROLE+'|'+ACTIVITY+'|'+r'\b(?:sportell[oi]|supporto psicologico|educazione emotiva|orientamento individuale)\b'
SERVICE_ACCESS_FORM=r"\bdomand[ae] di partecipazione per (?:l['’]\s*)?utenz[ae] (?:adult\w*|minoren\w*)\b|\b(?:per accedere ai colloqui|per la fruizione del servizio|autorizzazione per gli alunni minorenni)\b"
PROFESSIONAL_ROLE=r"\b(?:espert[oaie]|professionist[aei]|psicolog[oaie]|psicoterapeut[aei]|counsell?ors?|mentor)\b"
SERVICE_RECRUITMENT=r"\b(?:selezion\w*|reclut\w*|conferimento|individuazione)\b[^.;]{0,80}"+PROFESSIONAL_ROLE
def recruitment_signal(title,body=''):
    t=norm(title).replace('_',' '); b=norm(body)
    # A communication about a functioning service, without a professional call,
    # cannot be promoted merely because it contains psychology vocabulary.
    body_match=re.search(RECRUIT_INTENT+'|'+PROFESSIONAL_APPLICATION,b,re.I)
    if hit(SERVICE_TOPIC,t+' '+b):
        if hit(SERVICE_ACCESS_FORM,b) and not (
                hit(SERVICE_RECRUITMENT+'|'+DIRECT_CALL,t) or hit(SERVICE_RECRUITMENT,b)):
            return None
        if hit(SERVICE_COMMUNICATION,b) and not body_match:
            return None
    title_match=re.search(RECRUIT_INTENT+'|'+DIRECT_CALL,t,re.I)
    if title_match:
        return {'kind':'title','evidence':title_match[0]}
    if body_match:
        return {'kind':'document','evidence':body_match[0]}
    return None

def needs_recruitment_proof(title):
    return hit(SERVICE_TOPIC,norm(title).replace('_',' ')) and not recruitment_signal(title)

def retain_recruitment(row):
    return (not needs_recruitment_proof(row['title'])
            or row.get('recruitment_evidence',{}).get('kind')=='document')

def classify_detail(title, body=''):
    t=norm(title).replace('_',' '); b=norm(body)
    if rejected(t) or not hit(RECRUIT+'|'+ADDITIONAL_RECRUITMENT,t) or hit(r'^(?:bandi di concorso|concorsi attivi|avvisi di selezione|bandi e concorsi)\s*$',t): return None
    if b and (hit(EXCLUSIVE_INTERNAL,b) or MANDATORY_INTERNAL.search(b)): return None
    if (hit(SERVICE_TOPIC,t) or hit(SERVICE_COMMUNICATION,b)) and not recruitment_signal(t,b): return None
    if hit(ROLE,t): return ('alta','Dirigente psicologo' if re.search(r'\bdirigent[ei]\s+(?:sanitar[ioae]+\s+)?psicolog[oaie]\b',t,re.I) else 'Psicologia / counseling','Profilo o servizio esplicito nel titolo')
    if hit(ACTIVITY,t) and hit(ASSIGNMENT,t): return ('da verificare','Mentoring' if hit(r'\bmentoring\b',t) else 'Counseling','Selezione professionale nel titolo')
    if not b or not hit(GENERIC,t): return None
    # Generic calls require specific professional evidence in the notice, not navigation or project buzzwords.
    # Explicit numbered professional profiles in a collaborative research call.
    if hit(r'\bcollaborazion\w*\s+scientific\w*',t) and hit(r'\b(?:selezion\w*|reclut\w*|avvis\w*)\b',t) and hit(r'(?:^|[.;]\s*|\s)[a-z0-9]{1,3}\)\s*(?:psicolog[oaie]|psicoterapeut[aei])\b',b):
        return ('da verificare','Psicologia','Profilo professionale esplicito nell’elenco del documento')
    # A branch with an explicit request for a psychologist is distinct from a generic health call.
    if hit(r'\bspecialistica\s+ambulatoriale\b',t) and hit(r'\bbranca\s+(?:di\s+)?psicologia\b',b) and hit(r'\brichied\w*\s+(?:un[ao]?\s+)?psicolog[oaie]\b',b):
        return ('da verificare','Psicologia','Branca Psicologia e richiesta professionale esplicita')
    if hit(REQUIREMENT,b) or hit(DEGREE_LIST,b): return ('da verificare','Psicologia','Requisito di psicologia rilevato nel documento')
    if hit(BODYROLE+r'(?:'+ROLE+'|'+ACTIVITY+')',b):
        return ('da verificare','Mentoring / counseling' if hit(ACTIVITY,b) else 'Psicologia','Profilo o attività associati a una selezione nel documento')
    # A title specifying a generic recruitment may be confirmed by an explicit counseling project.
    if hit(ASSIGNMENT,t) and hit(r'\bprogett\w*\s+di\s+(?:counsell?ing|mentoring)\b',b):
        return ('da verificare','Mentoring / counseling','Progetto specifico nel documento')
    return None
PRIMARY_CANDIDATE=r'espert\w*|professionist\w*|turni? vacant\w*|incaric\w* specialistica ambulatoriale|personale esterno|incaric\w* autonom\w*|pnrr|agenda sud|dispersione|orientamento|reclutamento|avviso pubblico|avviso di selezione'
GENERIC_DISCOVERY=r'conferimento.*incaric|bors[ae] (?:di )?(?:studio|ricerca)|incaric\w*.*(?:collaborazione|consulenza)|centro.{0,6}famigli|concors\w* pubblic|procedur\w* comparativ|selezion\w* (?:per titoli|personale)'
THEMATIC_DISCOVERY=r'\b(?:educazione\s+affettiva|gestione\s+delle\s+emozioni|intelligenza\s+emotiva|psicologia\s+scolastica|sportell[oi].{0,30}ascolto|benessere\s+psicologico)\b'
GENERIC_LIMIT=3

def thematic_attachment_candidate(title):
    """Read a bounded set of thematic pages, not an automatic job match."""
    return hit(THEMATIC_DISCOVERY,title) and not hit(POST,title) and not hit(IRRELEVANT,title)

def attachment_recruitment(title,body):
    """Only independent attachment text with application evidence can qualify."""
    if not body or hit(ANNULMENT_TITLE,norm(title).replace('_',' ')) or hit(COURSE_ADMISSION_TITLE,norm(title).replace('_',' ')) or not deadline(body)[0] or not recruitment_signal('',body):
        return False
    if not hit(PROFESSIONAL_APPLICATION,body) and not hit(r'\b(?:far\s+pervenire|presentare|inviare)\b.{0,100}\bcandidatur\w*\b',body):
        return False
    return bool(hit(ROLE,body) or hit(REQUIREMENT,body)) and not hit(EXCLUSIVE_INTERNAL,body) and not MANDATORY_INTERNAL.search(norm(body))

GENERIC_CONTEXT=r'centro.{0,6}famigli|psicoeduc|genitorial|socio.educativ|scienze umane|\bm[- /]edf\b|\bm[- /]psi\b|\bmentoring\b|inclusione sociale'


def title_route(title):
    if not hit(RECRUIT+'|'+ADDITIONAL_RECRUITMENT,title) or rejected(title) or hit(r'\b(?:studenti|alunni) destinatari\b',title):
        return None
    if any(hit(pattern,title) for pattern in (DIRECT,INDIRECT,PRIMARY_CANDIDATE)):
        return 'regular'
    if hit(GENERIC_DISCOVERY,title):
        return 'generic'
    return None


def review_allowed(title,body):
    return bool(title_route(title) and body and recruitment_signal(title,body) and not hit(EXCLUSIVE_INTERNAL,body) and not MANDATORY_INTERNAL.search(body)
                and not hit(r'\briservat[oaie] (?:al|ai|a) (?:sol[oi]|titolari|personale[^.;]{0,135}in servizio)\b',body))


def classify(title, body=''):
    result=classify_detail(title,body)
    return result[0] if result else None
def retain_notice(row):
    # Legacy records lacking document evidence must be verified again by the crawler.
    if rejected(row['title']) or not retain_recruitment(row): return False
    if row.get('filter_version')==FILTER_VERSION: return True
    return classify_detail(row['title']) is not None

def public_http_url(url):
    try:
        parsed=urlsplit(url)
        host=(parsed.hostname or '').rstrip('.').lower()
        if parsed.scheme not in ('http','https') or parsed.username or parsed.password or not host:
            return False
        try:
            ip=ipaddress.ip_address(host)
        except ValueError:
            return ('.' in host and not host.endswith(('.localhost','.local','.internal'))
                    and not re.fullmatch(r'[0-9.]+',host))
        return ip.is_global and not ip.is_multicast
    except ValueError:
        return False

def canonical(base,href):
    url=urljoin(base,href)
    if not public_http_url(url):
        return ''
    u=urlsplit(url)
    fragment=u.fragment if portal_kind(url) and u.fragment.startswith(('/', '!/')) else ''
    return urlunsplit((u.scheme,u.netloc,u.path,u.query,fragment))
def soup_links(soup,base):
    for a in soup.select('a[href]'):
        text=clean(a.get_text(' ',strip=True) or a.get('title','') or a.get('aria-label',''))
        url=canonical(base,a['href'])
        if text and url and url!=base: yield text,url

def strong_etag(value):
    return isinstance(value,str) and bool(re.fullmatch(r'"[!#-~]{1,250}"',value))

class Crawler:
    def __init__(self,max_requests=180,browser_budget=None,semantic=None,*,adaptive=True,source_memory=None,smart_validator=True):
        self.session=requests.Session(); self.session.headers['User-Agent']=UA
        self.adaptive=adaptive
        self.source_memory=source_memory
        self.smart_validator=smart_validator
        self.robots={}; self.last={}; self.count=0; self.max_requests=max_requests; self.cache={}; self.pdf_hashes={}; self.robots_errors={}; self.ocr_count=0
        self.listing_entries={}
        self.unisa_entries={}
        self.school_attachments={}
        self.institutional_attachments={}
        self.principal_links={}
        self.discovery_links={}
        self.discovery_bases={}
        self.discovery_failures={}
        self.content_link_count={}
        self.notice_page_primary={}
        self.document_text={}
        self.pdf_quality={}
        self.pdf_receipts={}
        self.pdf_alternatives={}
        self.pdf_alternative_chars=0
        self.document_layout={}
        self.extended_ocr_url=None
        self.document_etags={}
        self.browser_budget=browser_budget
        self.render_attempted=False
        self.semantic=semantic
        self.inpa_metadata={}
    def remember_pdf_extraction(self,fingerprint,result):
        # Ephemeral per-scan storage, never serialized into the public catalog.
        report=result.metadata()
        alternatives=[]
        for view in result.alternatives():
            size=len(view["text"])
            if self.pdf_alternative_chars+size>2_000_000:
                report["alternative_cache_truncated"]=True
                continue
            alternatives.append(view)
            self.pdf_alternative_chars+=size
        self.pdf_quality.setdefault(fingerprint,[]).append(report)
        self.pdf_alternatives.setdefault(fingerprint,[]).append(alternatives)

    def discover_attachments(self,root,initial,fetch,*,available):
        return recover(root,initial,
            lambda target:self.discovery_links.get(target,[]) if target==root or self.content_link_count.get(target,141)<=20 else [],
            fetch,available=available)

    def allowed(self,url):
        if not public_http_url(url):
            return False
        u=urlsplit(url); host=f'{u.scheme}://{u.netloc}'
        if host not in self.robots:
            rp,n,err=load_robots(self.session,host+'/robots.txt')
            self.count+=n; self.robots[host]=rp; self.robots_errors[host]=err
        return self.robots[host].can_fetch(url,UA)
    def wait_for_host(self,url,deadline=None):
        parsed=urlsplit(url)
        origin=f'{parsed.scheme}://{parsed.netloc}'
        delay=max(1,self.robots[origin].crawl_delay(UA) or 0)
        remaining=max(0,delay-(time.monotonic()-self.last.get(parsed.netloc,0)))
        if remaining>45 or (deadline is not None and time.monotonic()+remaining>=deadline):
            return False
        time.sleep(remaining)
        self.count+=1
        self.last[parsed.netloc]=time.monotonic()
        return True

    def browser_listing(self,url):
        if not self.browser_budget or self.render_attempted or not self.allowed(url):
            return [],{}
        if not self.browser_budget.take():
            return [],{}
        self.render_attempted=True
        remaining=min(self.max_requests-self.count,16)
        deadline=time.monotonic()+12
        def reserve(request_url):
            if self.count>=self.max_requests or self.count>=start+remaining or not self.allowed(request_url):
                return False
            return self.wait_for_host(request_url,deadline)
        start=self.count
        rendered=render_public(url,UA,reserve)
        return school_listing(BeautifulSoup(rendered,'html.parser'),url) if rendered else ([],{})

    def get(self,url,etag=None,expected_hash=None):
        if not public_http_url(url):
            raise RuntimeError('Collegamento non pubblico')
        if url in self.cache: return self.cache[url]
        if self.source_memory:
            self.source_memory.before_request(url)
        if self.count>=self.max_requests: raise RuntimeError('limite richieste raggiunto')
        if not self.allowed(url): raise RuntimeError(self.robots_errors.get(urlsplit(url).scheme+'://'+urlsplit(url).netloc) or 'robots.txt: accesso non consentito')
        if self.count>=self.max_requests: raise RuntimeError('limite richieste raggiunto')
        if not self.wait_for_host(url):
            raise RuntimeError('Crawl-delay superiore al tempo disponibile')
        headers={'If-None-Match':etag} if etag else None
        with self.session.get(url,headers=headers,timeout=(5,12),stream=True,allow_redirects=False) as r:
            if self.source_memory:
                self.source_memory.note_http(url,r.status_code,r.headers)
            if r.status_code==304 and etag:
                return ('unchanged','',[],url)
            if r.is_redirect:
                dest=canonical(url,r.headers.get('Location',''))
                if not dest or dest==url: raise RuntimeError('redirect non valido')
                self.cache[url]=None
                try:
                    obj=self.get(dest)
                    if obj is None: raise RuntimeError('ciclo di redirect')
                    self.cache[url]=obj; return obj
                except Exception: self.cache.pop(url,None); raise
            r.raise_for_status(); data=bytearray()
            size_limit=MAX_BURC_BYTES if burc_pdf(url) else MAX_BYTES
            for chunk in r.iter_content(65536):
                data.extend(chunk)
                if len(data)>size_limit: raise RuntimeError(f'documento oltre {size_limit // 1024**2} MB')
            if data[:5]==b'%PDF-' and burc_pdf(url):
                obj=('gazette_pdf',burc_pages(data),[],url)
            elif urlsplit(url).hostname in INPA_HOSTS and urlsplit(url).path=='/sitemap-bandi.xml':
                obj=('inpa_sitemap','',inpa_sitemap_entries(data),url)
            else:
                content_type=r.headers.get('Content-Type','').lower()
                fingerprint=hashlib.sha256(data).hexdigest()
                if fingerprint==expected_hash and data[:5]==b'%PDF-':
                    return ('unchanged','',[],url)
                extended=url==self.extended_ocr_url
                def ocr_with_budget(pdf):
                    if self.ocr_count>=2:
                        return ''
                    self.ocr_count+=1
                    return ocr_pdf(pdf,pages=16) if extended else ocr_pdf(pdf)

                def targeted_ocr_with_budget(pdf,page_numbers):
                    if self.ocr_count>=2:
                        return {}
                    self.ocr_count+=1
                    return ocr_pdf_pages(pdf,page_numbers,max_pages=16 if extended else 3)

                document=self.document_text.get(fingerprint)
                if document is None:
                    document=extract_document(bytes(data),url,content_type,ocr_with_budget,extended=extended,
                                              ocr_pages=targeted_ocr_with_budget,
                                              pdf_result=lambda result:self.remember_pdf_extraction(fingerprint,result))
                if document:
                    kind, body=document
                    if kind=='pdf' and bytes(data).startswith(b'%PDF-'):
                        reports=self.pdf_quality.get(fingerprint,[])
                        report=reports[0] if reports else {}
                        self.pdf_receipts[url]={'sha256':fingerprint,'bytes':len(data),
                            'declared_pages':report.get('declared_pages'),'readable':bool(body.strip())}
                    if not body.strip():
                        raise RuntimeError(f'{kind.upper()} non leggibile o senza testo estraibile')
                    self.document_text[fingerprint]=document
                    if kind in ('pdf','docx'):
                        self.document_layout[url]=body
                    if kind=='pdf':
                        self.pdf_hashes[url]=fingerprint
                        if self.source_memory:
                            reports=self.pdf_quality.get(fingerprint,[])
                            report=reports[0] if reports else {}
                            complete=(bool(report.get('declared_pages')) and report.get('declared_pages')==report.get('processed_pages') and not report.get('flags') and all(not p.get('flags') for p in report.get('pages',[])))
                            self.source_memory.remember_pdf(url,fingerprint,r.headers,complete=complete)
                    validator=r.headers.get('ETag','')
                    if kind in ('pdf','docx') and strong_etag(validator):
                        self.document_etags[url]=validator
                    obj=(kind,clean(body),[],url)
                    self.cache[url]=obj
                    return obj
                is_feed=bool(re.search(rb'<(?:rss|feed)\b',data[:1000],re.I))
                soup=BeautifulSoup(bytes(data),'xml' if is_feed else 'html.parser')
                if not is_feed and access_challenge(soup):
                    raise RuntimeError('access challenge')
                for el in soup(['script','style','noscript']): el.decompose()
                links=[]
                self.principal_links[url]={
                    canonical(url,tag['href']) for tag in soup.select('a[href]')
                    if (public_attachment(urljoin(url,tag['href'])) or looks_like_attachment(tag.get('title','')))
                    and any(attachment_names_principal(label) for label in (
                        tag.get('title',''), tag.get('download',''), tag.get_text(' ',strip=True)))
                }
                for title,href in public_links(soup,url):
                    target=canonical(url,href)
                    if target and target!=url: links.append((clean(title),target))
                if is_feed:
                    links=rss_links(soup,url)
                    links=list(links)
                elif portal_kind(url):
                    listing, attachments=school_listing(soup,url)
                    links=list(dict.fromkeys([*listing,*links]))
                    self.school_attachments[url]=attachments
                else:
                    listing, row_files=institutional_listing(soup,url,canonical)
                    links=list(dict.fromkeys([*listing,*links]))
                    if row_files:
                        self.institutional_attachments[url]=row_files
                hostname=urlsplit(url).hostname
                if hostname==GOV_HOST:
                    official_links, entries=gazzetta_page(soup,url)
                    links=official_links or links
                    self.listing_entries[url]=entries
                elif hostname in BURC_HOSTS:
                    links.extend(burc_links(soup,url))
                elif hostname in INPA_HOSTS:
                    self.inpa_metadata[url]=inpa_metadata(soup,include_other_regions=True)
                elif hostname=='web.unisa.it' and urlsplit(url).path==UNISA_TEACHING:
                    self.unisa_entries[url]=unisa_teaching_page(soup,url)
                content=soup.select_one('.dettaglio_atto_testo pre') if hostname==GOV_HOST else None
                if content is None:
                    content=soup.select_one('article, main, [role=main], #content, .entry-content')
                if content:
                    for el in content.select('nav,header,footer,aside,.related-posts,.related,.sidebar,.menu,.widget,.breadcrumbs'): el.decompose()
                if content and content.select_one('h1') and title_route(content.select_one('h1').get_text(' ',strip=True)):
                    hosted={}
                    for anchor in content.select('a[href]'):
                        target=canonical(url,anchor['href'])
                        if (target and urlsplit(target).hostname==urlsplit(url).hostname
                                and public_attachment(target)
                                and (attachment_names_principal(anchor.get_text(' ',strip=True))
                                     or attachment_names_principal(urlsplit(target).path.rsplit('/',1)[-1]))):
                            hosted[target]=None
                    if len(hosted)==1:
                        self.notice_page_primary[url]=next(iter(hosted))
                resolution_base=document_base(soup,url,canonical)
                self.discovery_bases[url]=resolution_base!=url
                self.discovery_links[url]=scoped_links(content,url,canonical,resolution_base=resolution_base)
                self.content_link_count[url]=len(content.select('a[href]')) if content else len(links)
                text=clean(content.get_text(' ',strip=True)) if content else ''
                obj=('html',text,links,url)
            self.cache[url]=obj; return obj
    def scan(self,src,previous=None,progress=None):
        previous=previous or {}
        archived_aliases={alias:row for row in previous.values()
                          if row.get('source_id')==src['id'] and row.get('status')=='scaduto'
                          for alias in row.get('alias_ids',[])}
        cancellation_acts=[]; cancellation_originals=[]
        errors=[]; notices=[]; amendments=[]; queue=[(url,0) for url in [src['url'],*src.get('alternate_start_urls',[])]]; visited=set(); detail=set(); docs=set(); pages=0
        failed=set(); observed=set(); documents_read=set(); metrics=Counter()
        checkpoint=None
        deferred={}
        adaptive_deferred={}
        adaptive_queue=[]
        profile=profile_for(src)
        semantic_reviews=[]
        today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
        def problem(stage,url,message):
            metrics[f'{stage}_errors']+=1
            errors.append({'stage':stage,'url':url,'error':message})
        def get(url,etag=None,stage='listing',expected_hash=None):
            if url in failed:
                return None
            try:
                request={}
                if etag:
                    request['etag']=etag
                if expected_hash:
                    request['expected_hash']=expected_hash
                result=self.get(url,**request)
            except Exception as e:
                failed.add(url)
                category='source_memory_retry_after' if isinstance(e,MemoryDeferred) else failure_category(e)
                self.discovery_failures[url]=category
                metrics['acquisition_'+category]+=1
                problem(stage,url,str(e)[:180])
                return None
            if result[0] in ('pdf','docx','zip','gazette_pdf'):
                documents_read.add(result[3])
            if stage=='detail' and result[0]!='unchanged':
                metrics['details_read']+=1
            if result[0]=='unchanged':
                metrics['reused']+=1
            return result
        def add(title,url,body,attachments,pay_parts,metadata=None,official_article=None,primary_url=None,amendment=None,academic=None,exploratory=False):
            metadata=metadata or {}
            primary=primary_document({'url':url,'documents':attachments,'primary_document_url':primary_url})
            cached=self.cache.get(primary) if primary else None
            resolved=cached[3] if cached else primary
            scope=position_scope(resolved,self.document_layout[resolved],src.get('municipality')) if resolved in self.document_layout and not academic else None
            listing=self.cache.get(url)
            authority={url,resolved,official_article,listing[3] if listing else None}
            checked={'url':url,'documents':attachments}
            if primary_url:
                checked['primary_document_url']=primary_url
            parts=list(pay_parts)
            for original, result in ((url,listing),(primary,cached)):
                if result and result[3]!=original:
                    parts.extend((original,text) for part_url,text in pay_parts if part_url==result[3])
            ident=notice_id(src['id'],url)
            if scope is None and previous.get(ident,{}).get('deadline_conflicts'):
                checked['deadline_conflicts']=previous[ident]['deadline_conflicts']
            verify(checked,parts,official_article=official_article)
            trusted_body=' '.join(text for source,text in pay_parts if source in authority)
            classification_body=trusted_body if exploratory or needs_recruitment_proof(title) else body
            intent=recruitment_signal(title,trusted_body or classification_body)
            if (needs_recruitment_proof(title) or hit(SERVICE_COMMUNICATION,trusted_body)) and not intent and not academic and scope is None:
                metrics['discarded']+=1
                return
            decision=classify_detail(title,classification_body) if scope is None else None
            if scope is not None and scope[0] and not rejected(title) and hit(RECRUIT,title):
                decision=('alta','Psicologia','Profilo o requisito individuato nella sezione del singolo incarico')
            if academic and not rejected(title):
                decision=('da verificare','Insegnamento','Insegnamento affine alla psicologia indicato nel portale di ateneo')
            if not decision:
                linked_change=ANNOUNCEMENT.search(title[:100])
                if (self.semantic and src.get('semantic_pilot') and scope is None and not linked_change
                        and semantic_review_current(checked,today)
                        and metrics['semantic_read']<6 and review_allowed(title,classification_body)):
                    for source in dict.fromkeys(filter(None,(resolved,official_article,url,listing[3] if listing else None))):
                        passage=next((text for part_url,text in pay_parts if part_url==source and text),None)
                        if not passage or (deadline(passage)[0] or '9999')<today:
                            continue
                        result=self.semantic.assess(title,passage)
                        if not result:
                            continue
                        metrics['semantic_read']+=1
                        if result['margin']>=REVIEW_MARGIN:
                            semantic_reviews.append({'id':notice_id(src['id'],url),'url':url,'title':title[:400],
                                                     'entity':metadata.get('name',src['name']),'province':metadata.get('province',src['province']),
                                                     'sector':src['sector'],'source_id':src['id'],'source':source,
                                                     **{key:checked[key] for key in ('deadline','deadline_document_read','deadline_conflicts') if checked.get(key)},
                                                     **result})
                        break
                metrics['discarded']+=1
                return
            rating,category,evidence=decision
            d,e=deadline(body)
            fingerprint=self.pdf_hashes.get(resolved)
            row={'id':ident,'title':title[:400],'entity':metadata.get('name',src['name']),'province':metadata.get('province',src['province']),'sector':src['sector'],'url':url,'documents':attachments,'relevance':rating,'category':category,'match_reason':evidence,'filter_version':FILTER_VERSION,'primary_hashes':[fingerprint] if fingerprint else [],'hourly_rates':collect_hourly(pay_parts),'compensation_checked':bool(pay_parts),'notice_details':extract_details(pay_parts,e),'deadline':d,'deadline_evidence':e,'source_id':src['id'],'positions_version':1}
            if intent:
                row['recruitment_evidence']=intent
            if primary_url:
                row['primary_document_url']=primary_url
            if amendment:
                row['amendment']=amendment
            if url in self.document_etags:
                row['document_etag']=self.document_etags[url]
            row.update(checked)
            trusted={url,primary,official_article}
            evidence_parts=[(part_url,text) for part_url,text in parts if part_url in trusted]
            fields=extract_evidence(evidence_parts,src.get('municipality'))
            if academic:
                fields['academic_subject']={'value':academic['subject'],'evidence':academic['subject'],'source':academic['source']}
            if fields:
                row['document_evidence']=fields
            row['notice_details']=extract_details(pay_parts,row.get('deadline_evidence'))
            if self.smart_validator:
                row['smart_validator_version']=SMART_VALIDATOR_VERSION
            if scope is not None:
                apply_position_scope(row,scope)
            elif self.smart_validator and not academic:
                groups=self.pdf_alternatives.get(fingerprint,[]) if fingerprint else []
                reports=self.pdf_quality.get(fingerprint,[]) if fingerprint else []
                # Only a single unambiguous principal PDF; do not merge archive members.
                views=groups[0] if len(groups)==1 and len(reports)==1 else []
                quality=reports[0] if len(groups)==1 and len(reports)==1 else None
                smart_validate(row,evidence_parts,original=resolved,views=views,report=quality)
            old=previous.get(ident) or archived_aliases.get(ident,{})
            if (row.get('deadline_document_read') is False and not row.get('deadline') and not row.get('deadline_conflicts')
                    and not amendment and not old.get('replaced_by') and not old.get('deadline_conflicts')
                    and old.get('validity_version')==2
                    and old.get('deadline') and old['deadline']<today and old.get('deadline_source')
                    and old.get('deadline_evidence')):
                for field in ('deadline','deadline_source','deadline_evidence','deadline_review'):
                    if field in old:
                        row[field]=old[field]
                row['notice_details']['deadline_time']=old.get('notice_details',{}).get('deadline_time')
            if not row.get('deadline_source'):
                metrics['missing_deadline']+=1
            if self.smart_validator and src['sector']=='Scuole' and resolved and fingerprint:
                reports=self.pdf_quality.get(fingerprint,[])
                passage=next((body for part_url,body in pay_parts if part_url==resolved),None)
                if passage and len(reports)==1 and not reports[0].get('flags'):
                    identity=protocol_identity(passage)
                    if identity:
                        row['smart_protocol_identity']=list(identity)
                        cancellation_originals.append((url,passage))
            notices.append(row)
        def previous_pdf(title, link):
            if not src.get('revalidate_pdf'):
                return None
            row=previous.get(notice_id(src['id'],link),{})
            hashes=row.get('primary_hashes',[])
            if (row.get('source_id')==src['id'] and row.get('url')==link
                    and row.get('title')==title[:400] and primary_document(row)==link
                    and set(row.get('documents',[]))=={link}
                    and row.get('validity_version')==2 and row.get('filter_version')==FILTER_VERSION
                    and row.get('positions_version')==1 and not row.get('replaced_by')
                    and (not self.smart_validator or row.get('smart_validator_version')==SMART_VALIDATOR_VERSION)
                    and not row.get('smart_validation',{}).get('deadline_review_required')
                    and not row.get('deadline_conflicts') and row.get('deadline')
                    and row['deadline']>=today and row.get('deadline_evidence') and row.get('deadline_source')==link
                    and len(hashes)==1 and re.fullmatch(r'[0-9a-f]{64}',hashes[0])):
                return hashes[0]
            return None

        def scan_candidate(title,link,actual,metadata,update,is_gazzetta,is_specialty,exploratory=False):
            prior=previous.get(notice_id(src['id'],link),{})
            if self.source_memory and (not self.smart_validator or prior.get('smart_validator_version')==SMART_VALIDATOR_VERSION) and self.source_memory.reusable(src,title,link,prior,today,FILTER_VERSION,update=update,exploratory=exploratory):
                # The listing was read today; the archived original is not claimed re-read.
                if self.count<self.max_requests and self.allowed(link):
                    detail.add(link)
                    metrics['source_memory_reused']+=1
                    notices.append({**prior,'_source_memory_reused':True})
                    return
            validator=prior.get('document_etag')
            if (not strong_etag(validator) or prior.get('source_id')!=src['id']
                    or prior.get('url')!=link or prior.get('title')!=title[:400]
                    or set(prior.get('documents',[]))!={link}
                    or not prior.get('compensation_checked') or prior.get('filter_version')!=FILTER_VERSION
                    or prior.get('positions_version')!=1
                    or (self.smart_validator and prior.get('smart_validator_version')!=SMART_VALIDATOR_VERSION)
                    or prior.get('smart_validation',{}).get('deadline_review_required')):
                validator=None
            if self.extended_ocr_url is None and is_specialty(title,link):
                self.extended_ocr_url=link
            fingerprint=previous_pdf(title,link) if not update else None
            detail.add(link); o=get(link,None if fingerprint else validator,stage='detail',expected_hash=fingerprint)
            text=''; attachments=[]; pay_parts=[]; official_article=None
            transient_memory_errors={'source_memory_retry_after','http_429','http_503'}
            if not o and self.source_memory and self.discovery_failures.get(link) in transient_memory_errors:
                # Do not replace previous evidence on the first temporary refusal
                # or while an explicit server-requested waiting period is active.
                metrics['source_memory_temporary_detail']+=1
                return
            if o and o[0]=='unchanged':
                if self.extended_ocr_url==link:
                    self.extended_ocr_url=None
                if fingerprint:
                    metrics['reverified_pdf']+=1
                notices.append(dict(prior))
                return
            if o:
                typ,text,sub,final=o
                if typ in ('pdf','docx','zip'):
                    attachments=[link]
                    if typ in ('pdf','docx'):
                        pay_parts.append((final,text))
                else:
                    # Only use a document page, never the listing itself as evidence.
                    if final in visited or self.content_link_count.get(final,len(sub))>140:
                        text=''
                    if text:
                        pay_parts.append((final,text))
                    for at,al in sub:
                        if is_gazzetta and at=='Testo ufficiale Gazzetta':
                            official=get(al,stage='document')
                            if official and official[1]:
                                text+=' '+official[1]
                                official_article=official[3]
                                pay_parts.append((official_article,official[1]))
            row_primary,row_files=self.institutional_attachments.get(actual,{}).get(link,(None,[]))
            embedded=[*self.school_attachments.get(actual,{}).get(link,[]),*row_files]
            linked=[(at,al) for at,al in sub if public_attachment(al) or looks_like_attachment(at) or
                    (hit(r'\b(?:bando|avviso|allegato|documento)\b',at) and hit(r'pdf|download|allegat',al))] if o and typ=='html' else []
            if src['id']=='sele-inclusione' and o and typ=='html':
                # Follow the public notice page linked by the issuing authority.
                board=next((target for _, target in sub if urlsplit(target).hostname=='seleinclusione.soluzionipa.it'
                            and urlsplit(target).path=='/openweb/pratiche/bando_trasparenza.php'),None)
                if board:
                    listing=get(board,stage='document')
                    if listing and listing[0]=='html':
                        linked.extend((label,target) for label,target in listing[2]
                                      if urlsplit(target).hostname=='seleinclusione.soluzionipa.it'
                                      and urlsplit(target).path=='/openweb/portal/doc.php'
                                      and hit(r'\bbando\b',label) and not hit(r'domanda|determina',label))
            attachments_to_read=list(dict.fromkeys([*embedded,*(url for _,url in linked)]))
            if exploratory:
                labelled={target for label,target in linked if attachment_names_principal(label)}
                if row_primary:
                    labelled.add(row_primary)
                attachments_to_read=sorted(attachments_to_read,key=lambda target: target not in labelled)[:2]
            def reserve_document(al):
                if al==link or (al not in docs and len(docs)>=16):
                    return False
                docs.add(al)
                return True
            if o and typ=='html' and final not in visited and self.content_link_count.get(final,len(sub))<=140 and not exploratory:
                recovered,extra=self.discover_attachments(final,attachments_to_read,
                    lambda target:get(target,stage='document'),available=reserve_document)
                metrics['smart_discovery_attempts']+=extra
            else:
                recovered=[]
                for al in attachments_to_read:
                    if reserve_document(al):
                        doc=get(al,stage='document')
                        if doc and doc[0] in ('pdf','docx','zip'):
                            recovered.append((al,doc))
            for al,doc in recovered:
                if al not in attachments:
                    attachments.append(al)
                    text+=' '+doc[1]
                    if doc[0] in ('pdf','docx'):
                        pay_parts.append((doc[3],doc[1]))
            metrics['smart_discovery_recovered']+=sum(al not in attachments_to_read for al,_ in recovered)
            previous_primary=primary_document(prior) if prior else None
            if (self.source_memory and not update and prior.get('deadline_document_read') is True
                    and previous_primary and self.discovery_failures.get(previous_primary) in transient_memory_errors
                    and previous_primary not in attachments):
                # Keep the older evidence without marking the notice as newly read.
                metrics['source_memory_temporary_document']+=1
                return
            if self.smart_validator and src['sector']=='Scuole' and CANCEL_ACT_TITLE.search(title[:150]):
                for target,passage in pay_parts:
                    fingerprint=self.pdf_hashes.get(target)
                    reports=self.pdf_quality.get(fingerprint,[]) if fingerprint else []
                    if len(reports)==1 and not reports[0].get('flags') and cancellation_fact(title,target,passage):
                        cancellation_acts.append((title,target,passage))
                # Never turn a cancellation into a new recruitment.
                return
            change=None
            amended=(validate_amendment if self.smart_validator else linked_amendment)(title,link,sub,text) if update and o and typ=='html' else None
            if amended and (not self.smart_validator or src['sector']!='Scuole' or amended['type'] not in ('revoca','annullamento')):
                amendments.append(amended)
            if self.smart_validator and o and typ=='html' and final not in visited:
                change=co_published_amendment(title,final,sub,pay_parts)
                if change and change['identity_verified'] and change['type'] in ('revoca','annullamento'):
                    # Apply only to the uniquely linked original, not unrelated rows.
                    amendments.append({**change,'url':change['source']})
                    # Do not mark the listing/detail URL until the principal is identified.
            named=self.principal_links.get(final,set()).intersection(attachments) if o else set()
            if row_primary in attachments:
                named.add(row_primary)
            if o and typ=='html' and not exploratory and not named:
                # A nested original becomes primary only when exactly one PDF/DOCX
                # was retrieved and its filename explicitly identifies a notice.
                recovered_named={al for al,doc in recovered if doc[0] in ('pdf','docx') and
                                 attachment_names_principal(urlsplit(doc[3]).path.rsplit('/',1)[-1])}
                if len(recovered_named)==1:
                    named.update(recovered_named)
            if exploratory:
                named.update(target for label,target in linked
                             if target in attachments and attachment_names_principal(label))
            if src['id']=='sele-inclusione':
                named.update(target for label,target in linked if target in attachments and hit(r'\bbando\b',label)
                             and not hit(r'domanda|determina',label))
            primary_url=link if o and typ in ('pdf','docx') else next(iter(named)) if len(named)==1 else None
            if o and typ=='html' and text:
                linked_notice=self.notice_page_primary.get(final)
                if linked_notice and (not primary_url or primary_url==linked_notice):
                    primary_url=linked_notice
                    if linked_notice not in attachments:
                        attachments.append(linked_notice)
            if change and change['identity_verified'] and change['type'] in ('revoca','annullamento') and primary_url==change['original']:
                amendments.append({**change,'original':link,'url':change['source']})
            if exploratory and thematic_attachment_candidate(title):
                # Do not combine a tutor-only call, a communication and the
                # actual professional notice into a single eligibility decision.
                labels={target:label for label,target in linked}
                resolved_attachments={self.cache[target][3] if self.cache.get(target) else target:target
                                      for target in attachments}
                for target, passage in pay_parts:
                    attachment=resolved_attachments.get(target)
                    if target==link or not attachment or not attachment_recruitment(title,passage):
                        continue
                    from urllib.parse import unquote
                    filename=unquote(urlsplit(attachment).path.rstrip('/').rsplit('/',1)[-1]).replace('_',' ').replace('-',' ')
                    label=next((label for label in (labels.get(attachment,''),filename)
                                if classify_detail(label,passage)),None)
                    if label:
                        add(label,attachment,passage,[attachment],[(target,passage)],metadata,primary_url=attachment)
                return
            add(title,link,text,attachments,pay_parts,metadata,official_article,primary_url,amended,exploratory=exploratory)
        specialty=r'avviso (?:di )?pubblicazione incarichi specialistica ambulatoriale'
        def is_specialty(title,link):
            return src['id']=='asl-salerno' and urlsplit(link).hostname=='www.aslsalerno.it' and hit(specialty,title)
        is_gazzetta=src['id']=='gazzetta'
        is_burc=src.get('source_type')=='burc_issues' or src['id']=='burc'
        is_inpa=src.get('source_type')=='inpa_sitemap' or src['id']=='inpa'
        if is_inpa:
            queue=[(INPA_SITEMAP,0)]
        page_limit=10 if is_gazzetta else 7
        detail_limit=24 if is_gazzetta else 18
        reads_official_listing=False
        while (queue or adaptive_queue) and pages<page_limit and self.count<self.max_requests:
            if queue:
                url,depth=queue.pop(0)
            else:
                url,depth=adaptive_queue.pop(0)
                metrics['adaptive_navigation_attempts']+=1
            if url in visited: continue
            visited.add(url)
            issue=is_burc and checkpoint is not None and depth==1
            obj=get(url,stage='document' if issue else 'listing')
            if issue and (not obj or obj[0]!='gazette_pdf'):
                record_read(checkpoint,url,'',False)
                if obj:
                    problem('document',url,'Fascicolo BURC senza PDF riconoscibile')
                continue
            if not obj: continue
            pages+=1; kind,body,links,actual=obj
            observed.update(links if kind=='inpa_sitemap' else (target for _,target in links))
            if src.get('source_type')=='unisa_teaching' and actual in self.unisa_entries:
                reads_official_listing=True
                for link,entry in self.unisa_entries[actual].items():
                    close=f"Scadenza presentazione domande: {entry['closing']}"
                    closing_date,_=deadline(close)
                    if not closing_date or closing_date<today:
                        continue
                    if len(detail)>=detail_limit:
                        errors.append({'url':actual,'error':'Raggiunto il limite per gli insegnamenti affini'})
                        break
                    if link in detail:
                        continue
                    detail.add(link)
                    parts=[(actual,close)]
                    primary=None
                    for attachment in entry['documents']:
                        if not self.allowed(attachment):
                            problem('document',attachment,'Allegato escluso da robots.txt')
                            continue
                        docs.add(attachment)
                        document=get(attachment,stage='document')
                        if document and document[0]=='pdf':
                            parts.append((attachment,document[1]))
                            primary=attachment
                    title=f"{entry['subject']} – Incarico di insegnamento"
                    add(title,link,' '.join(part for _,part in parts),entry['documents'],parts,
                        official_article=actual,primary_url=primary,academic=entry)
                continue
            if kind=='inpa_sitemap':
                reads_official_listing=True
                active=[]
                for url in links:
                    saved=previous.get(notice_id(src['id'],url),{})
                    if (saved.get('source_id')==src['id'] and saved.get('url')==url
                            and (saved.get('deadline') or '')>=today and not saved.get('portal_status')):
                        active.append(url)
                refresh_limit=max(0,min(6,src.get('active_recheck_limit',0)))
                priority=sorted(active,key=lambda url: previous[notice_id(src['id'],url)]['deadline'])[:refresh_limit]
                batch,checkpoint,pending=pending_entries(links,progress or {},INPA_DETAIL_LIMIT,priority=priority)
                metrics['reused']+=len(links)-pending
                for link in batch:
                    if self.count>=self.max_requests:
                        break
                    if link in priority:
                        metrics['active_rechecked']+=1
                    needs_read=link not in checkpoint or bool(checkpoint[link]['failures'])
                    detail.add(link)
                    item=get(link,stage='detail')
                    metadata=self.inpa_metadata.get(item[3]) if item else None
                    record_read(checkpoint,link,links[link],metadata is not None)
                    if not metadata:
                        pending+=int(not needs_read)
                        if item:
                            problem('detail',link,'Scheda inPA senza area geografica riconoscibile')
                        continue
                    pending-=int(needs_read)
                    _, passage, _, final=item
                    if not metadata['campania']:
                        metrics['discarded']+=1
                        continue
                    if metadata['closed']:
                        old=previous.get(notice_id(src['id'],link))
                        if old and metadata.get('portal_status'):
                            notices.append({**old,'portal_status':metadata['portal_status']})
                            metrics['portal_closed']+=1
                        else:
                            metrics['discarded']+=1
                        continue
                    # Cite the labelled official field, never the sitemap timestamp.
                    closing=metadata['closing']
                    evidence=f'Data chiusura candidature: {closing}' if closing else ''
                    pay_parts=[(final,passage)] if passage else []
                    if evidence:
                        pay_parts.append((final,evidence))
                    add(metadata['title'],link,passage,[],pay_parts,metadata)
                metrics['pending']=pending
                continue
            if kind=='gazette_pdf':
                if len(body)>MAX_BURC_PAGES+1:
                    problem('document',actual,'Fascicolo BURC letto fino a pagina 1000')
                if issue:
                    record_read(checkpoint,url,'',True)
                    metrics['pending']-=1
                docs.add(actual)
                for number,title,passage,context in burc_notices(body):
                    permalink=f'{actual}#page={number}'
                    province=PROVINCES.search(context)
                    metadata={'province':province[1].title()} if province else {}
                    detail.add(permalink)
                    metrics['details_read']+=1
                    add(title,permalink,passage,[],[(permalink,passage)],metadata)
                continue
            if kind in ('pdf','docx','zip'): continue
            entries=self.listing_entries.get(actual,{})
            public_board=portal_kind(actual)
            if public_board and not self.school_attachments.get(actual) and not any(
                    title_route(title)=='regular' for title,_ in links):
                try:
                    rendered, attachments=self.browser_listing(actual)
                    links=list(dict.fromkeys([*rendered,*links]))
                    if attachments:
                        self.school_attachments.setdefault(actual,{}).update(attachments)
                    if not attachments and not any(title_route(title)=='regular' for title,_ in rendered):
                        problem('listing',actual,'Nessuna riga di pubblicazione leggibile nell’albo')
                except Exception as exc:
                    problem('listing',actual,f'Rendering pubblico: {str(exc)[:155]}')
            if is_gazzetta and urlsplit(actual).path=='/gazzetta/concorsi/caricaDettaglio':
                reads_official_listing=True
            if is_burc:
                issues=dict.fromkeys((link for title,link in links if title=='Fascicolo BURC'),'')
                if depth==0 and issues:
                    reads_official_listing=True
                    batch,checkpoint,pending=pending_entries(issues,progress or {},BURC_ISSUE_LIMIT)
                    metrics['reused']+=len(issues)-pending
                    metrics['pending']=pending
                    for issue in batch:
                        queue.append((issue,depth+1))
                    continue
            for title,link in sorted(links,key=lambda pair: (not bool(previous_pdf(*pair)),not is_specialty(*pair),not bool(portal_kind(pair[1])),not hit(DIRECT,pair[0]),not hit(INDIRECT,pair[0]))):
                if is_gazzetta and title=='Sommario Gazzetta':
                    queue.append((link,depth+1))
                    continue
                pagination=title=='Pagina successiva'
                # Existing paths always retain priority. New same-origin routes
                # are considered only after the legacy queue is exhausted.
                if self.adaptive and depth<3 and not (is_gazzetta or is_burc or is_inpa or public_board) and len(adaptive_queue)<8:
                    reason=navigation_reason(profile,title,actual,link)
                    if reason and link not in visited and not any(q==link for q,_ in queue+adaptive_queue):
                        adaptive_queue.append((link,depth+1))
                        metrics['adaptive_'+reason+'_queued']+=1
                school=src['sector']=='Scuole'
                same_site=urlsplit(actual).hostname==urlsplit(link).hostname
                school_archive=school and school_section(title,actual,link)
                if depth<3 and pagination and (public_board or (school and depth>0 and same_site)):
                    if link not in visited and len(queue)<24 and not any(queued==link for queued,_ in queue):
                        queue.append((link,depth+1))
                    continue
                if (not (is_gazzetta or is_burc or public_board) and depth<3 and len(title)<100
                        and len(queue)<24 and link not in visited and not any(queued==link for queued,_ in queue)
                        and (portal_kind(link) or school_archive or hit(PORTAL,title) or title=='Notizie recenti RSS'
                             or hit(r'^\s*(?:avvisi|notizie|circolari|novit[aà]|bandi|concorsi|versione navigabile|pagina successiva|successiva)\s*$',title))):
                    queue.append((link,depth+1))
                if is_gazzetta and link not in entries: continue
                if title.startswith('Albo pretorio ') and portal_kind(link): continue
                update=bool((ANNOUNCEMENT.search(title[:100]) or (self.smart_validator and school and CANCEL_ACT_TITLE.search(title[:150]))) and hit(NOTICE,title))
                if link in detail: continue
                route='regular' if update else title_route(title)
                if (route=='generic' and (src.get('semantic_pilot') or src.get('read_generic_notices'))) or (route is None and src['sector']=='Scuole' and thematic_attachment_candidate(title)):
                    same_host=urlsplit(link).hostname==urlsplit(actual).hostname
                    if same_host or link in self.institutional_attachments.get(actual,{}):
                        deferred.setdefault(link,(title,actual,entries.get(link)))
                elif self.adaptive and route=='generic' and same_site and contextual_candidate(profile,title):
                    # No change to title_route, rejection or document proof.
                    adaptive_deferred.setdefault(link,(title,actual,entries.get(link)))
                if route!='regular' or len(detail)>=detail_limit:
                    continue
                scan_candidate(title,link,actual,entries.get(link),update,is_gazzetta,is_specialty)
        ordered=sorted(deferred.items(),key=lambda item: (
            not hit(GENERIC_CONTEXT,item[1][0]), not bool(self.institutional_attachments.get(item[1][1],{}).get(item[0])),
        ))
        # Keep the original generic slots first; new contextual candidates
        # fill only unused slots, never expand the per-source generic budget.
        if self.adaptive:
            ordered.extend((link,info) for link,info in adaptive_deferred.items() if link not in deferred)
        for link,(title,listing,metadata) in ordered[:GENERIC_LIMIT]:
            if self.count>=self.max_requests:
                break
            if link in detail:
                continue
            metrics['generic_read']+=1
            if link in adaptive_deferred and link not in deferred:
                metrics['adaptive_generic_read']+=1
            before=len(notices)
            scan_candidate(title,link,listing,metadata,False,is_gazzetta,is_specialty,exploratory=True)
            if len(notices)>before:
                metrics['generic_matches']+=1
        if src['id']=='anac' and pages and not detail:
            errors.append({'url':src['url'],'error':'Catalogo BDNCP: pagina raggiungibile, risultati di gara non esposti in HTML'})
        if pages and not detail and not reads_official_listing and not errors:
            errors.append({'url':src['url'],'error':'Nessun avviso candidato: struttura o copertura da verificare'})
        if queue or adaptive_queue or (not (is_inpa or is_burc) and len(detail)>=detail_limit) or len(docs)>=16: errors.append({'url':src['url'],'error':'Raggiunto un limite di scansione; copertura non completa'})
        if self.smart_validator and src['sector']=='Scuole':
            verified_updates=match_verified_cancellations(cancellation_acts,cancellation_originals)
            amendments.extend(verified_updates)
            metrics['verified_cancellations']+=len(verified_updates)
        status='error' if pages==0 else 'partial' if errors or metrics['pending'] else 'ok'
        diagnostic={'id':src['id'],'name':src['name'],'url':src['url'],'status':status,'pages':pages,
                    'details':len(detail),'documents':len(docs),'matches':len(notices),'errors':errors[:20],
                    'navigation_profile':profile.name if self.adaptive else 'baseline',
                    'amendments':amendments,'acquisition':{'links':len(observed),'documents_read':len(documents_read),**metrics}}
        if self.source_memory:
            diagnostic['source_memory_checkpoint']=self.source_memory.checkpoint(profile.name,status)
        if checkpoint is not None:
            diagnostic['portal_checkpoint']=checkpoint
        if semantic_reviews:
            diagnostic['semantic_reviews']=semantic_reviews
        return notices,diagnostic

def main():
    p=argparse.ArgumentParser(); p.add_argument('--max-requests',type=int,default=180); p.add_argument('--sources',type=Path,default=ROOT/'sources.json'); p.add_argument('--out',type=Path,default=ROOT/'site/data.json'); a=p.parse_args()
    sources=json.loads(a.sources.read_text()); c=Crawler(a.max_requests); now=datetime.now(timezone.utc).isoformat(); old={}
    if a.out.exists(): old={r['id']:r for r in json.loads(a.out.read_text()).get('notices',[]) if retain_notice(r)}
    diagnostics=[]; found={}; today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    for src in sources:
        rows,diag=c.scan(src,old); diagnostics.append(diag); print(src['name'],diag['status'],len(rows),flush=True)
        for r in rows:
            previous=old.get(r['id'],{}); r['first_seen']=previous.get('first_seen',now); r['last_seen']=now; found[r['id']]=r
    for k,r in old.items():
        if k not in found: found[k]=r
    apply_amendments(found.values(),diagnostics)
    merged=deduplicate(found.values())
    apply_reviewed_deadlines(merged,today,ROOT/'deadline_reviews.json')
    for r in merged:
        set_status(r,today,now)
    data={'version':VERSION,'last_scan':now,'requests':c.count,'sources':diagnostics,'notices':sorted(merged,key=lambda x:x['last_seen'],reverse=True)[:1500]}
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n'); print('Richieste',c.count,'risultati',len(found))
if __name__=='__main__': main()
, '',t)
    service_only=hit(SERVICE_UPDATE,t) and hit(PUBLIC_SERVICE,t) and not hit(RECRUITMENT_TERMS,t)
    sponsorship=bool(re.search(r'manifestazion\w*\s+d[’\x27]\s*interesse\s+a\s+supporto\s+del\s+progetto',t,re.I))
    return sponsorship or service_only or hit(ANNULMENT_TITLE,t) or hit(COURSE_ADMISSION_TITLE,t) or hit(PROCEDURE_UPDATE,t) or hit(POST,t) or hit(IRRELEVANT,t) or (hit(INTERNAL,t) and not hit(EXTERNAL,t))
ADDITIONAL_RECRUITMENT=r'\b(?:bors[ae] di (?:ricerca|studio)|conferimento (?:di |dell[’\x27])?incaric\w*|procedur\w* comparativ\w*)\b'


# A topic is not a recruitment procedure. Keep discovery permissive; require
# evidence of a professional opportunity before entering the public archive.
RECRUIT_INTENT=r"\b(?:selezion\w*|reclut\w*|conferimento|individuazion\w*|assunzion\w*|concors\w*|procedur\w*\s+comparativ\w*|manifestazion\w*\s+d(?:i|['’])\s*interesse|turni?\s+vacant\w*|mobilit[aà]\s+volontaria|stabilizzazion\w*|bors[ae]\s+di\s+(?:studio|ricerca)|incaric\w*\s+(?:professional\w*|di\s+insegnamento|specialistica\s+ambulatoriale)|avviso\s+(?:esterno|integrato))\b"
DIRECT_CALL=r"\b(?:bando\s+(?:di\s+avviso\s+)?(?:per\s+)?|avviso\s+pubblico\s+per\s+(?:un[ao]?\s+)?)(?:n\.\s*\d+\s+)?(?:psicolog[oaie]|psicoterapeut[aei]|counsell?ors?|mentor)\b|\bavviso\s+pubblico\s+a\s+tempo\s+(?:determinato|indeterminato)\b"
PROFESSIONAL_APPLICATION=r"\b(?:domand[ae]|istanz[ae]|candidatur[ae])\s+(?:di\s+partecipazione|di\s+ammissione|per\s+(?:l['’]\s*)?incaric\w*)\b|\b(?:presentar\w*|inviar\w*|trasmetter\w*)\s+(?:la\s+propria\s+)?candidatur\w*\b"
SERVICE_COMMUNICATION=r"\b(?:sar[aà]|saranno|[eè]|sono)\s+(?:gi[aà]\s+)?attiv[oaie]\b|\b(?:attivit[aà]|servizi[oi]|sportell[oi])\s+sar[aà]\s+a\s+cura\b|\b(?:prenotazion\w*|prenotar\w*)\s+(?:dei\s+|de[gl]li\s+|per\s+i\s+)?(?:colloqui|incontri|appuntament\w*)\b|\b(?:gli\s+)?(?:studenti|studentesse|alunni|famiglie)\s+(?:interessat\w*\s+)?potranno\s+(?:rivolgersi|prenotar\w*|acceder\w*)\b"
SERVICE_TOPIC=ROLE+'|'+ACTIVITY+'|'+r'\b(?:sportell[oi]|supporto psicologico|educazione emotiva|orientamento individuale)\b'
SERVICE_ACCESS_FORM=r"\bdomand[ae] di partecipazione per (?:l['’]\s*)?utenz[ae] (?:adult\w*|minoren\w*)\b|\b(?:per accedere ai colloqui|per la fruizione del servizio|autorizzazione per gli alunni minorenni)\b"
PROFESSIONAL_ROLE=r"\b(?:espert[oaie]|professionist[aei]|psicolog[oaie]|psicoterapeut[aei]|counsell?ors?|mentor)\b"
SERVICE_RECRUITMENT=r"\b(?:selezion\w*|reclut\w*|conferimento|individuazione)\b[^.;]{0,80}"+PROFESSIONAL_ROLE
def recruitment_signal(title,body=''):
    t=norm(title).replace('_',' '); b=norm(body)
    # A communication about a functioning service, without a professional call,
    # cannot be promoted merely because it contains psychology vocabulary.
    body_match=re.search(RECRUIT_INTENT+'|'+PROFESSIONAL_APPLICATION,b,re.I)
    if hit(SERVICE_TOPIC,t+' '+b):
        if hit(SERVICE_ACCESS_FORM,b) and not (
                hit(SERVICE_RECRUITMENT+'|'+DIRECT_CALL,t) or hit(SERVICE_RECRUITMENT,b)):
            return None
        if hit(SERVICE_COMMUNICATION,b) and not body_match:
            return None
    title_match=re.search(RECRUIT_INTENT+'|'+DIRECT_CALL,t,re.I)
    if title_match:
        return {'kind':'title','evidence':title_match[0]}
    if body_match:
        return {'kind':'document','evidence':body_match[0]}
    return None

def needs_recruitment_proof(title):
    return hit(SERVICE_TOPIC,norm(title).replace('_',' ')) and not recruitment_signal(title)

def retain_recruitment(row):
    return (not needs_recruitment_proof(row['title'])
            or row.get('recruitment_evidence',{}).get('kind')=='document')

def classify_detail(title, body=''):
    t=norm(title).replace('_',' '); b=norm(body)
    if rejected(t) or not hit(RECRUIT+'|'+ADDITIONAL_RECRUITMENT,t) or hit(r'^(?:bandi di concorso|concorsi attivi|avvisi di selezione|bandi e concorsi)\s*$',t): return None
    if b and (hit(EXCLUSIVE_INTERNAL,b) or MANDATORY_INTERNAL.search(b)): return None
    if (hit(SERVICE_TOPIC,t) or hit(SERVICE_COMMUNICATION,b)) and not recruitment_signal(t,b): return None
    if hit(ROLE,t): return ('alta','Dirigente psicologo' if re.search(r'\bdirigent[ei]\s+(?:sanitar[ioae]+\s+)?psicolog[oaie]\b',t,re.I) else 'Psicologia / counseling','Profilo o servizio esplicito nel titolo')
    if hit(ACTIVITY,t) and hit(ASSIGNMENT,t): return ('da verificare','Mentoring' if hit(r'\bmentoring\b',t) else 'Counseling','Selezione professionale nel titolo')
    if not b or not hit(GENERIC,t): return None
    # Generic calls require specific professional evidence in the notice, not navigation or project buzzwords.
    # Explicit numbered professional profiles in a collaborative research call.
    if hit(r'\bcollaborazion\w*\s+scientific\w*',t) and hit(r'\b(?:selezion\w*|reclut\w*|avvis\w*)\b',t) and hit(r'(?:^|[.;]\s*|\s)[a-z0-9]{1,3}\)\s*(?:psicolog[oaie]|psicoterapeut[aei])\b',b):
        return ('da verificare','Psicologia','Profilo professionale esplicito nell’elenco del documento')
    # A branch with an explicit request for a psychologist is distinct from a generic health call.
    if hit(r'\bspecialistica\s+ambulatoriale\b',t) and hit(r'\bbranca\s+(?:di\s+)?psicologia\b',b) and hit(r'\brichied\w*\s+(?:un[ao]?\s+)?psicolog[oaie]\b',b):
        return ('da verificare','Psicologia','Branca Psicologia e richiesta professionale esplicita')
    if hit(REQUIREMENT,b) or hit(DEGREE_LIST,b): return ('da verificare','Psicologia','Requisito di psicologia rilevato nel documento')
    if hit(BODYROLE+r'(?:'+ROLE+'|'+ACTIVITY+')',b):
        return ('da verificare','Mentoring / counseling' if hit(ACTIVITY,b) else 'Psicologia','Profilo o attività associati a una selezione nel documento')
    # A title specifying a generic recruitment may be confirmed by an explicit counseling project.
    if hit(ASSIGNMENT,t) and hit(r'\bprogett\w*\s+di\s+(?:counsell?ing|mentoring)\b',b):
        return ('da verificare','Mentoring / counseling','Progetto specifico nel documento')
    return None
PRIMARY_CANDIDATE=r'espert\w*|professionist\w*|turni? vacant\w*|incaric\w* specialistica ambulatoriale|personale esterno|incaric\w* autonom\w*|pnrr|agenda sud|dispersione|orientamento|reclutamento|avviso pubblico|avviso di selezione'
GENERIC_DISCOVERY=r'conferimento.*incaric|bors[ae] (?:di )?(?:studio|ricerca)|incaric\w*.*(?:collaborazione|consulenza)|centro.{0,6}famigli|concors\w* pubblic|procedur\w* comparativ|selezion\w* (?:per titoli|personale)'
THEMATIC_DISCOVERY=r'\b(?:educazione\s+affettiva|gestione\s+delle\s+emozioni|intelligenza\s+emotiva|psicologia\s+scolastica|sportell[oi].{0,30}ascolto|benessere\s+psicologico)\b'
GENERIC_LIMIT=3

def thematic_attachment_candidate(title):
    """Read a bounded set of thematic pages, not an automatic job match."""
    return hit(THEMATIC_DISCOVERY,title) and not hit(POST,title) and not hit(IRRELEVANT,title)

def attachment_recruitment(title,body):
    """Only independent attachment text with application evidence can qualify."""
    if not body or hit(ANNULMENT_TITLE,norm(title).replace('_',' ')) or hit(COURSE_ADMISSION_TITLE,norm(title).replace('_',' ')) or not deadline(body)[0] or not recruitment_signal('',body):
        return False
    if not hit(PROFESSIONAL_APPLICATION,body) and not hit(r'\b(?:far\s+pervenire|presentare|inviare)\b.{0,100}\bcandidatur\w*\b',body):
        return False
    return bool(hit(ROLE,body) or hit(REQUIREMENT,body)) and not hit(EXCLUSIVE_INTERNAL,body) and not MANDATORY_INTERNAL.search(norm(body))

GENERIC_CONTEXT=r'centro.{0,6}famigli|psicoeduc|genitorial|socio.educativ|scienze umane|\bm[- /]edf\b|\bm[- /]psi\b|\bmentoring\b|inclusione sociale'


def title_route(title):
    if not hit(RECRUIT+'|'+ADDITIONAL_RECRUITMENT,title) or rejected(title) or hit(r'\b(?:studenti|alunni) destinatari\b',title):
        return None
    if any(hit(pattern,title) for pattern in (DIRECT,INDIRECT,PRIMARY_CANDIDATE)):
        return 'regular'
    if hit(GENERIC_DISCOVERY,title):
        return 'generic'
    return None


def review_allowed(title,body):
    return bool(title_route(title) and body and recruitment_signal(title,body) and not hit(EXCLUSIVE_INTERNAL,body) and not MANDATORY_INTERNAL.search(body)
                and not hit(r'\briservat[oaie] (?:al|ai|a) (?:sol[oi]|titolari|personale[^.;]{0,135}in servizio)\b',body))


def classify(title, body=''):
    result=classify_detail(title,body)
    return result[0] if result else None
def retain_notice(row):
    # Legacy records lacking document evidence must be verified again by the crawler.
    if rejected(row['title']) or not retain_recruitment(row): return False
    if row.get('filter_version')==FILTER_VERSION: return True
    return classify_detail(row['title']) is not None

def public_http_url(url):
    try:
        parsed=urlsplit(url)
        host=(parsed.hostname or '').rstrip('.').lower()
        if parsed.scheme not in ('http','https') or parsed.username or parsed.password or not host:
            return False
        try:
            ip=ipaddress.ip_address(host)
        except ValueError:
            return ('.' in host and not host.endswith(('.localhost','.local','.internal'))
                    and not re.fullmatch(r'[0-9.]+',host))
        return ip.is_global and not ip.is_multicast
    except ValueError:
        return False

def canonical(base,href):
    url=urljoin(base,href)
    if not public_http_url(url):
        return ''
    u=urlsplit(url)
    fragment=u.fragment if portal_kind(url) and u.fragment.startswith(('/', '!/')) else ''
    return urlunsplit((u.scheme,u.netloc,u.path,u.query,fragment))
def soup_links(soup,base):
    for a in soup.select('a[href]'):
        text=clean(a.get_text(' ',strip=True) or a.get('title','') or a.get('aria-label',''))
        url=canonical(base,a['href'])
        if text and url and url!=base: yield text,url

def strong_etag(value):
    return isinstance(value,str) and bool(re.fullmatch(r'"[!#-~]{1,250}"',value))

class Crawler:
    def __init__(self,max_requests=180,browser_budget=None,semantic=None,*,adaptive=True,source_memory=None,smart_validator=True):
        self.session=requests.Session(); self.session.headers['User-Agent']=UA
        self.adaptive=adaptive
        self.source_memory=source_memory
        self.smart_validator=smart_validator
        self.robots={}; self.last={}; self.count=0; self.max_requests=max_requests; self.cache={}; self.pdf_hashes={}; self.robots_errors={}; self.ocr_count=0
        self.listing_entries={}
        self.unisa_entries={}
        self.school_attachments={}
        self.institutional_attachments={}
        self.principal_links={}
        self.discovery_links={}
        self.discovery_bases={}
        self.discovery_failures={}
        self.content_link_count={}
        self.notice_page_primary={}
        self.document_text={}
        self.pdf_quality={}
        self.pdf_receipts={}
        self.pdf_alternatives={}
        self.pdf_alternative_chars=0
        self.document_layout={}
        self.extended_ocr_url=None
        self.document_etags={}
        self.browser_budget=browser_budget
        self.render_attempted=False
        self.semantic=semantic
        self.inpa_metadata={}
    def remember_pdf_extraction(self,fingerprint,result):
        # Ephemeral per-scan storage, never serialized into the public catalog.
        report=result.metadata()
        alternatives=[]
        for view in result.alternatives():
            size=len(view["text"])
            if self.pdf_alternative_chars+size>2_000_000:
                report["alternative_cache_truncated"]=True
                continue
            alternatives.append(view)
            self.pdf_alternative_chars+=size
        self.pdf_quality.setdefault(fingerprint,[]).append(report)
        self.pdf_alternatives.setdefault(fingerprint,[]).append(alternatives)

    def discover_attachments(self,root,initial,fetch,*,available):
        return recover(root,initial,
            lambda target:self.discovery_links.get(target,[]) if target==root or self.content_link_count.get(target,141)<=20 else [],
            fetch,available=available)

    def allowed(self,url):
        if not public_http_url(url):
            return False
        u=urlsplit(url); host=f'{u.scheme}://{u.netloc}'
        if host not in self.robots:
            rp,n,err=load_robots(self.session,host+'/robots.txt')
            self.count+=n; self.robots[host]=rp; self.robots_errors[host]=err
        return self.robots[host].can_fetch(url,UA)
    def wait_for_host(self,url,deadline=None):
        parsed=urlsplit(url)
        origin=f'{parsed.scheme}://{parsed.netloc}'
        delay=max(1,self.robots[origin].crawl_delay(UA) or 0)
        remaining=max(0,delay-(time.monotonic()-self.last.get(parsed.netloc,0)))
        if remaining>45 or (deadline is not None and time.monotonic()+remaining>=deadline):
            return False
        time.sleep(remaining)
        self.count+=1
        self.last[parsed.netloc]=time.monotonic()
        return True

    def browser_listing(self,url):
        if not self.browser_budget or self.render_attempted or not self.allowed(url):
            return [],{}
        if not self.browser_budget.take():
            return [],{}
        self.render_attempted=True
        remaining=min(self.max_requests-self.count,16)
        deadline=time.monotonic()+12
        def reserve(request_url):
            if self.count>=self.max_requests or self.count>=start+remaining or not self.allowed(request_url):
                return False
            return self.wait_for_host(request_url,deadline)
        start=self.count
        rendered=render_public(url,UA,reserve)
        return school_listing(BeautifulSoup(rendered,'html.parser'),url) if rendered else ([],{})

    def get(self,url,etag=None,expected_hash=None):
        if not public_http_url(url):
            raise RuntimeError('Collegamento non pubblico')
        if url in self.cache: return self.cache[url]
        if self.source_memory:
            self.source_memory.before_request(url)
        if self.count>=self.max_requests: raise RuntimeError('limite richieste raggiunto')
        if not self.allowed(url): raise RuntimeError(self.robots_errors.get(urlsplit(url).scheme+'://'+urlsplit(url).netloc) or 'robots.txt: accesso non consentito')
        if self.count>=self.max_requests: raise RuntimeError('limite richieste raggiunto')
        if not self.wait_for_host(url):
            raise RuntimeError('Crawl-delay superiore al tempo disponibile')
        headers={'If-None-Match':etag} if etag else None
        with self.session.get(url,headers=headers,timeout=(5,12),stream=True,allow_redirects=False) as r:
            if self.source_memory:
                self.source_memory.note_http(url,r.status_code,r.headers)
            if r.status_code==304 and etag:
                return ('unchanged','',[],url)
            if r.is_redirect:
                dest=canonical(url,r.headers.get('Location',''))
                if not dest or dest==url: raise RuntimeError('redirect non valido')
                self.cache[url]=None
                try:
                    obj=self.get(dest)
                    if obj is None: raise RuntimeError('ciclo di redirect')
                    self.cache[url]=obj; return obj
                except Exception: self.cache.pop(url,None); raise
            r.raise_for_status(); data=bytearray()
            size_limit=MAX_BURC_BYTES if burc_pdf(url) else MAX_BYTES
            for chunk in r.iter_content(65536):
                data.extend(chunk)
                if len(data)>size_limit: raise RuntimeError(f'documento oltre {size_limit // 1024**2} MB')
            if data[:5]==b'%PDF-' and burc_pdf(url):
                obj=('gazette_pdf',burc_pages(data),[],url)
            elif urlsplit(url).hostname in INPA_HOSTS and urlsplit(url).path=='/sitemap-bandi.xml':
                obj=('inpa_sitemap','',inpa_sitemap_entries(data),url)
            else:
                content_type=r.headers.get('Content-Type','').lower()
                fingerprint=hashlib.sha256(data).hexdigest()
                if fingerprint==expected_hash and data[:5]==b'%PDF-':
                    return ('unchanged','',[],url)
                extended=url==self.extended_ocr_url
                def ocr_with_budget(pdf):
                    if self.ocr_count>=2:
                        return ''
                    self.ocr_count+=1
                    return ocr_pdf(pdf,pages=16) if extended else ocr_pdf(pdf)

                def targeted_ocr_with_budget(pdf,page_numbers):
                    if self.ocr_count>=2:
                        return {}
                    self.ocr_count+=1
                    return ocr_pdf_pages(pdf,page_numbers,max_pages=16 if extended else 3)

                document=self.document_text.get(fingerprint)
                if document is None:
                    document=extract_document(bytes(data),url,content_type,ocr_with_budget,extended=extended,
                                              ocr_pages=targeted_ocr_with_budget,
                                              pdf_result=lambda result:self.remember_pdf_extraction(fingerprint,result))
                if document:
                    kind, body=document
                    if kind=='pdf' and bytes(data).startswith(b'%PDF-'):
                        reports=self.pdf_quality.get(fingerprint,[])
                        report=reports[0] if reports else {}
                        self.pdf_receipts[url]={'sha256':fingerprint,'bytes':len(data),
                            'declared_pages':report.get('declared_pages'),'readable':bool(body.strip())}
                    if not body.strip():
                        raise RuntimeError(f'{kind.upper()} non leggibile o senza testo estraibile')
                    self.document_text[fingerprint]=document
                    if kind in ('pdf','docx'):
                        self.document_layout[url]=body
                    if kind=='pdf':
                        self.pdf_hashes[url]=fingerprint
                        if self.source_memory:
                            reports=self.pdf_quality.get(fingerprint,[])
                            report=reports[0] if reports else {}
                            complete=(bool(report.get('declared_pages')) and report.get('declared_pages')==report.get('processed_pages') and not report.get('flags') and all(not p.get('flags') for p in report.get('pages',[])))
                            self.source_memory.remember_pdf(url,fingerprint,r.headers,complete=complete)
                    validator=r.headers.get('ETag','')
                    if kind in ('pdf','docx') and strong_etag(validator):
                        self.document_etags[url]=validator
                    obj=(kind,clean(body),[],url)
                    self.cache[url]=obj
                    return obj
                is_feed=bool(re.search(rb'<(?:rss|feed)\b',data[:1000],re.I))
                soup=BeautifulSoup(bytes(data),'xml' if is_feed else 'html.parser')
                if not is_feed and access_challenge(soup):
                    raise RuntimeError('access challenge')
                for el in soup(['script','style','noscript']): el.decompose()
                links=[]
                self.principal_links[url]={
                    canonical(url,tag['href']) for tag in soup.select('a[href]')
                    if (public_attachment(urljoin(url,tag['href'])) or looks_like_attachment(tag.get('title','')))
                    and any(attachment_names_principal(label) for label in (
                        tag.get('title',''), tag.get('download',''), tag.get_text(' ',strip=True)))
                }
                for title,href in public_links(soup,url):
                    target=canonical(url,href)
                    if target and target!=url: links.append((clean(title),target))
                if is_feed:
                    links=rss_links(soup,url)
                    links=list(links)
                elif portal_kind(url):
                    listing, attachments=school_listing(soup,url)
                    links=list(dict.fromkeys([*listing,*links]))
                    self.school_attachments[url]=attachments
                else:
                    listing, row_files=institutional_listing(soup,url,canonical)
                    links=list(dict.fromkeys([*listing,*links]))
                    if row_files:
                        self.institutional_attachments[url]=row_files
                hostname=urlsplit(url).hostname
                if hostname==GOV_HOST:
                    official_links, entries=gazzetta_page(soup,url)
                    links=official_links or links
                    self.listing_entries[url]=entries
                elif hostname in BURC_HOSTS:
                    links.extend(burc_links(soup,url))
                elif hostname in INPA_HOSTS:
                    self.inpa_metadata[url]=inpa_metadata(soup,include_other_regions=True)
                elif hostname=='web.unisa.it' and urlsplit(url).path==UNISA_TEACHING:
                    self.unisa_entries[url]=unisa_teaching_page(soup,url)
                content=soup.select_one('.dettaglio_atto_testo pre') if hostname==GOV_HOST else None
                if content is None:
                    content=soup.select_one('article, main, [role=main], #content, .entry-content')
                if content:
                    for el in content.select('nav,header,footer,aside,.related-posts,.related,.sidebar,.menu,.widget,.breadcrumbs'): el.decompose()
                if content and content.select_one('h1') and title_route(content.select_one('h1').get_text(' ',strip=True)):
                    hosted={}
                    for anchor in content.select('a[href]'):
                        target=canonical(url,anchor['href'])
                        if (target and urlsplit(target).hostname==urlsplit(url).hostname
                                and public_attachment(target)
                                and (attachment_names_principal(anchor.get_text(' ',strip=True))
                                     or attachment_names_principal(urlsplit(target).path.rsplit('/',1)[-1]))):
                            hosted[target]=None
                    if len(hosted)==1:
                        self.notice_page_primary[url]=next(iter(hosted))
                resolution_base=document_base(soup,url,canonical)
                self.discovery_bases[url]=resolution_base!=url
                self.discovery_links[url]=scoped_links(content,url,canonical,resolution_base=resolution_base)
                self.content_link_count[url]=len(content.select('a[href]')) if content else len(links)
                text=clean(content.get_text(' ',strip=True)) if content else ''
                obj=('html',text,links,url)
            self.cache[url]=obj; return obj
    def scan(self,src,previous=None,progress=None):
        previous=previous or {}
        archived_aliases={alias:row for row in previous.values()
                          if row.get('source_id')==src['id'] and row.get('status')=='scaduto'
                          for alias in row.get('alias_ids',[])}
        cancellation_acts=[]; cancellation_originals=[]
        errors=[]; notices=[]; amendments=[]; queue=[(url,0) for url in [src['url'],*src.get('alternate_start_urls',[])]]; visited=set(); detail=set(); docs=set(); pages=0
        failed=set(); observed=set(); documents_read=set(); metrics=Counter()
        checkpoint=None
        deferred={}
        adaptive_deferred={}
        adaptive_queue=[]
        profile=profile_for(src)
        semantic_reviews=[]
        today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
        def problem(stage,url,message):
            metrics[f'{stage}_errors']+=1
            errors.append({'stage':stage,'url':url,'error':message})
        def get(url,etag=None,stage='listing',expected_hash=None):
            if url in failed:
                return None
            try:
                request={}
                if etag:
                    request['etag']=etag
                if expected_hash:
                    request['expected_hash']=expected_hash
                result=self.get(url,**request)
            except Exception as e:
                failed.add(url)
                category='source_memory_retry_after' if isinstance(e,MemoryDeferred) else failure_category(e)
                self.discovery_failures[url]=category
                metrics['acquisition_'+category]+=1
                problem(stage,url,str(e)[:180])
                return None
            if result[0] in ('pdf','docx','zip','gazette_pdf'):
                documents_read.add(result[3])
            if stage=='detail' and result[0]!='unchanged':
                metrics['details_read']+=1
            if result[0]=='unchanged':
                metrics['reused']+=1
            return result
        def add(title,url,body,attachments,pay_parts,metadata=None,official_article=None,primary_url=None,amendment=None,academic=None,exploratory=False):
            metadata=metadata or {}
            primary=primary_document({'url':url,'documents':attachments,'primary_document_url':primary_url})
            cached=self.cache.get(primary) if primary else None
            resolved=cached[3] if cached else primary
            scope=position_scope(resolved,self.document_layout[resolved],src.get('municipality')) if resolved in self.document_layout and not academic else None
            listing=self.cache.get(url)
            authority={url,resolved,official_article,listing[3] if listing else None}
            checked={'url':url,'documents':attachments}
            if primary_url:
                checked['primary_document_url']=primary_url
            parts=list(pay_parts)
            for original, result in ((url,listing),(primary,cached)):
                if result and result[3]!=original:
                    parts.extend((original,text) for part_url,text in pay_parts if part_url==result[3])
            ident=notice_id(src['id'],url)
            if scope is None and previous.get(ident,{}).get('deadline_conflicts'):
                checked['deadline_conflicts']=previous[ident]['deadline_conflicts']
            verify(checked,parts,official_article=official_article)
            trusted_body=' '.join(text for source,text in pay_parts if source in authority)
            classification_body=trusted_body if exploratory or needs_recruitment_proof(title) else body
            intent=recruitment_signal(title,trusted_body or classification_body)
            if (needs_recruitment_proof(title) or hit(SERVICE_COMMUNICATION,trusted_body)) and not intent and not academic and scope is None:
                metrics['discarded']+=1
                return
            decision=classify_detail(title,classification_body) if scope is None else None
            if scope is not None and scope[0] and not rejected(title) and hit(RECRUIT,title):
                decision=('alta','Psicologia','Profilo o requisito individuato nella sezione del singolo incarico')
            if academic and not rejected(title):
                decision=('da verificare','Insegnamento','Insegnamento affine alla psicologia indicato nel portale di ateneo')
            if not decision:
                linked_change=ANNOUNCEMENT.search(title[:100])
                if (self.semantic and src.get('semantic_pilot') and scope is None and not linked_change
                        and semantic_review_current(checked,today)
                        and metrics['semantic_read']<6 and review_allowed(title,classification_body)):
                    for source in dict.fromkeys(filter(None,(resolved,official_article,url,listing[3] if listing else None))):
                        passage=next((text for part_url,text in pay_parts if part_url==source and text),None)
                        if not passage or (deadline(passage)[0] or '9999')<today:
                            continue
                        result=self.semantic.assess(title,passage)
                        if not result:
                            continue
                        metrics['semantic_read']+=1
                        if result['margin']>=REVIEW_MARGIN:
                            semantic_reviews.append({'id':notice_id(src['id'],url),'url':url,'title':title[:400],
                                                     'entity':metadata.get('name',src['name']),'province':metadata.get('province',src['province']),
                                                     'sector':src['sector'],'source_id':src['id'],'source':source,
                                                     **{key:checked[key] for key in ('deadline','deadline_document_read','deadline_conflicts') if checked.get(key)},
                                                     **result})
                        break
                metrics['discarded']+=1
                return
            rating,category,evidence=decision
            d,e=deadline(body)
            fingerprint=self.pdf_hashes.get(resolved)
            row={'id':ident,'title':title[:400],'entity':metadata.get('name',src['name']),'province':metadata.get('province',src['province']),'sector':src['sector'],'url':url,'documents':attachments,'relevance':rating,'category':category,'match_reason':evidence,'filter_version':FILTER_VERSION,'primary_hashes':[fingerprint] if fingerprint else [],'hourly_rates':collect_hourly(pay_parts),'compensation_checked':bool(pay_parts),'notice_details':extract_details(pay_parts,e),'deadline':d,'deadline_evidence':e,'source_id':src['id'],'positions_version':1}
            if intent:
                row['recruitment_evidence']=intent
            if primary_url:
                row['primary_document_url']=primary_url
            if amendment:
                row['amendment']=amendment
            if url in self.document_etags:
                row['document_etag']=self.document_etags[url]
            row.update(checked)
            trusted={url,primary,official_article}
            evidence_parts=[(part_url,text) for part_url,text in parts if part_url in trusted]
            fields=extract_evidence(evidence_parts,src.get('municipality'))
            if academic:
                fields['academic_subject']={'value':academic['subject'],'evidence':academic['subject'],'source':academic['source']}
            if fields:
                row['document_evidence']=fields
            row['notice_details']=extract_details(pay_parts,row.get('deadline_evidence'))
            if self.smart_validator:
                row['smart_validator_version']=SMART_VALIDATOR_VERSION
            if scope is not None:
                apply_position_scope(row,scope)
            elif self.smart_validator and not academic:
                groups=self.pdf_alternatives.get(fingerprint,[]) if fingerprint else []
                reports=self.pdf_quality.get(fingerprint,[]) if fingerprint else []
                # Only a single unambiguous principal PDF; do not merge archive members.
                views=groups[0] if len(groups)==1 and len(reports)==1 else []
                quality=reports[0] if len(groups)==1 and len(reports)==1 else None
                smart_validate(row,evidence_parts,original=resolved,views=views,report=quality)
            old=previous.get(ident) or archived_aliases.get(ident,{})
            if (row.get('deadline_document_read') is False and not row.get('deadline') and not row.get('deadline_conflicts')
                    and not amendment and not old.get('replaced_by') and not old.get('deadline_conflicts')
                    and old.get('validity_version')==2
                    and old.get('deadline') and old['deadline']<today and old.get('deadline_source')
                    and old.get('deadline_evidence')):
                for field in ('deadline','deadline_source','deadline_evidence','deadline_review'):
                    if field in old:
                        row[field]=old[field]
                row['notice_details']['deadline_time']=old.get('notice_details',{}).get('deadline_time')
            if not row.get('deadline_source'):
                metrics['missing_deadline']+=1
            if self.smart_validator and src['sector']=='Scuole' and resolved and fingerprint:
                reports=self.pdf_quality.get(fingerprint,[])
                passage=next((body for part_url,body in pay_parts if part_url==resolved),None)
                if passage and len(reports)==1 and not reports[0].get('flags'):
                    identity=protocol_identity(passage)
                    if identity:
                        row['smart_protocol_identity']=list(identity)
                        cancellation_originals.append((url,passage))
            notices.append(row)
        def previous_pdf(title, link):
            if not src.get('revalidate_pdf'):
                return None
            row=previous.get(notice_id(src['id'],link),{})
            hashes=row.get('primary_hashes',[])
            if (row.get('source_id')==src['id'] and row.get('url')==link
                    and row.get('title')==title[:400] and primary_document(row)==link
                    and set(row.get('documents',[]))=={link}
                    and row.get('validity_version')==2 and row.get('filter_version')==FILTER_VERSION
                    and row.get('positions_version')==1 and not row.get('replaced_by')
                    and (not self.smart_validator or row.get('smart_validator_version')==SMART_VALIDATOR_VERSION)
                    and not row.get('smart_validation',{}).get('deadline_review_required')
                    and not row.get('deadline_conflicts') and row.get('deadline')
                    and row['deadline']>=today and row.get('deadline_evidence') and row.get('deadline_source')==link
                    and len(hashes)==1 and re.fullmatch(r'[0-9a-f]{64}',hashes[0])):
                return hashes[0]
            return None

        def scan_candidate(title,link,actual,metadata,update,is_gazzetta,is_specialty,exploratory=False):
            prior=previous.get(notice_id(src['id'],link),{})
            if self.source_memory and (not self.smart_validator or prior.get('smart_validator_version')==SMART_VALIDATOR_VERSION) and self.source_memory.reusable(src,title,link,prior,today,FILTER_VERSION,update=update,exploratory=exploratory):
                # The listing was read today; the archived original is not claimed re-read.
                if self.count<self.max_requests and self.allowed(link):
                    detail.add(link)
                    metrics['source_memory_reused']+=1
                    notices.append({**prior,'_source_memory_reused':True})
                    return
            validator=prior.get('document_etag')
            if (not strong_etag(validator) or prior.get('source_id')!=src['id']
                    or prior.get('url')!=link or prior.get('title')!=title[:400]
                    or set(prior.get('documents',[]))!={link}
                    or not prior.get('compensation_checked') or prior.get('filter_version')!=FILTER_VERSION
                    or prior.get('positions_version')!=1
                    or (self.smart_validator and prior.get('smart_validator_version')!=SMART_VALIDATOR_VERSION)
                    or prior.get('smart_validation',{}).get('deadline_review_required')):
                validator=None
            if self.extended_ocr_url is None and is_specialty(title,link):
                self.extended_ocr_url=link
            fingerprint=previous_pdf(title,link) if not update else None
            detail.add(link); o=get(link,None if fingerprint else validator,stage='detail',expected_hash=fingerprint)
            text=''; attachments=[]; pay_parts=[]; official_article=None
            transient_memory_errors={'source_memory_retry_after','http_429','http_503'}
            if not o and self.source_memory and self.discovery_failures.get(link) in transient_memory_errors:
                # Do not replace previous evidence on the first temporary refusal
                # or while an explicit server-requested waiting period is active.
                metrics['source_memory_temporary_detail']+=1
                return
            if o and o[0]=='unchanged':
                if self.extended_ocr_url==link:
                    self.extended_ocr_url=None
                if fingerprint:
                    metrics['reverified_pdf']+=1
                notices.append(dict(prior))
                return
            if o:
                typ,text,sub,final=o
                if typ in ('pdf','docx','zip'):
                    attachments=[link]
                    if typ in ('pdf','docx'):
                        pay_parts.append((final,text))
                else:
                    # Only use a document page, never the listing itself as evidence.
                    if final in visited or self.content_link_count.get(final,len(sub))>140:
                        text=''
                    if text:
                        pay_parts.append((final,text))
                    for at,al in sub:
                        if is_gazzetta and at=='Testo ufficiale Gazzetta':
                            official=get(al,stage='document')
                            if official and official[1]:
                                text+=' '+official[1]
                                official_article=official[3]
                                pay_parts.append((official_article,official[1]))
            row_primary,row_files=self.institutional_attachments.get(actual,{}).get(link,(None,[]))
            embedded=[*self.school_attachments.get(actual,{}).get(link,[]),*row_files]
            linked=[(at,al) for at,al in sub if public_attachment(al) or looks_like_attachment(at) or
                    (hit(r'\b(?:bando|avviso|allegato|documento)\b',at) and hit(r'pdf|download|allegat',al))] if o and typ=='html' else []
            if src['id']=='sele-inclusione' and o and typ=='html':
                # Follow the public notice page linked by the issuing authority.
                board=next((target for _, target in sub if urlsplit(target).hostname=='seleinclusione.soluzionipa.it'
                            and urlsplit(target).path=='/openweb/pratiche/bando_trasparenza.php'),None)
                if board:
                    listing=get(board,stage='document')
                    if listing and listing[0]=='html':
                        linked.extend((label,target) for label,target in listing[2]
                                      if urlsplit(target).hostname=='seleinclusione.soluzionipa.it'
                                      and urlsplit(target).path=='/openweb/portal/doc.php'
                                      and hit(r'\bbando\b',label) and not hit(r'domanda|determina',label))
            attachments_to_read=list(dict.fromkeys([*embedded,*(url for _,url in linked)]))
            if exploratory:
                labelled={target for label,target in linked if attachment_names_principal(label)}
                if row_primary:
                    labelled.add(row_primary)
                attachments_to_read=sorted(attachments_to_read,key=lambda target: target not in labelled)[:2]
            def reserve_document(al):
                if al==link or (al not in docs and len(docs)>=16):
                    return False
                docs.add(al)
                return True
            if o and typ=='html' and final not in visited and self.content_link_count.get(final,len(sub))<=140 and not exploratory:
                recovered,extra=self.discover_attachments(final,attachments_to_read,
                    lambda target:get(target,stage='document'),available=reserve_document)
                metrics['smart_discovery_attempts']+=extra
            else:
                recovered=[]
                for al in attachments_to_read:
                    if reserve_document(al):
                        doc=get(al,stage='document')
                        if doc and doc[0] in ('pdf','docx','zip'):
                            recovered.append((al,doc))
            for al,doc in recovered:
                if al not in attachments:
                    attachments.append(al)
                    text+=' '+doc[1]
                    if doc[0] in ('pdf','docx'):
                        pay_parts.append((doc[3],doc[1]))
            metrics['smart_discovery_recovered']+=sum(al not in attachments_to_read for al,_ in recovered)
            previous_primary=primary_document(prior) if prior else None
            if (self.source_memory and not update and prior.get('deadline_document_read') is True
                    and previous_primary and self.discovery_failures.get(previous_primary) in transient_memory_errors
                    and previous_primary not in attachments):
                # Keep the older evidence without marking the notice as newly read.
                metrics['source_memory_temporary_document']+=1
                return
            if self.smart_validator and src['sector']=='Scuole' and CANCEL_ACT_TITLE.search(title[:150]):
                for target,passage in pay_parts:
                    fingerprint=self.pdf_hashes.get(target)
                    reports=self.pdf_quality.get(fingerprint,[]) if fingerprint else []
                    if len(reports)==1 and not reports[0].get('flags') and cancellation_fact(title,target,passage):
                        cancellation_acts.append((title,target,passage))
                # Never turn a cancellation into a new recruitment.
                return
            change=None
            amended=(validate_amendment if self.smart_validator else linked_amendment)(title,link,sub,text) if update and o and typ=='html' else None
            if amended and (not self.smart_validator or src['sector']!='Scuole' or amended['type'] not in ('revoca','annullamento')):
                amendments.append(amended)
            if self.smart_validator and o and typ=='html' and final not in visited:
                change=co_published_amendment(title,final,sub,pay_parts)
                if change and change['identity_verified'] and change['type'] in ('revoca','annullamento'):
                    # Apply only to the uniquely linked original, not unrelated rows.
                    amendments.append({**change,'url':change['source']})
                    # Do not mark the listing/detail URL until the principal is identified.
            named=self.principal_links.get(final,set()).intersection(attachments) if o else set()
            if row_primary in attachments:
                named.add(row_primary)
            if o and typ=='html' and not exploratory and not named:
                # A nested original becomes primary only when exactly one PDF/DOCX
                # was retrieved and its filename explicitly identifies a notice.
                recovered_named={al for al,doc in recovered if doc[0] in ('pdf','docx') and
                                 attachment_names_principal(urlsplit(doc[3]).path.rsplit('/',1)[-1])}
                if len(recovered_named)==1:
                    named.update(recovered_named)
            if exploratory:
                named.update(target for label,target in linked
                             if target in attachments and attachment_names_principal(label))
            if src['id']=='sele-inclusione':
                named.update(target for label,target in linked if target in attachments and hit(r'\bbando\b',label)
                             and not hit(r'domanda|determina',label))
            primary_url=link if o and typ in ('pdf','docx') else next(iter(named)) if len(named)==1 else None
            if o and typ=='html' and text:
                linked_notice=self.notice_page_primary.get(final)
                if linked_notice and (not primary_url or primary_url==linked_notice):
                    primary_url=linked_notice
                    if linked_notice not in attachments:
                        attachments.append(linked_notice)
            if change and change['identity_verified'] and change['type'] in ('revoca','annullamento') and primary_url==change['original']:
                amendments.append({**change,'original':link,'url':change['source']})
            if exploratory and thematic_attachment_candidate(title):
                # Do not combine a tutor-only call, a communication and the
                # actual professional notice into a single eligibility decision.
                labels={target:label for label,target in linked}
                resolved_attachments={self.cache[target][3] if self.cache.get(target) else target:target
                                      for target in attachments}
                for target, passage in pay_parts:
                    attachment=resolved_attachments.get(target)
                    if target==link or not attachment or not attachment_recruitment(title,passage):
                        continue
                    from urllib.parse import unquote
                    filename=unquote(urlsplit(attachment).path.rstrip('/').rsplit('/',1)[-1]).replace('_',' ').replace('-',' ')
                    label=next((label for label in (labels.get(attachment,''),filename)
                                if classify_detail(label,passage)),None)
                    if label:
                        add(label,attachment,passage,[attachment],[(target,passage)],metadata,primary_url=attachment)
                return
            add(title,link,text,attachments,pay_parts,metadata,official_article,primary_url,amended,exploratory=exploratory)
        specialty=r'avviso (?:di )?pubblicazione incarichi specialistica ambulatoriale'
        def is_specialty(title,link):
            return src['id']=='asl-salerno' and urlsplit(link).hostname=='www.aslsalerno.it' and hit(specialty,title)
        is_gazzetta=src['id']=='gazzetta'
        is_burc=src.get('source_type')=='burc_issues' or src['id']=='burc'
        is_inpa=src.get('source_type')=='inpa_sitemap' or src['id']=='inpa'
        if is_inpa:
            queue=[(INPA_SITEMAP,0)]
        page_limit=10 if is_gazzetta else 7
        detail_limit=24 if is_gazzetta else 18
        reads_official_listing=False
        while (queue or adaptive_queue) and pages<page_limit and self.count<self.max_requests:
            if queue:
                url,depth=queue.pop(0)
            else:
                url,depth=adaptive_queue.pop(0)
                metrics['adaptive_navigation_attempts']+=1
            if url in visited: continue
            visited.add(url)
            issue=is_burc and checkpoint is not None and depth==1
            obj=get(url,stage='document' if issue else 'listing')
            if issue and (not obj or obj[0]!='gazette_pdf'):
                record_read(checkpoint,url,'',False)
                if obj:
                    problem('document',url,'Fascicolo BURC senza PDF riconoscibile')
                continue
            if not obj: continue
            pages+=1; kind,body,links,actual=obj
            observed.update(links if kind=='inpa_sitemap' else (target for _,target in links))
            if src.get('source_type')=='unisa_teaching' and actual in self.unisa_entries:
                reads_official_listing=True
                for link,entry in self.unisa_entries[actual].items():
                    close=f"Scadenza presentazione domande: {entry['closing']}"
                    closing_date,_=deadline(close)
                    if not closing_date or closing_date<today:
                        continue
                    if len(detail)>=detail_limit:
                        errors.append({'url':actual,'error':'Raggiunto il limite per gli insegnamenti affini'})
                        break
                    if link in detail:
                        continue
                    detail.add(link)
                    parts=[(actual,close)]
                    primary=None
                    for attachment in entry['documents']:
                        if not self.allowed(attachment):
                            problem('document',attachment,'Allegato escluso da robots.txt')
                            continue
                        docs.add(attachment)
                        document=get(attachment,stage='document')
                        if document and document[0]=='pdf':
                            parts.append((attachment,document[1]))
                            primary=attachment
                    title=f"{entry['subject']} – Incarico di insegnamento"
                    add(title,link,' '.join(part for _,part in parts),entry['documents'],parts,
                        official_article=actual,primary_url=primary,academic=entry)
                continue
            if kind=='inpa_sitemap':
                reads_official_listing=True
                active=[]
                for url in links:
                    saved=previous.get(notice_id(src['id'],url),{})
                    if (saved.get('source_id')==src['id'] and saved.get('url')==url
                            and (saved.get('deadline') or '')>=today and not saved.get('portal_status')):
                        active.append(url)
                refresh_limit=max(0,min(6,src.get('active_recheck_limit',0)))
                priority=sorted(active,key=lambda url: previous[notice_id(src['id'],url)]['deadline'])[:refresh_limit]
                batch,checkpoint,pending=pending_entries(links,progress or {},INPA_DETAIL_LIMIT,priority=priority)
                metrics['reused']+=len(links)-pending
                for link in batch:
                    if self.count>=self.max_requests:
                        break
                    if link in priority:
                        metrics['active_rechecked']+=1
                    needs_read=link not in checkpoint or bool(checkpoint[link]['failures'])
                    detail.add(link)
                    item=get(link,stage='detail')
                    metadata=self.inpa_metadata.get(item[3]) if item else None
                    record_read(checkpoint,link,links[link],metadata is not None)
                    if not metadata:
                        pending+=int(not needs_read)
                        if item:
                            problem('detail',link,'Scheda inPA senza area geografica riconoscibile')
                        continue
                    pending-=int(needs_read)
                    _, passage, _, final=item
                    if not metadata['campania']:
                        metrics['discarded']+=1
                        continue
                    if metadata['closed']:
                        old=previous.get(notice_id(src['id'],link))
                        if old and metadata.get('portal_status'):
                            notices.append({**old,'portal_status':metadata['portal_status']})
                            metrics['portal_closed']+=1
                        else:
                            metrics['discarded']+=1
                        continue
                    # Cite the labelled official field, never the sitemap timestamp.
                    closing=metadata['closing']
                    evidence=f'Data chiusura candidature: {closing}' if closing else ''
                    pay_parts=[(final,passage)] if passage else []
                    if evidence:
                        pay_parts.append((final,evidence))
                    add(metadata['title'],link,passage,[],pay_parts,metadata)
                metrics['pending']=pending
                continue
            if kind=='gazette_pdf':
                if len(body)>MAX_BURC_PAGES+1:
                    problem('document',actual,'Fascicolo BURC letto fino a pagina 1000')
                if issue:
                    record_read(checkpoint,url,'',True)
                    metrics['pending']-=1
                docs.add(actual)
                for number,title,passage,context in burc_notices(body):
                    permalink=f'{actual}#page={number}'
                    province=PROVINCES.search(context)
                    metadata={'province':province[1].title()} if province else {}
                    detail.add(permalink)
                    metrics['details_read']+=1
                    add(title,permalink,passage,[],[(permalink,passage)],metadata)
                continue
            if kind in ('pdf','docx','zip'): continue
            entries=self.listing_entries.get(actual,{})
            public_board=portal_kind(actual)
            if public_board and not self.school_attachments.get(actual) and not any(
                    title_route(title)=='regular' for title,_ in links):
                try:
                    rendered, attachments=self.browser_listing(actual)
                    links=list(dict.fromkeys([*rendered,*links]))
                    if attachments:
                        self.school_attachments.setdefault(actual,{}).update(attachments)
                    if not attachments and not any(title_route(title)=='regular' for title,_ in rendered):
                        problem('listing',actual,'Nessuna riga di pubblicazione leggibile nell’albo')
                except Exception as exc:
                    problem('listing',actual,f'Rendering pubblico: {str(exc)[:155]}')
            if is_gazzetta and urlsplit(actual).path=='/gazzetta/concorsi/caricaDettaglio':
                reads_official_listing=True
            if is_burc:
                issues=dict.fromkeys((link for title,link in links if title=='Fascicolo BURC'),'')
                if depth==0 and issues:
                    reads_official_listing=True
                    batch,checkpoint,pending=pending_entries(issues,progress or {},BURC_ISSUE_LIMIT)
                    metrics['reused']+=len(issues)-pending
                    metrics['pending']=pending
                    for issue in batch:
                        queue.append((issue,depth+1))
                    continue
            for title,link in sorted(links,key=lambda pair: (not bool(previous_pdf(*pair)),not is_specialty(*pair),not bool(portal_kind(pair[1])),not hit(DIRECT,pair[0]),not hit(INDIRECT,pair[0]))):
                if is_gazzetta and title=='Sommario Gazzetta':
                    queue.append((link,depth+1))
                    continue
                pagination=title=='Pagina successiva'
                # Existing paths always retain priority. New same-origin routes
                # are considered only after the legacy queue is exhausted.
                if self.adaptive and depth<3 and not (is_gazzetta or is_burc or is_inpa or public_board) and len(adaptive_queue)<8:
                    reason=navigation_reason(profile,title,actual,link)
                    if reason and link not in visited and not any(q==link for q,_ in queue+adaptive_queue):
                        adaptive_queue.append((link,depth+1))
                        metrics['adaptive_'+reason+'_queued']+=1
                school=src['sector']=='Scuole'
                same_site=urlsplit(actual).hostname==urlsplit(link).hostname
                school_archive=school and school_section(title,actual,link)
                if depth<3 and pagination and (public_board or (school and depth>0 and same_site)):
                    if link not in visited and len(queue)<24 and not any(queued==link for queued,_ in queue):
                        queue.append((link,depth+1))
                    continue
                if (not (is_gazzetta or is_burc or public_board) and depth<3 and len(title)<100
                        and len(queue)<24 and link not in visited and not any(queued==link for queued,_ in queue)
                        and (portal_kind(link) or school_archive or hit(PORTAL,title) or title=='Notizie recenti RSS'
                             or hit(r'^\s*(?:avvisi|notizie|circolari|novit[aà]|bandi|concorsi|versione navigabile|pagina successiva|successiva)\s*$',title))):
                    queue.append((link,depth+1))
                if is_gazzetta and link not in entries: continue
                if title.startswith('Albo pretorio ') and portal_kind(link): continue
                update=bool((ANNOUNCEMENT.search(title[:100]) or (self.smart_validator and school and CANCEL_ACT_TITLE.search(title[:150]))) and hit(NOTICE,title))
                if link in detail: continue
                route='regular' if update else title_route(title)
                if (route=='generic' and (src.get('semantic_pilot') or src.get('read_generic_notices'))) or (route is None and src['sector']=='Scuole' and thematic_attachment_candidate(title)):
                    same_host=urlsplit(link).hostname==urlsplit(actual).hostname
                    if same_host or link in self.institutional_attachments.get(actual,{}):
                        deferred.setdefault(link,(title,actual,entries.get(link)))
                elif self.adaptive and route=='generic' and same_site and contextual_candidate(profile,title):
                    # No change to title_route, rejection or document proof.
                    adaptive_deferred.setdefault(link,(title,actual,entries.get(link)))
                if route!='regular' or len(detail)>=detail_limit:
                    continue
                scan_candidate(title,link,actual,entries.get(link),update,is_gazzetta,is_specialty)
        ordered=sorted(deferred.items(),key=lambda item: (
            not hit(GENERIC_CONTEXT,item[1][0]), not bool(self.institutional_attachments.get(item[1][1],{}).get(item[0])),
        ))
        # Keep the original generic slots first; new contextual candidates
        # fill only unused slots, never expand the per-source generic budget.
        if self.adaptive:
            ordered.extend((link,info) for link,info in adaptive_deferred.items() if link not in deferred)
        for link,(title,listing,metadata) in ordered[:GENERIC_LIMIT]:
            if self.count>=self.max_requests:
                break
            if link in detail:
                continue
            metrics['generic_read']+=1
            if link in adaptive_deferred and link not in deferred:
                metrics['adaptive_generic_read']+=1
            before=len(notices)
            scan_candidate(title,link,listing,metadata,False,is_gazzetta,is_specialty,exploratory=True)
            if len(notices)>before:
                metrics['generic_matches']+=1
        if src['id']=='anac' and pages and not detail:
            errors.append({'url':src['url'],'error':'Catalogo BDNCP: pagina raggiungibile, risultati di gara non esposti in HTML'})
        if pages and not detail and not reads_official_listing and not errors:
            errors.append({'url':src['url'],'error':'Nessun avviso candidato: struttura o copertura da verificare'})
        if queue or adaptive_queue or (not (is_inpa or is_burc) and len(detail)>=detail_limit) or len(docs)>=16: errors.append({'url':src['url'],'error':'Raggiunto un limite di scansione; copertura non completa'})
        if self.smart_validator and src['sector']=='Scuole':
            verified_updates=match_verified_cancellations(cancellation_acts,cancellation_originals)
            amendments.extend(verified_updates)
            metrics['verified_cancellations']+=len(verified_updates)
        status='error' if pages==0 else 'partial' if errors or metrics['pending'] else 'ok'
        diagnostic={'id':src['id'],'name':src['name'],'url':src['url'],'status':status,'pages':pages,
                    'details':len(detail),'documents':len(docs),'matches':len(notices),'errors':errors[:20],
                    'navigation_profile':profile.name if self.adaptive else 'baseline',
                    'amendments':amendments,'acquisition':{'links':len(observed),'documents_read':len(documents_read),**metrics}}
        if self.source_memory:
            diagnostic['source_memory_checkpoint']=self.source_memory.checkpoint(profile.name,status)
        if checkpoint is not None:
            diagnostic['portal_checkpoint']=checkpoint
        if semantic_reviews:
            diagnostic['semantic_reviews']=semantic_reviews
        return notices,diagnostic

def main():
    p=argparse.ArgumentParser(); p.add_argument('--max-requests',type=int,default=180); p.add_argument('--sources',type=Path,default=ROOT/'sources.json'); p.add_argument('--out',type=Path,default=ROOT/'site/data.json'); a=p.parse_args()
    sources=json.loads(a.sources.read_text()); c=Crawler(a.max_requests); now=datetime.now(timezone.utc).isoformat(); old={}
    if a.out.exists(): old={r['id']:r for r in json.loads(a.out.read_text()).get('notices',[]) if retain_notice(r)}
    diagnostics=[]; found={}; today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    for src in sources:
        rows,diag=c.scan(src,old); diagnostics.append(diag); print(src['name'],diag['status'],len(rows),flush=True)
        for r in rows:
            previous=old.get(r['id'],{}); r['first_seen']=previous.get('first_seen',now); r['last_seen']=now; found[r['id']]=r
    for k,r in old.items():
        if k not in found: found[k]=r
    apply_amendments(found.values(),diagnostics)
    merged=deduplicate(found.values())
    apply_reviewed_deadlines(merged,today,ROOT/'deadline_reviews.json')
    for r in merged:
        set_status(r,today,now)
    data={'version':VERSION,'last_scan':now,'requests':c.count,'sources':diagnostics,'notices':sorted(merged,key=lambda x:x['last_seen'],reverse=True)[:1500]}
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n'); print('Richieste',c.count,'risultati',len(found))
if __name__=='__main__': main()
