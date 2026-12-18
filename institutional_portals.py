"""Public entries from national and regional institutional portals."""
from pathlib import Path
import re
import csv
import io
from datetime import date
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urljoin, urlsplit
from xml.etree import ElementTree

GOV_HOST = 'www.gazzettaufficiale.it'
BURC_HOST = 'burc.regione.campania.it'
BURC_HOSTS = (BURC_HOST, 'www.'+BURC_HOST)
INPA_HOSTS = ('inpa.gov.it', 'www.inpa.gov.it')
INPA_SITEMAP = 'https://www.inpa.gov.it/sitemap-bandi.xml'
INPA_DISCOVERY_FEED = 'https://ossian.cloud/concorsi/dati/concorsi-aperti.csv'
INPA_DETAIL_LIMIT = 48
BURC_ISSUE_LIMIT = 3
UNISA_TEACHING = '/home/bandi/concorsi-selezioni/incarichi-di-insegnamento/dipartimenti'
ACADEMIC_TOPIC = re.compile(r'\b(?:psicolog\w*|psicometr\w*|psicoterap\w*|ergonomia cognitiva|neuropsicolog\w*|psic\s*-\s*0[1-4]/[a-z])\b',re.I)
UNISA_CLOSING = re.compile(r'^\d{1,2}\s+[a-z]+\s+20\d{2}\s+alle ore [0-2]\d:[0-5]\d$',re.I)
PROVINCES = re.compile(r'\b(avellino|benevento|caserta|napoli|salerno)\b', re.I)
BURC_PDF_PATH = re.compile(r'/eBurcWeb/BurcPdfOutput/Burc_\d{4}(?:_\d{1,2}){4}\.pdf', re.I)
BURC_HEADING = re.compile(
    r'^(?:bando\s+(?:di\s+|pubblico)|avviso\s+(?:pubblico|di\s+selezione)|'
    r'concorso\s+pubblico|selezione\s+pubblica)\b', re.I
)
BURC_HEADER = re.compile(r'^n\.\s*\d+\s+del\s+\d+\s+\w+\s+\d{4}$', re.I)
BURC_END_TITLE = re.compile(
    r'^(?:il direttore|il dirigente|premess[oa]|vist[oi]|considerat[oa]|articolo|art\.|'
    r'rende noto|pubblica|indice|in esecuzione|con deliberazione|con determinazione)\b', re.I
)
MAX_BURC_BYTES = 56 * 1024 * 1024
MAX_BURC_PAGES = 1000


def text(node):
    return ' '.join(node.get_text(' ', strip=True).split())


def official_url(base, href, host):
    url = urljoin(base, href)
    parsed = urlsplit(url)
    return url if parsed.scheme == 'https' and parsed.netloc == host else ''


def unisa_teaching_page(soup,url):
    """Keep title, teaching subject, deadline and attachments within each panel."""
    entries={}
    for panel in soup.select('.panel.anchor'):
        heading=panel.select_one('.panel-heading a[href]')
        if not heading:
            continue
        target=official_url(url,heading['href'],'web.unisa.it')
        path=urlsplit(target)
        if path.path!=UNISA_TEACHING or not re.fullmatch(r'\d+',parse_qs(path.query).get('bando',[''])[0]):
            continue
        fields={}
        for row in panel.select(':scope > table > tr, :scope > table > tbody > tr'):
            cells=row.find_all('td',recursive=False)
            if len(cells)==3:
                fields[text(cells[1]).casefold()]=cells[2]
        subjects=fields.get('insegnamenti')
        closing=fields.get('scadenza')
        if subjects is None or closing is None:
            continue
        topics=[text(row) for row in subjects.select('tr')] or [text(subjects)]
        relevant=[topic for topic in topics if ACADEMIC_TOPIC.search(topic)]
        if not relevant:
            continue
        stamp=closing.select_one('strong')
        if stamp is None or not UNISA_CLOSING.fullmatch(text(stamp)):
            continue
        if re.search(r'\b(?:sospes\w*|revocat\w*|annullat\w*)\b',text(closing),re.I):
            continue
        # The site sets its base href to its own origin. Keep the public HTTPS origin.
        pdfs=[]
        for link in panel.select('a[href]'):
            if text(link).casefold() not in ('bando','pdf'):
                continue
            attachment=official_url('https://web.unisa.it/',link['href'],'web.unisa.it')
            if urlsplit(attachment).path.startswith('/uploads/rescue/'):
                pdfs.append(attachment)
        entries[target]={'title':text(heading),'subject':' / '.join(relevant),'closing':text(stamp),
                         'source':url,'documents':list(dict.fromkeys(pdfs))}
    return entries


def gazzetta_page(soup, url):
    """Return issue links or Campania notices with their issuing authority."""
    path = urlsplit(url).path
    links = []
    entries = {}
    if path == '/30giorni/concorsi':
        for node in reversed(soup.select('a.elenco_ugazzette[href]')):
            target = official_url(url, node['href'], GOV_HOST)
            if target and urlsplit(target).path == '/gazzetta/concorsi/caricaDettaglio':
                links.append(('Sommario Gazzetta', target))
    elif path == '/gazzetta/concorsi/caricaDettaglio':
        issuer = ''
        for node in soup.select('#elenco_hp .rubrica, #elenco_hp .emettitore, #elenco_hp .risultato'):
            if 'rubrica' in node['class']:
                issuer = ''
            elif 'emettitore' in node['class']:
                issuer = text(node)
            elif issuer:
                province = PROVINCES.search(issuer)
                if not province and not re.search(r'\b(campania|sannio|vanvitelli)\b', issuer, re.I):
                    continue
                anchors = node.find_all('a', href=True, recursive=False)
                if len(anchors) < 2:
                    continue
                target = official_url(url, anchors[-1]['href'], GOV_HOST)
                if not target or not urlsplit(target).path.startswith('/atto/concorsi/caricaDettaglioAtto/'):
                    continue
                heading = anchors[0].select_one('.data')
                label = str(next(heading.stripped_strings, '')) if heading else ''
                notice = ' '.join(' '.join(anchors[-1].find_all(string=True, recursive=False)).split())
                if label and notice:
                    links.append((f'{label} – {notice}', target))
                    entries[target] = {'name': issuer, 'province': province[1].title() if province else 'Campania'}
    elif path.startswith('/atto/concorsi/caricaDettaglioAtto/'):
        frame = soup.select_one('iframe#mainFrame[src]')
        target = official_url(url, frame['src'], GOV_HOST) if frame else ''
        if target and urlsplit(target).path.startswith('/atto/concorsi/caricaArticoloDefault/'):
            links.append(('Testo ufficiale Gazzetta', target))
    return links, entries


def inpa_sitemap_entries(content):
    """Use only the URLs explicitly advertised in inPA's public sitemap."""
    namespace = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    root = ElementTree.fromstring(content)
    if root.tag != namespace+'urlset':
        raise ValueError('Sitemap inPA non riconosciuta')
    links = {}
    for entry in root.findall(namespace+'url'):
        target = (entry.findtext(namespace+'loc') or '').strip()
        parsed = urlsplit(target)
        if (parsed.scheme != 'https' or parsed.netloc not in INPA_HOSTS
                or parsed.path != '/bandi-e-avvisi/dettaglio-bando-avviso/'):
            continue
        identifiers = parse_qs(parsed.query).get('concorso_id', [])
        if len(identifiers) == 1 and re.fullmatch(r'[a-zA-Z0-9]{16,64}', identifiers[0]):
            target = f'https://www.inpa.gov.it{parsed.path}?concorso_id={identifiers[0]}'
            stamp = (entry.findtext(namespace+'lastmod') or '').strip()[:40]
            links[target] = max(stamp, links.get(target, ''))
    # This date is a crawl checkpoint and never a publication date.
    return dict(sorted(links.items(), key=lambda item: item[1], reverse=True))


def inpa_discovery_entries(content, today):
    """CC BY 3.0 public CSV: regional leads only, never catalogue evidence."""
    records=csv.DictReader(io.StringIO(content.decode('utf-8-sig')))
    required={'id','titolo','regioni','scadenza','aggiornato_inpa','url_inpa'}
    if not required.issubset(records.fieldnames or []):
        raise ValueError('Schema del feed inPA non riconosciuto')
    leads={}
    for i,row in enumerate(records):
        if i>=10000:raise ValueError('Feed inPA oltre il limite di righe')
        if 'campania' not in {v.strip().casefold() for v in (row['regioni'] or '').split('|')}:continue
        identifier=row['id'] or ''
        target=row['url_inpa'] or ''
        p=urlsplit(target)
        if (p.scheme!='https' or p.netloc not in INPA_HOSTS or p.path!='/bandi-e-avvisi/dettaglio-bando-avviso/'
                or parse_qs(p.query).get('concorso_id')!=[identifier] or not re.fullmatch(r'[a-zA-Z0-9]{16,64}',identifier)):
            continue
        closing=(row['scadenza'] or '')[:10]
        try:
            if date.fromisoformat(closing)<date.fromisoformat(today):continue
        except ValueError:continue
        url=f'https://www.inpa.gov.it{p.path}?concorso_id={identifier}'
        revision=(row['aggiornato_inpa'] or '')[:40]
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}(?:T[0-9:+.Z-]+)?',revision):revision=''
        leads[url]={'title':(row['titolo'] or '')[:400],'closing':closing,'revision':revision,
                    'entity':(row.get('ente') or '')[:300],'professions':(row.get('professioni') or '')[:200]}
    return leads


def pending_entries(entries, saved, limit, priority=(), *, fair=False):
    """Prioritize unseen or changed records and reserve a share for failed reads."""
    checkpoint = {url: row for url, row in saved.items()
                  if url in entries and row['revision'] == entries[url]}
    fresh = [url for url in entries if url not in checkpoint]
    retry = sorted((url for url, row in checkpoint.items() if row['failures']),
                   key=lambda url: checkpoint[url]['failures'])
    first = list(dict.fromkeys(url for url in priority if url in entries))[:limit]
    fresh = [url for url in fresh if url not in first]
    next_retry = [url for url in retry if url not in first]
    remaining = limit-len(first)
    reserve = min(len(next_retry), max(1, remaining//4), remaining)
    fresh_slots = remaining-reserve
    # Reserve one third of the fresh slots for the oldest still unseen entries.
    # A constant influx of new national notices can otherwise starve the backlog.
    oldest = min(len(fresh), fresh_slots // 3) if fair else 0
    chosen = fresh[:fresh_slots-oldest]
    if oldest:
        chosen += [url for url in reversed(fresh) if url not in chosen][:oldest]
    batch = first + chosen + next_retry[:max(reserve, remaining-len(chosen))]
    pending = sum(url not in checkpoint or bool(checkpoint[url]['failures']) for url in entries)
    return batch, checkpoint, pending


def record_read(checkpoint, url, revision, successful):
    count = checkpoint.get(url, {}).get('failures', 0)
    checkpoint[url] = {'revision': revision, 'failures': 0 if successful else count+1}


def inpa_metadata(soup, *, include_other_regions=False):
    article = soup.select_one('article')
    heading = article.select_one('h1') if article else None
    if not heading:
        return None
    labels = {}
    issuer_link = ''
    for label in article.select('.concorso-label'):
        value = label.find_next_sibling(class_='concorso-content')
        if value:
            key=text(label).lower().rstrip(':')
            labels[key] = text(value)
            if key=='link al sito della pa':
                anchor=value.select_one('a[href]')
                issuer_link=anchor['href'].strip() if anchor else text(value)
    status = article.select_one('.concorso-status')
    state = re.fullmatch(r'(chius[oa]|sospes[oa]|revocat[oa]|annullat[oa])',text(status),re.I) if status else None
    portal_status = state[0].lower()[:-1]+'o' if state else None
    area = labels.get('area geografica', '')
    if not area:
        return None
    provinces = {p.title() for p in PROVINCES.findall(area)}
    campania = bool(provinces or re.search(r'\bcampania\b', area, re.I))
    if not campania and not include_other_regions:
        return None
    province = next(iter(provinces)) if len(provinces) == 1 and ',' not in area else 'Campania'
    return {
        'title': text(heading), 'province': province, 'name': labels.get('ente di riferimento', '')[:300] or 'inPA',
        'campania': campania,
        'closing': labels.get('data chiusura candidature', ''),
        'closed':bool(portal_status),
        'portal_status':portal_status,
        'open':bool(status and text(status).casefold()=='aperto'),
        'issuer_url':issuer_link,
    }


def inpa_principal_candidates(links):
    """Only labelled official attachments, no guessed endpoints or application forms."""
    ranked = {}
    for label, url in links:
        p = urlsplit(url)
        if p.scheme != 'https' or p.hostname not in (*INPA_HOSTS, 'portale.inpa.gov.it') or p.username or p.password:
            continue
        if not (re.search(r'\.pdf(?:\b|$)', label, re.I) or p.path.lower().endswith('.pdf')):
            continue
        if not (p.path.lower().endswith('.pdf') or re.fullmatch(r'/api/media/[0-9a-f-]{36}', p.path, re.I)):
            continue
        if re.search(r'determina|delibera|domanda|fac.?simile|modulo|graduatoria|convocazione|esito|rettifica|proroga|revoca|informativa|commissione', label, re.I):
            continue
        if re.search(r'\b(?:bando|avviso|concorso|selezione)\b', label, re.I):
            ranked[url] = 0 if re.search(r'\b(?:bando|avviso)\b', label, re.I) else 1
    if not ranked:
        return []
    best = min(ranked.values())
    return [url for url, rank in ranked.items() if rank == best]


def burc_pdf(url):
    parsed = urlsplit(url)
    return parsed.hostname in BURC_HOSTS and bool(BURC_PDF_PATH.fullmatch(parsed.path))


def burc_links(soup, url):
    for anchor in soup.select('a[href]'):
        target = urljoin(url, anchor['href'].split(';jsessionid=', 1)[0])
        parsed = urlsplit(target)
        if parsed.scheme == 'https' and parsed.netloc in BURC_HOSTS and burc_pdf(target):
            yield 'Fascicolo BURC', f'{parsed.scheme}://{parsed.netloc}{parsed.path}'


def burc_pages(data):
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'burc.pdf'
        path.write_bytes(data)
        result = subprocess.run(
            ['pdftotext', '-f', '1', '-l', str(MAX_BURC_PAGES), '-layout', str(path), '-'],
            capture_output=True, check=True, timeout=30,
        )
    return result.stdout.decode('utf-8', 'replace').split('\f')


def burc_notices(pages):
    """Use a notice's opening page only, so dates never leak between unrelated acts."""
    for number, page in enumerate(pages, 1):
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        if not lines or not BURC_HEADER.fullmatch(lines[0]):
            continue
        for index, line in enumerate(lines[1:12], 1):
            if not BURC_HEADING.match(line):
                continue
            title = [line]
            for continuation in lines[index+1:index+5]:
                if BURC_END_TITLE.match(continuation) or BURC_HEADING.match(continuation):
                    break
                title.append(continuation)
                if continuation.endswith(('.', ':')):
                    break
            context = ' '.join(lines[1:index])
            yield number, ' '.join(title), ' '.join(lines[index:]), context
            break
