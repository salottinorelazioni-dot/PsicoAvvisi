"""Live, bounded development-only portal structure comparison on shared HTML."""
import importlib.util
import json
from collections import Counter
from pathlib import Path
import sys
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scanner import Crawler,title_route,retain_notice
from acquisition import portal_kind,public_links,school_listing,BOARD_SECTION_PREFIX
from dedup import deduplicate
from smart_discovery import failure_category
IDS=('review-041','review-043-supplement','review-051')

def main():
    spec=importlib.util.spec_from_file_location('legacy_acquisition',Path(sys.argv[1]).resolve()/'acquisition.py')
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    reviews={r['id']:r for r in json.loads((ROOT/'supervised/reviews.json').read_text())['reviews']}
    totals=Counter(); failures=Counter(); platforms={}
    for rid in IDS:
        review=reviews[rid]
        assert review['split']=='training_candidate'
        root=review['url']; kind=portal_kind(root)
        counts=Counter()
        c=Crawler(24)
        visited=set()
        def compare(soup,base):
            current=list(public_links(soup,base))
            if portal_kind(base) and base not in visited:
                visited.add(base)
                former=list(old.public_links(soup,base))
                old_rows,_=old.school_listing(soup,base)
                new_rows,_=school_listing(soup,base)
                counts.update(board_html=1,
                    old_category_links=sum(label.startswith(BOARD_SECTION_PREFIX) for label,_ in former),
                    new_category_links=sum(label.startswith(BOARD_SECTION_PREFIX) for label,_ in current),
                    old_row_candidates=sum(title_route(t)=='regular' for t,_ in old_rows),
                    new_row_candidates=sum(title_route(t)=='regular' for t,_ in new_rows))
            return current
        try:
            with patch('scanner.public_links',compare):
                rows,diag=c.scan(dict(id=rid,name='Development school',province='NA',sector='Scuole',url=root))
            counts.update(pages=diag['pages'],details=diag['details'],documents=diag['acquisition']['documents_read'],
                catalog=len(deduplicate(row for row in rows if retain_notice(row))),
                queued=diag['acquisition'].get('board_section_queued',0))
            for key,value in diag['acquisition'].items():
                if key.startswith('acquisition_'):
                    failures[key]+=value
        except Exception as exc:
            failures[failure_category(exc)]+=1
        finally:
            counts['requests']=c.count
            c.session.close()
        totals.update(counts)
        platforms.setdefault(kind,Counter()).update(counts)
    print(json.dumps(dict(role='known_development_portals',configured=len(IDS),
        totals=totals,platforms=platforms,failures=failures,
        limitation='Paired parser comparison on identical HTML seen during candidate scan; not an end-to-end before/after catalog benchmark. No document text, URLs or decisions logged.'),indent=2))
if __name__=='__main__': main()
