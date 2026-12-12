"""Public portal discovery and bounded local OCR. No paid services."""
import re, subprocess, tempfile, shutil, time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urljoin
from protego import Protego
from dedup import attachment_names_principal
from documents import looks_like_attachment

def portal_kind(url):
    p=urlsplit(url); host=(p.hostname or '').lower(); path=p.path.lower()
    if host=='nuvola.madisoft.it' and '/bacheca-digitale/bacheca/' in path: return 'nuvola'
    if host=='web.spaggiari.eu' and (re.search(r'/sdg2/(?:alboonline|trasparenza)(?:/|$)',path) or
            re.search(r'/(?:albo_pretorio|trasparenza)\.php$',path)): return 'spaggiari'
    if host=='portaleargo.it' or host.endswith('.portaleargo.it'):
        if 'amministrazionetrasparente' in path or host=='gecodoc.portaleargo.it': return 'gecodoc'
        if '/albopretorio/online' in path or '/albopretoriopf3/frontend/' in path: return 'argo'
    if host=='archivium.biz' or host.endswith('.archivium.biz'): return 'gecodoc'
    if host.removeprefix('www.')=='trasparenza-pa.net' and path in ('','/','/index.php'):
        codes=parse_qs(p.query).get('codcli',[])
        if len(codes)==1 and re.fullmatch(r'[A-Z]{2}\d{4,8}',codes[0],re.I):
            return 'trasparenza_pa'
    return ''

def public_attachment(url):
    """Recognize documented public downloads whose URL may lack a suffix."""
    if looks_like_attachment(url):
        return True
    parsed = urlsplit(url)
    host = (parsed.hostname or '').removeprefix('www.')
    if re.fullmatch(r'/dsi-download/\d+/\d+/?', parsed.path):
        return True
    if host=='nuvola.madisoft.it' and re.fullmatch(
            r'/file/api/public-file-preview/[A-Z0-9]{10}/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/?',
            parsed.path,re.I):
        return True
    if host == 'trasparenza-pa.net' and parsed.path == '/action/download.php':
        return any(value.isdecimal() for value in parse_qs(parsed.query).get('file_id', []))
    return bool(host.startswith('gecodoc-argoweb.') and host.endswith('.portaleargo.it')
                and re.fullmatch(r'/AWP/[a-z0-9]+/[a-f0-9]+', parsed.path, re.I))


SCHOOL_SECTIONS = re.compile(
    r'(?:le )?(?:circolari(?: (?:e comunicazioni|per (?:alunni e famiglie|il personale)))?'
    r'|comunicati|(?:archivio|elenco) (?:delle )?circolari|notizie|avvisi(?: e news)?|novit[aà]|bandi|concorsi)',
    re.I,
)


def school_section(title, current, target):
    """Follow school-published section links without guessing paths or hosts."""
    return (urlsplit(current).hostname == urlsplit(target).hostname
            and bool(SCHOOL_SECTIONS.fullmatch(title)))



# Only explicit public categories on the same board/tenant. No invented
# endpoints, guessed customer codes, search submissions or authentication.
BOARD_SECTION = re.compile(
    r'(?:bandi(?: di concorso| e concorsi| e avvisi| di gara e contratti)?|concorsi(?: e selezioni)?|'
    r'avvisi(?: pubblici| di selezione| e bandi)?|selezioni(?: pubbliche)?|'
    r'consulenti e collaboratori|incarichi (?:e consulenze|professionali)|'
    r'titolari di incarichi di collaborazione o consulenza|'
    r'atti relativi alle singole procedure di affidamento di appalti pubblici|'
    r'atti e documenti di carattere generale relativi ai bandi di concorso)',re.I)
BOARD_SECTION_PREFIX='Sezione albo: '


def board_tenant(url):
    p=urlsplit(url)
    kind=portal_kind(url)
    if kind=='nuvola':
        match=re.match(r'/bacheca-digitale/bacheca/([A-Z0-9]{10})/(\d+)(?:/|$)',p.path,re.I)
        return (kind,match[1].upper(),match[2]) if match else None
    if kind=='trasparenza_pa':
        codes=parse_qs(p.query).get('codcli',[])
        return (kind,codes[0].upper()) if len(codes)==1 else None
    if kind=='spaggiari':
        match=re.match(r'/sdg2/(?:alboonline|trasparenza)/([A-Z0-9]{5,20})(?:/|$)',p.path,re.I)
        return (kind,match[1].upper()) if match else None
    if kind in ('argo','gecodoc'):
        pairs=[*parse_qs(p.query).items(),*parse_qs(p.fragment.partition('?')[2]).items()]
        codes=[v for k,values in pairs if k.casefold() in {'codcli','customercode','codice'} for v in values]
        if len(codes)==1 and re.fullmatch(r'[A-Z0-9]{3,20}',codes[0],re.I):
            return (kind,codes[0].upper())
    return None


def board_navigation(label,current,target):
    a,b=urlsplit(current),urlsplit(target)
    tenant=board_tenant(current)
    if (not tenant or tenant!=board_tenant(target) or a.scheme!=b.scheme or a.netloc!=b.netloc
            or a.scheme not in ('http','https') or b.username or b.password or current==target
            or public_attachment(target)):
        return None
    if BOARD_SECTION.fullmatch(label):
        return BOARD_SECTION_PREFIX+label
    if tenant[0]=='trasparenza_pa' and PAGINATION.fullmatch(label):
        old,new=parse_qs(a.query),parse_qs(b.query)
        if {k:v for k,v in old.items() if k!='contentsPage'}!={k:v for k,v in new.items() if k!='contentsPage'}:
            return None
        before=old.get('contentsPage',['1']); after=new.get('contentsPage',[])
        if len(before)==len(after)==1 and before[0].isdecimal() and after[0].isdecimal() and int(after[0])>int(before[0]):
            return 'Pagina successiva'
    return None


def public_links(soup,base):
    for tag in soup.select('a[href], iframe[src]'):
        href=tag.get('href') or tag.get('src')
        if not href: continue
        url=urljoin(base,href)
        kind=portal_kind(url)
        title=' '.join(tag.stripped_strings) or tag.get('title','') or tag.get('aria-label','')
        navigation=board_navigation(title,base,url) if kind else None
        if navigation:
            yield navigation,url
        elif kind and not public_attachment(url):
            yield 'Albo pretorio '+kind,url
        elif tag.name=='a':
            if not title and looks_like_attachment(tag.get('download','')):
                title=tag['download']
            if 'next' in tag.get('rel',[]) and urlsplit(url).hostname==urlsplit(base).hostname:
                yield 'Pagina successiva',url
            elif title:
                yield title,url
    # Public WordPress RSS, only when advertised by the site.
    for tag in soup.select('link[rel=alternate][href]'):
        if tag.get('type') in ('application/rss+xml','application/atom+xml'):
            url=urljoin(base,tag['href'])
            path=urlsplit(url).path.rstrip('/')
            if urlsplit(url).hostname==urlsplit(base).hostname and not path.endswith('/comments/feed'):
                yield 'Notizie recenti RSS',url

SCHOOL_ROW_TABLES = {
    'argo': 'table tbody tr, [role=row]',
    'spaggiari': 'table tbody tr, tr[data-id], [role=row]',
    'nuvola': 'table tbody tr, [role=row], .bacheca-item',
    'gecodoc': 'table tbody tr, [role=row], .pubblicazione',
    'trasparenza_pa': 'table tr, [role=row], .pubblicazione',
}
SUBJECT = re.compile(r'\b(?:oggetto|titolo|descrizione)\b',re.I)
PAGINATION = re.compile(r'^(?:pagina successiva|successiva|avanti|next|[›»])$',re.I)


def school_listing(soup, base):
    """Keep row titles associated with their published details and attachments."""
    kind=portal_kind(base)
    if not kind:
        return [],{}
    links=[]
    attachments={}
    host=urlsplit(base).hostname
    # Header search is invariant for all rows in the same immutable soup table.
    # Cache only the first matching column, not row contents or attachments.
    subject_columns={}
    for row in soup.select(SCHOOL_ROW_TABLES[kind]):
        title=''
        cells=row.find_all(['td','th'],recursive=False)
        table=row.find_parent('table')
        if table and cells:
            key=id(table)
            if key not in subject_columns:
                headers=table.select('thead tr:last-child th') or table.select('tr:first-child th')
                subject_columns[key]=next((i for i,head in enumerate(headers)
                    if SUBJECT.search(' '.join(head.stripped_strings))),None)
            index=subject_columns[key]
            if index is not None and index<len(cells):
                title=' '.join(cells[index].stripped_strings)
        if not title:
            label=row.select_one('[data-label="Oggetto"], [data-title="Oggetto"], .oggetto, .titolo')
            if label:
                title=' '.join(label.stripped_strings)
        if not title:
            continue
        detail_urls=[]
        files=[]
        for anchor in row.select('a[href]'):
            url=urljoin(base,anchor['href'])
            p=urlsplit(url)
            if p.scheme not in ('http','https') or not p.hostname or p.username or p.password:
                continue
            label=' '.join(anchor.stripped_strings) or anchor.get('aria-label','') or anchor.get('title','')
            if kind in ('nuvola','trasparenza_pa') and urlsplit(url).hostname!=host:
                # A board can link to other institutions. Do not mix their rows.
                continue
            if (public_attachment(url) or looks_like_attachment(label) or anchor.has_attr('download')
                    or re.search(r'\b(?:allegato|scarica|download)\b',label,re.I)):
                files.append(url)
            elif p.hostname==host and url!=base and not board_navigation(label,base,url) and not portal_kind(url):
                detail_urls.append(url)
            elif p.hostname==host and url!=base and kind not in ('nuvola','trasparenza_pa') and not board_navigation(label,base,url):
                detail_urls.append(url)
        if detail_urls or files:
            if kind in ('nuvola','trasparenza_pa'):
                # Prefer a unique explicit detail or a unique principal file.
                detail_urls=list(dict.fromkeys(detail_urls))
                files=list(dict.fromkeys(files))
                named=[url for url in files if attachment_names_principal(
                    urlsplit(url).path.rsplit('/',1)[-1]) or any(
                    urljoin(base,a['href'])==url and attachment_names_principal(
                        a.get_text(' ',strip=True) or a.get('title','') or a.get('aria-label',''))
                    for a in row.select('a[href]'))]
                primary=detail_urls[0] if len(detail_urls)==1 else named[0] if len(named)==1 else files[0] if len(files)==1 else None
                if not primary:
                    continue
            else:
                primary=(detail_urls or files)[0]
            links.append((title,primary))
            attachments[primary]=list(dict.fromkeys(files))
    for anchor in soup.select('a[rel=next][href], .pagination a[href], a.ui-paginator-next[href]'):
        url=urljoin(base,anchor['href'])
        p=urlsplit(url)
        label=anchor.get('aria-label') or anchor.get('title') or ' '.join(anchor.stripped_strings)
        if p.hostname==host and p.scheme in ('http','https') and url!=base and (
                'next' in anchor.get('rel',[]) or PAGINATION.fullmatch(label)):
            links.append(('Pagina successiva',url))
    return list(dict.fromkeys(links)),attachments



def institutional_listing(soup, base, valid_url):
    """Associate listing rows with their own notice and files using declared headers."""
    links, attachments = [], {}
    for table in soup.select('table'):
        headers = table.select('thead tr:last-child th') or table.select('tr:first-child th')
        subject = next((index for index, cell in enumerate(headers)
                        if SUBJECT.search(cell.get_text(' ', strip=True))), None)
        if subject is None:
            continue
        for row in table.select('tr'):
            cells = row.find_all('td', recursive=False)
            if subject >= len(cells):
                continue
            title = cells[subject].get_text(' ', strip=True)
            if not title:
                continue
            detail = None
            files = {}
            for anchor in row.select('a[href]'):
                target = valid_url(base, anchor['href'])
                if not target or target == base:
                    continue
                label = anchor.get('aria-label') or anchor.get('title') or anchor.get_text(' ', strip=True)
                if (public_attachment(target) or looks_like_attachment(label)
                        or anchor.has_attr('download')):
                    files.setdefault(target, label)
                elif detail is None and cells[subject] in anchor.parents and urlsplit(target).hostname == urlsplit(base).hostname:
                    detail = target
            if files:
                named = [target for target, label in files.items()
                         if attachment_names_principal(label) or attachment_names_principal(urlsplit(target).path.rsplit('/', 1)[-1])]
                principal = named[0] if len(named) == 1 else None
                if detail is None:
                    detail = principal or (next(iter(files)) if len(files) == 1 else None)
                if detail:
                    attachments[detail] = principal, list(files)
            if detail:
                links.append((title, detail))
    return list(dict.fromkeys(links)), attachments


def rss_links(soup,base):
    for item in soup.select('item, entry'):
        title=item.find('title'); link=item.find('link')
        if title and link:
            href=link.get('href') or link.get_text(strip=True)
            if href: yield title.get_text(' ',strip=True),urljoin(base,href)

def load_robots(session,url):
    """Follow normal same-site HTTP redirects; fail closed on denial or server errors."""
    p=urlsplit(url); host=(p.hostname or '').lower().removeprefix('www.')
    denied=Protego.parse('User-agent: *\nDisallow: /'); current=url; count=0
    try:
        for _ in range(5):
            count+=1
            resp=session.get(current,timeout=(5,8),allow_redirects=False)
            if resp.is_redirect:
                dest=urljoin(current,resp.headers.get('Location',''))
                dp=urlsplit(dest)
                if dp.scheme not in ('http','https') or (dp.hostname or '').lower().removeprefix('www.')!=host or (urlsplit(current).scheme=='https' and dp.scheme!='https'): break
                current=dest; continue
            if resp.status_code in (404,410): return Protego.parse(''),count,''
            if resp.status_code==200 and not resp.text.lstrip().lower().startswith(('<html','<!doctype')):
                return Protego.parse(resp.text),count,''
            return denied,count,'robots.txt HTTP '+str(resp.status_code)
    except Exception as e:
        return denied,count,'robots.txt: '+str(e)[:100]
    return denied,count,'robots.txt redirect non verificabile'

def ocr_pdf(data, pages=3):
    """Read a bounded number of pages while preserving the original line breaks."""
    if not shutil.which('pdftoppm') or not shutil.which('tesseract'): return ''
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp); (p/'source.pdf').write_bytes(data)
        try:
            subprocess.run(['pdftoppm','-f','1','-l',str(pages),'-r','160','-gray','-png',str(p/'source.pdf'),str(p/'page')],check=True,timeout=18,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            out=[]
            for image in sorted(p.glob('page-*.png')):
                result=subprocess.run(['tesseract',str(image),'stdout','-l','ita','--psm','3'],capture_output=True,timeout=14,check=True)
                out.append(result.stdout.decode('utf-8',errors='replace'))
            return '\n\f\n'.join(out)
        except (subprocess.SubprocessError,OSError): return ''


def ocr_pdf_pages(data, page_numbers, *, max_pages=3):
    """Render only requested pages, with one shared time budget and no network."""
    if not shutil.which('pdftoppm') or not shutil.which('tesseract'):
        return {}
    numbers=sorted(set(page_numbers))[:max_pages]
    if any(type(n) is not int or n<1 or n>80 for n in numbers):
        raise ValueError("Invalid OCR page")
    deadline=time.monotonic()+(100 if max_pages>3 else 45)
    out={}
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        source=folder/'source.pdf'
        source.write_bytes(data)
        for n in numbers:
            remaining=deadline-time.monotonic()
            if remaining<=1:
                break
            prefix=folder/f'page-{n}'
            try:
                subprocess.run(['pdftoppm','-f',str(n),'-l',str(n),'-r','160','-gray',
                                '-png','-singlefile',str(source),str(prefix)],
                               check=True,timeout=min(18,remaining),
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                remaining=deadline-time.monotonic()
                if remaining<=1:
                    break
                result=subprocess.run(['tesseract',str(prefix)+'.png','stdout','-l','ita','--psm','3'],
                                      capture_output=True,timeout=min(14,remaining),check=True)
                out[n]=result.stdout.decode('utf-8','replace')
            except (subprocess.SubprocessError,OSError):
                continue
    return out
