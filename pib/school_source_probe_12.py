"""Two official school homepages: bounded probe, no documents or regional scan."""
import json
from pathlib import Path
from regional import build_sources
from scanner import Crawler, hit, PORTAL
from smart_discovery import failure_category
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
def main():
    directory=json.loads((ROOT/'site/schools.json').read_text())
    manual=json.loads((ROOT/'sources.json').read_text())
    sources=build_sources(manual,directory)
    codes={'NAIC8JA00B','NAIC8HZ008'}
    ids={g['id'] for g in directory['groups'] if not g['url'] and any(s['institution_code'] in codes for s in g['schools'])}
    selected=[s for s in sources if s['id'] in ids]
    assert len(selected)==2
    crawler=Crawler(max_requests=16)
    counts=dict(configured=len(selected),home_reached=0,board_link_found=0,board_reached=0)
    failures={}
    def fail(code):
        failures[code]=failures.get(code,0)+1
    try:
        for src in selected:
            try:
                result=crawler.get(src['url'])
                if result[0]!='html': continue
                counts['home_reached']+=1
                boards=[url for label,url in result[2] if hit(r'\balbo\s+(?:online|on.line|pretorio)\b',label)]
                if boards:
                    counts['board_link_found']+=1
                    board=crawler.get(boards[0])
                    if board[0]=='html': counts['board_reached']+=1
            except Exception as exc:
                fail(failure_category(exc))
    finally:
        crawler.session.close()
    print(json.dumps(dict(role='school_source_probe',counts=counts,failures=failures,requests=crawler.count,
                          configured_without_url=sum(not s['url'] for s in sources),
                          configured_sources=len(sources),regional_scan=False,holdout=False),indent=2))
if __name__=='__main__': main()
