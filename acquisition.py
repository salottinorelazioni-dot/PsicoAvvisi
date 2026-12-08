"""Public portal discovery and bounded local OCR. No paid services."""
import re, subprocess, tempfile, shutil
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from urllib.robotparser import RobotFileParser

def portal_kind(url):
    p=urlsplit(url); host=(p.hostname or '').lower(); path=p.path.lower()
    if host=='nuvola.madisoft.it' and '/bacheca-digitale/bacheca/' in path: return 'nuvola'
    if host=='web.spaggiari.eu' and ('/alboonline/' in path or 'albo_pretorio.php' in path): return 'spaggiari'
    if host in ('www.portaleargo.it','portaleargo.it') and ('albopretorio' in path or 'amministrazionetrasparente' in path): return 'argo'
    if host.endswith('.archivium.biz') or 'gecodoc' in host: return 'gecodoc'
    return ''

def public_links(soup,base):
    for tag in soup.select('a[href], iframe[src]'):
        href=tag.get('href') or tag.get('src')
        if not href: continue
        url=urljoin(base,href)
        kind=portal_kind(url)
        title=' '.join(tag.stripped_strings) or tag.get('title','') or tag.get('aria-label','')
        if kind: yield 'Albo pretorio '+kind,url
        elif title and tag.name=='a': yield title,url
    # Public WordPress RSS, only when advertised by the site.
    for tag in soup.select('link[rel=alternate][href]'):
        if tag.get('type') in ('application/rss+xml','application/atom+xml'):
            url=urljoin(base,tag['href'])
            if urlsplit(url).hostname==urlsplit(base).hostname:
                yield 'Notizie recenti RSS',url

def rss_links(soup,base):
    for item in soup.select('item, entry'):
        title=item.find('title'); link=item.find('link')
        if title and link:
            href=link.get('href') or link.get_text(strip=True)
            if href: yield title.get_text(' ',strip=True),urljoin(base,href)

def load_robots(session,url):
    """Follow normal same-site HTTP redirects; fail closed on denial or server errors."""
    p=urlsplit(url); host=(p.hostname or '').lower().removeprefix('www.')
    rp=RobotFileParser(); rp.set_url(url); current=url; count=0
    try:
        for _ in range(5):
            count+=1
            resp=session.get(current,timeout=(5,8),allow_redirects=False)
            if resp.is_redirect:
                dest=urljoin(current,resp.headers.get('Location',''))
                dp=urlsplit(dest)
                if dp.scheme not in ('http','https') or (dp.hostname or '').lower().removeprefix('www.')!=host or (urlsplit(current).scheme=='https' and dp.scheme!='https'): break
                current=dest; continue
            if resp.status_code in (404,410): rp.parse([]); return rp,count,''
            if resp.status_code==200 and not resp.text.lstrip().lower().startswith(('<html','<!doctype')):
                rp.parse(resp.text.splitlines());return rp,count,''
            rp.disallow_all=True; return rp,count,'robots.txt HTTP '+str(resp.status_code)
    except Exception as e:
        rp.disallow_all=True;return rp,count,'robots.txt: '+str(e)[:100]
    rp.disallow_all=True;return rp,count,'robots.txt redirect non verificabile'

def ocr_pdf(data):
    """Fallback only for unreadable PDFs; max first 3 pages, 160 dpi, subprocess deadlines."""
    if not shutil.which('pdftoppm') or not shutil.which('tesseract'): return ''
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp); (p/'source.pdf').write_bytes(data)
        try:
            subprocess.run(['pdftoppm','-f','1','-l','3','-r','160','-gray','-png',str(p/'source.pdf'),str(p/'page')],check=True,timeout=18,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            out=[]
            for image in sorted(p.glob('page-*.png')):
                result=subprocess.run(['tesseract',str(image),'stdout','-l','ita','--psm','3'],capture_output=True,timeout=14,check=True)
                out.append(result.stdout.decode('utf-8',errors='replace'))
            return ' '.join(out)
        except (subprocess.SubprocessError,OSError): return ''
