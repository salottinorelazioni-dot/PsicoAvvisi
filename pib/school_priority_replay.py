"""Paired bounded school navigation; same fetched responses in both policies."""
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scanner import Crawler,school_priority,bounded_school_enqueue,school_next_links,retain_notice
from dedup import deduplicate

def main():
    baseline=Path(sys.argv[1]).resolve()
    spec=importlib.util.spec_from_file_location('legacy_school_navigation',baseline/'school_navigation.py')
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    data=json.loads((ROOT/'site/data.json').read_text())
    eligible=[s for s in data['sources'] if s.get('sector')=='Scuole' and s.get('pages')==7
              and not s.get('details') and s.get('url')]
    selected=[]
    for province in sorted(set(s['province'] for s in eligible)):
        selected.extend([s for s in eligible if s['province']==province][:2])
    totals=[Counter(),Counter()]
    def legacy_enqueue(queue,link,depth,ranks,limit=24):
        if len(queue)<limit and not any(u==link for u,_ in queue):
            queue.append((link,depth));return True
        return False
    requests=0
    for src in selected[:10]:
        crawler=Crawler(36)
        original=crawler.get
        failed={}
        def cached(url,**kwargs):
            if url in failed:
                raise RuntimeError(failed[url])
            try:return original(url,**kwargs)
            except Exception as exc:
                failed[url]=str(exc);raise
        crawler.get=cached
        try:
            # Cache new next links separately: legacy must not see them;
            # first pass stores original links, second may reuse cached pages.
            for index in (0,1):
                if index==0:
                    with patch('scanner.school_priority',old.school_priority), patch('scanner.bounded_school_enqueue',legacy_enqueue), patch('scanner.school_next_links',school_next_links):
                        # Both policies see explicit forward links for this priority comparison.
                        rows,diag=crawler.scan({key:src[key] for key in ('id','name','url','province','sector')})
                else:
                    rows,diag=crawler.scan({key:src[key] for key in ('id','name','url','province','sector')})
                totals[index].update(pages=diag['pages'],details=diag['details'],
                    documents=diag['acquisition']['documents_read'],classified=len(rows),
                    catalog=len(deduplicate(row for row in rows if retain_notice(row))),
                    reached=int(bool(diag['pages'])),with_details=int(bool(diag['details'])),
                    exhausted=int(crawler.count>=crawler.max_requests))
        finally:
            requests+=crawler.count; crawler.session.close()
    print(json.dumps(dict(role='bounded_public_school_development',eligible=len(eligible),sample=min(10,len(selected)),
        before=totals[0],after=totals[1],requests=requests,
        limitation='Paired routing priority comparison with shared cache and explicit next links in both arms. Not independent; no regional scan; not proof of open opportunities.'),indent=2))
if __name__=='__main__':main()
