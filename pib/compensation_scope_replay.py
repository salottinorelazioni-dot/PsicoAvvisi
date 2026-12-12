"""Paired compensation replay on previously reviewed development excerpts only."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
# Expected per-hour facts independently taken from the reviewed wording.
CASES=[
    ('review-032','Compenso',42,'indicato'),
    ('review-034','Art.3',50,'indicato'),
    ('review-035','Art.3',50,'indicato'),
    ('review-042','Art.5–6',40,'indicato'),
    ('review-048','Compenso',40,'indicato'),
]
def run(checkout,inputs):
    script="import json,sys; from compensation import extract_hourly; print(json.dumps([extract_hourly(x,'development') for x in json.load(sys.stdin)]))"
    proc=subprocess.run([sys.executable,'-c',script],cwd=checkout,input=json.dumps(inputs),
                        capture_output=True,text=True,check=True)
    return json.loads(proc.stdout)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--baseline',required=True,type=Path)
    args=parser.parse_args()
    reviews={r['id']:r for r in json.loads((ROOT/'supervised/reviews.json').read_text())['reviews']}
    texts=[]
    for rid,section,_,_ in CASES:
        matches=[e['text'] for e in reviews[rid]['evidence'] if e.get('section')==section]
        if len(matches)!=1:
            raise RuntimeError('Development excerpt not unique')
        texts.append(matches[0])
    old,new=run(args.baseline,texts),run(ROOT,texts)
    def score(rows):
        return [bool(items) and {(i['amount'],i['kind']) for i in items}=={(case[2],case[3])}
                for items,case in zip(rows,CASES)]
    a,b=score(old),score(new)
    report={'role':'known_development_excerpts_only','cases':len(CASES),
            'before_correct':sum(a),'after_correct':sum(b),
            'regressions':sum(x and not y for x,y in zip(a,b)),
            'improvements':sum(y and not x for x,y in zip(a,b)),
            'baseline':subprocess.check_output(['git','-C',str(args.baseline),'rev-parse','HEAD'],text=True).strip(),
            'holdout':False,'regional_scan':False,'production':False,
            'limitation':'Previously reviewed excerpts, not full PDF or complete field accuracy; no individual text or predictions published.'}
    print(json.dumps(report,indent=2))
    assert report['regressions']==0 and report['improvements']>=1
if __name__=='__main__':
    main()
