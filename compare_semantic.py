"""Compare document-only rules and the E5 review queue on known public notices."""
import argparse
import json
from pathlib import Path
from time import perf_counter

from scanner import RECRUIT, classify_detail, hit, review_allowed, title_route
from semantic import REVIEW_MARGIN, SemanticAssessor


def measure(cases,engine,threshold=REVIEW_MARGIN,model='multilingual-e5-small'):
    start=perf_counter()
    results=[]
    for case in cases:
        route=title_route(case['title'])
        rules=bool(route and classify_detail(case['title'],case['body']))
        before=route=='regular' and hit(RECRUIT,case['title']) and rules
        candidate=engine.assess(case['title'],case['body']) if not rules and review_allowed(case['title'],case['body']) else None
        review=bool(candidate and candidate['margin']>=threshold)
        results.append({'id':case['id'],'source':case['source'],'expected':case['expected'],
                        'standard':bool(before),'expanded_rules':rules,'expanded_and_review':rules or review,
                        'review':review,'margin':candidate['margin'] if candidate else None})
    scores={}
    for field in ('standard','expanded_rules','expanded_and_review'):
        scores[field]={
            'relevant_found':sum(row['expected'] and row[field] for row in results),
            'false_positives':sum(not row['expected'] and row[field] for row in results),
        }
    return {'model':model,'margin_threshold':threshold,
            'relevant':sum(case['expected'] for case in cases),'controls':sum(not case['expected'] for case in cases),
            'inference_documents':engine.scored,'evaluation_seconds':round(perf_counter()-start,3),
            'scores':scores,'cases':results}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('model',type=Path)
    parser.add_argument('dataset',type=Path)
    params=parser.parse_args()
    sample=json.loads(params.dataset.read_text())
    started=perf_counter()
    engine=SemanticAssessor(params.model,maximum=len(sample['cases']))
    setup=round(perf_counter()-started,3)
    result=measure(sample['cases'],engine)
    result.update(date=sample['date'],model_setup_seconds=setup)
    if engine.error:
        raise SystemExit('Confronto E5 incompleto: '+engine.error)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
