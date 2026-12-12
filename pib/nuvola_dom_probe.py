"""Inspect public Nuvola row structure only; no document text or user data."""
import json,re,sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scanner import Crawler, title_route, hit, DIRECT
from acquisition import public_links, portal_kind, board_tenant, public_attachment
from smart_discovery import failure_category
from urllib.parse import urljoin,urlsplit
# Public historical Campania board, independently discovered for development
# diagnostics; exclude from any future acceptance corpus.
HISTORICAL='https://nuvola.madisoft.it/bacheca-digitale/bacheca/NAIC8CN00X/7/0/773e2ec9-7111-44b9-9dcb-65d07cec8eae/show'

def shape(value):
    v=str(value)
    v=re.sub(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}','UUID',v,flags=re.I)
    v=re.sub(r'[A-Z]{2}[A-Z0-9]{7}[A-Z0-9]','SCHOOL',v)
    v=re.sub(r'\d+','N',v)
    v=re.sub(r'([?&][\w-]+=)[^&\s"\x27]+',r'\1VALUE',v)
    return v[:180]

TARGETS=[]
def inspect(soup,base):
    if not portal_kind(base):
        shapes=[]
        for tag in soup.select('a[href],iframe[src],object[data],embed[src],button[data-url],a[data-url],a[data-href]'):
            raw=tag.get('href') or tag.get('src') or tag.get('data') or tag.get('data-url') or tag.get('data-href')
            url=urljoin(base,raw)
            if urlsplit(url).hostname!='nuvola.madisoft.it':
                continue
            if public_attachment(url) or re.search(r'download|file|documento|allegat|preview',urlsplit(url).path,re.I):
                shapes.append({'tag':tag.name,'route':shape(url),'keys':sorted(tag.attrs),'parent':tag.parent.name,
                               'label_shape': 'principal' if re.search(r'bando|avviso',tag.get_text(' ',strip=True),re.I) else 'other'})
        print(json.dumps({'detail_structure':shapes[:20],'has_main':bool(soup.select_one('article,main,[role=main],#content,.entry-content'))}),flush=True)
        return list(public_links(soup,base))
    report=[]
    for table in soup.select('table'):
        heads=[]
        subject=None
        for tr in table.select('thead tr'):
            cells=tr.find_all(['td','th'],recursive=False)
            labels=[' '.join(c.stripped_strings) for c in cells]
            heads.append([shape(t)[:40] for t in labels])
            for i,t in enumerate(labels):
                if t.casefold()=='oggetto':
                    subject=i
        if subject is None:
            continue
        rows=table.select('tbody tr')
        matches=[]
        for row in rows:
            cells=row.find_all(['td','th'],recursive=False)
            if len(cells)<=subject:
                continue
            title=' '.join(cells[subject].stripped_strings)
            if title_route(title)!='regular':
                continue
            if hit(DIRECT,title):
                for anchor in cells[1].select('a[href]'):
                    url=urljoin(base,anchor['href'])
                    if urlsplit(url).hostname=='nuvola.madisoft.it' and '/documento/' in urlsplit(url).path:
                        TARGETS.append(url)
            actions=[]
            for cell in cells[:subject]:
                for tag in cell.select('a,button,[role=button],iframe,object,embed,[onclick],[data-url],[data-href],[data-target]'):
                    attrs={k:shape(v) for k,v in tag.attrs.items() if k in ('href','src','data','type','role','class','title','aria-label','onclick','data-href','data-url','data-target','data-toggle','data-bs-target','data-bs-toggle')}
                    actions.append({'tag':tag.name,'attrs':attrs,'keys':sorted(tag.attrs)})
            matches.append({'actions':actions[:10]})
        report.append({'headers':heads[:3],'rows':len(rows),'relevant_rows':len(matches),'example_shapes':matches[:2]})
    print(json.dumps({'public_table_shapes':report},ensure_ascii=False),flush=True)
    return list(public_links(soup,base))

def main():
    reviews=json.loads((ROOT/'supervised/reviews.json').read_text())['reviews']
    root=next(r['url'] for r in reviews if r['id']=='review-041' and r['split']=='training_candidate')
    for url in (HISTORICAL,root):
        c=Crawler(12)
        try:
            with patch('scanner.public_links',inspect):
                TARGETS.clear()
                c.get(url)
                for target in list(dict.fromkeys(TARGETS))[:1]:
                    try:
                        result=c.get(target)
                        print(json.dumps({'detail_kind':result[0],'published_links':len(result[2]),'scoped_files':len(c.discovery_links.get(result[3],[]))}))
                    except Exception as exc:
                        print(json.dumps({'detail_failure':failure_category(exc)}))
        except Exception as exc:
            print(json.dumps({'failure':failure_category(exc)}))
        finally:
            print(json.dumps({'requests':c.count}))
            c.session.close()
if __name__=='__main__':main()
