"""Paired development-only school requirement recovery, no independent corpus."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
# Only previously reviewed, public official sources, never the holdout.
IDS=('review-034','review-035','review-042','review-050','review-054','review-056')
def run(checkout,inputs):
    script=("import json,sys; from page_evidence import scoped_requirements; "
            "from pib.phase12_adapter import adapt; "
            "print(json.dumps([adapt(dict(id='dev',native_row={'scoped_requirements':scoped_requirements('dev',x)}))"
            "['fields']['requirements'] for x in json.load(sys.stdin)]))")
    p=subprocess.run([sys.executable,'-c',script],cwd=checkout,input=json.dumps(inputs),
                     capture_output=True,text=True,check=True)
    return json.loads(p.stdout)
def norm(s):
    return ' '.join(s.casefold().rstrip('.;').split())
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--baseline',required=True,type=Path)
    parser.add_argument('--local-pdf',action='append',type=Path,default=[])
    args=parser.parse_args()
    if args.local_pdf:
        inputs=[subprocess.check_output(['pdftotext','-layout',str(p),'-'],text=True) for p in args.local_pdf]
        failures={}; requests=0; configured=len(inputs)
    else:
        sys.path.insert(0,str(ROOT))
        from scanner import Crawler
        from smart_discovery import failure_category
        reviews={r['id']:r for r in json.loads((ROOT/'supervised/reviews.json').read_text())['reviews']}
        inputs=[]; failures={}; configured=len(IDS)
        crawler=Crawler(max_requests=36)
        try:
            for rid in IDS:
                review=reviews[rid]
                assert review['split']=='training_candidate'
                crawler.ocr_count=0
                try:
                    doc=crawler.get(review.get('document_url') or review['url'])
                    if doc[0]=='html':
                        links={url for label,url in doc[2] if re.search(r'avviso|bando',label,re.I) and re.search(r'\.pdf(?:$|[?#])',url,re.I)}
                        if len(links)!=1:
                            failures['attachment_not_unique']=failures.get('attachment_not_unique',0)+1
                            continue
                        doc=crawler.get(next(iter(links)))
                    layout=crawler.document_layout.get(doc[3])
                    if doc[0]!='pdf' or not layout or not crawler.pdf_hashes.get(doc[3]):
                        failures['not_readable_pdf']=failures.get('not_readable_pdf',0)+1
                        continue
                    inputs.append(layout)
                except Exception as exc:
                    category=failure_category(exc); failures[category]=failures.get(category,0)+1
        finally:
            requests=crawler.count
            crawler.session.close()
    old,new=run(args.baseline,inputs),run(ROOT,inputs)
    def keys(rows):
        return [{(norm(i['profile']),i['obligation'],norm(i['requirement'])) for i in row} for row in rows]
    a,b=keys(old),keys(new)
    report={'role':'known_development_only','configured':configured,'readable':len(inputs),
            'requests':requests,'failures':failures,'before_facts':sum(map(len,a)),
            'after_facts':sum(map(len,b)),'added_facts':sum(len(y-x) for x,y in zip(a,b)),
            'lost_facts':sum(len(x-y) for x,y in zip(a,b)),
            'documents_with_additions':sum(bool(y-x) for x,y in zip(a,b)),
            'limitations':'Counts of projected professional clauses, not exact full-field accuracy. Same page text in both versions. No document text, predictions or independent corpus in logs.'}
    print(json.dumps(report,indent=2))
    assert report['lost_facts']==0
if __name__=='__main__':
    main()
