"""Small paired navigation diagnostic. No export of documents or decisions."""
from collections import Counter
import json
from pathlib import Path
from unittest.mock import patch
from scanner import Crawler,school_priority


def run():
    data=json.loads(Path('site/data.json').read_text())
    eligible=[s for s in data['sources'] if s.get('sector')=='Scuole'
              and s.get('pages')==7 and not s.get('details') and s.get('url')]
    selected=[]
    for province in sorted(set(s['province'] for s in eligible)):
        selected.extend([s for s in eligible if s['province']==province][:2])
    totals=[Counter(),Counter()]
    requests=0
    for src in selected[:10]:
        crawler=Crawler(32)
        # Reuse fetched payloads and negative responses within each pair.
        original=crawler.get
        failed={}
        def cached(url,**kwargs):
            if url in failed:
                raise RuntimeError(failed[url])
            try:
                return original(url,**kwargs)
            except Exception as exc:
                failed[url]=str(exc)
                raise
        crawler.get=cached
        try:
            for index,policy in enumerate((lambda *a:4,school_priority)):
                with patch('scanner.school_priority',policy):
                    rows,diag=crawler.scan({key:src[key] for key in ('id','name','url','province','sector')})
                totals[index].update(pages=diag['pages'],details=diag['details'],
                    documents=diag['acquisition']['documents_read'],matches=len(rows),
                    reached=int(bool(diag['pages'])),with_details=int(bool(diag['details'])),
                    exhausted=int(crawler.count>=crawler.max_requests))
        finally:
            requests+=crawler.count
            crawler.session.close()
    print('SCHOOL_ROUTE_RESULT',json.dumps(dict(eligible=len(eligible),sample=min(10,len(selected)),
        before=totals[0],after=totals[1],requests=requests)))


if __name__=='__main__':
    run()
