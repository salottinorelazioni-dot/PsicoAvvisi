"""Bounded development-only diagnostic; aggregate structural and rejection reasons."""
import sys,json,re,unicodedata
from pathlib import Path
from collections import Counter
from urllib.parse import urljoin,urlsplit
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scanner import Crawler, title_route, hit, DIRECT, THEMATIC_DISCOVERY, recruitment_signal, classify_detail, OPAQUE_OUTCOME, norm, application_form_only
from acquisition import public_links, portal_kind, board_tenant, nuvola_detail_school, nuvola_board_rows, nuvola_detail_files
from smart_discovery import failure_category
HISTORICAL='https://nuvola.madisoft.it/bacheca-digitale/bacheca/NAIC8CN00X/7/0/773e2ec9-7111-44b9-9dcb-65d07cec8eae/show'

def main():
    review=next(r for r in json.loads((ROOT/'supervised/reviews.json').read_text())['reviews'] if r['id']=='review-041' and r['split']=='training_candidate')
    for root in (HISTORICAL,review['url']):
        c=Crawler(18)
        totals=Counter()
        targets=[]
        def inspect(soup,base):
            if portal_kind(base)=='nuvola':
                tenant=board_tenant(base)
                parsed=set(nuvola_board_rows(soup,base))
                for table in soup.select('table'):
                    for header in table.select('thead tr'):
                        labels=[' '.join(t.get_text(' ',strip=True).split()).casefold() for t in header.find_all(['td','th'],recursive=False)]
                        if labels.count('oggetto')==labels.count('visualizza')==1:
                            subject,view=labels.index('oggetto'),labels.index('visualizza')
                            break
                    else:
                        continue
                    for row in table.select('tbody tr'):
                        cells=row.find_all(['td','th'],recursive=False)
                        if len(cells)<=max(subject,view):continue
                        title=' '.join(cells[subject].get_text(' ',strip=True).split())
                        if title_route(title)!='regular' or not hit(DIRECT+'|'+THEMATIC_DISCOVERY,title):continue
                        totals['target_rows']+=1
                        if hit(DIRECT,title):totals['direct_rows']+=1
                        for anchor in cells[view].select('a[href]'):
                            target=urljoin(base,anchor['href'])
                            label=' '.join(anchor.get('aria-label','').split())
                            totals['view_links']+=1
                            if not nuvola_detail_school(target):totals['detail_route_unrecognized']+=1
                            elif nuvola_detail_school(target)!=tenant[1]:totals['school_mismatch']+=1
                            elif label.casefold()!=title.casefold():
                                totals['label_mismatch']+=1
                                if norm(label)==norm(title):totals['normalized_equal']+=1
                                if norm(title).startswith(norm(label)) and len(label)>20:totals['label_prefix']+=1
                                if norm(label).startswith(norm(title)) and len(title)>20:totals['title_prefix']+=1
                                # Report lengths and structure only, no title or document text.
                                print(json.dumps({'row_mismatch':{'title_length':len(title),'label_length':len(label),'query_keys':[k.split('=')[0] for k in urlsplit(target).query.split('&') if k]}}),flush=True)
                            elif (title,target) not in parsed:totals['other_row_rejection']+=1
                            else:totals['parsed_target']+=1
                            if nuvola_detail_school(target)==tenant[1] and title_route(label)=='regular' and norm(title)==norm(label):
                                targets.append((title,target))
                            elif urlsplit(target).hostname=='nuvola.madisoft.it' and '/documento/' in urlsplit(target).path and label.casefold()==title.casefold():
                                totals['explicit_unrecognized_route']+=1
                                print(json.dumps({'route_shape':re.sub(r'\d+','N',urlsplit(target).path),'query_keys':[k.split('=')[0] for k in urlsplit(target).query.split('&') if k]}),flush=True)
            return list(public_links(soup,base))
        try:
            with patch('scanner.public_links',inspect):c.get(root)
            for title,target in list(dict.fromkeys(targets))[:3]:
                try:
                    d=c.get(target)
                    totals['details_read']+=1
                    named=c.principal_links.get(d[3],set())
                    totals['named_files']+=len(named)
                    for url in list(named)[:2]:
                        try:
                            f=c.get(url)
                            totals['files_read']+=1
                            if f[0] not in ('pdf','docx'):totals['not_original']+=1;continue
                            if application_form_only(f[1]):totals['form']+=1
                            if OPAQUE_OUTCOME.search(norm(f[1][:900])):totals['outcome_pattern']+=1
                            if not recruitment_signal(title,f[1]):totals['no_recruitment']+=1
                            if not classify_detail(title,f[1]):totals['not_classified']+=1
                            else:totals['classified']+=1
                        except Exception as exc:totals[failure_category(exc)]+=1
                except Exception as exc:totals[failure_category(exc)]+=1
        except Exception as exc:totals[failure_category(exc)]+=1
        finally:
            totals['requests']=c.count;c.session.close()
        print(json.dumps({'diagnostic':totals}),flush=True)
if __name__=='__main__':main()
