"""Check new official IPA homepages and at most one linked board per source."""
import json,re
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from regional import build_sources
from school_burc import load_references
from scanner import Crawler
from smart_discovery import failure_category
def probe(src):
    crawler=Crawler(max_requests=8)
    row=dict(codes=src['burc_ipa_school_codes'],home_reached=False,home_code_seen=False,albo_link_found=False,albo_reached=False)
    try:
        kind,body,links,final=crawler.get(src['url'])
        if kind=='html':
            row['home_reached']=True
            row['home_code_seen']=any(code.casefold() in body.casefold() for code in row['codes'])
            boards=[url for label,url in links if re.search(r'\balbo\b',label,re.I) and not re.search(r'sindacale|graduatorie|storico',label,re.I)]
            if boards:
                row['albo_link_found']=True
                row['albo_reached']=crawler.get(boards[0])[0]=='html'
    except Exception as exc:
        row['failure']=failure_category(exc)
    finally:
        row['requests']=crawler.count
        crawler.session.close()
    return row
def main():
    directory=json.loads(Path('site/schools.json').read_text())
    manual=json.loads(Path('sources.json').read_text())
    sources=build_sources(manual,directory,load_references())
    targets=[s for s in sources if s.get('burc_ipa_added_url')]
    # This targeted audit cannot become an unbounded regional crawl.
    if len(targets)>50:
        raise ValueError('IPA audit cohort exceeds 50 sources')
    with ThreadPoolExecutor(max_workers=4) as executor:
        rows=list(executor.map(probe,targets))
    print(json.dumps(dict(role='bounded_ipa_source_probe',configured=len(targets),
        totals={key:sum(bool(row[key]) for row in rows) for key in ('home_reached','home_code_seen','albo_link_found','albo_reached')},
        failures=dict(Counter(row['failure'] for row in rows if 'failure' in row)),
        requests=sum(row['requests'] for row in rows),results=rows,regional_scan=False,production=False),ensure_ascii=False))
if __name__=='__main__': main()
