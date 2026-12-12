"""Bounded school homepage/albo probe. No notice collection or catalogue edits."""
import json
import argparse
import re
from school_burc import load_references
from scanner import Crawler
from smart_discovery import failure_category

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--codes',nargs='*')
    args=parser.parse_args()
    report=[]
    for src in load_references()['verified_sites']:
        if args.codes is not None and src['code'] not in args.codes:
            continue
        crawler=Crawler(max_requests=8)
        row=dict(code=src['code'],home_reached=False,home_code_seen=False,albo_link_found=False,albo_reached=False)
        try:
            kind,body,links,final=crawler.get(src['url'])
            if kind=='html':
                row['home_reached']=True
                row['home_code_seen']=src['code'].casefold() in body.casefold()
                boards=[url for label,url in links if re.search(r'\balbo\b',label,re.I) and not re.search(r'sindacale|graduatorie|storico',label,re.I)]
                if boards:
                    row['albo_link_found']=True
                    row['albo_reached']=crawler.get(boards[0])[0]=='html'
        except Exception as exc:
            row['failure']=failure_category(exc)
        finally:
            row['requests']=crawler.count
            crawler.session.close()
        report.append(row)
    print(json.dumps(dict(role='bounded_burc_source_probe',results=report,
                          totals={key:sum(bool(row[key]) for row in report) for key in ('home_reached','home_code_seen','albo_link_found','albo_reached')},
                          requests=sum(row['requests'] for row in report),regional_scan=False,production=False),indent=2))
if __name__=='__main__': main()
