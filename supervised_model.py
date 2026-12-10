"""Offline supervised text classifier, experimental only; never alters catalogue."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit, parse_qsl, urlencode

POSITIVE={'explicit','explicit_for_path_1','explicit_priority_psychology',
          'explicit_for_psychologist_and_conditionally_counselor','eligible',
          'eligible_if_specific_competences'}
NEGATIVE={'related_activity_not_external_opportunity','thematically_relevant_not_professional_recruitment'}

def features(text):
    words=re.findall(r"[a-zàèéìòù0-9]+",text.casefold())
    return Counter(words+[' '.join(pair) for pair in zip(words,words[1:])])

def canonical(url):
    p=urlsplit(url or '')
    return (p.netloc.lower().removeprefix('www.'),p.path.rstrip('/'),urlencode(sorted(parse_qsl(p.query))))

def training_rows(archive):
    result=[]
    seen_text=set()
    for r in archive['reviews']:
        label=r.get('professional_relevance')
        if r.get('split')!='training_candidate' or label not in POSITIVE|NEGATIVE:
            continue
        excerpt=' '.join(e['text'] for e in r.get('evidence',[])
                         if e.get('text') and not e.get('interpretation'))
        title=r.get('title','')
        if not excerpt or not title:
            continue
        expected=label in POSITIVE
        contents=title+' '+excerpt
        identity=(' '.join(contents.casefold().split()),expected)
        if identity in seen_text:
            continue
        seen_text.add(identity)
        # Shared project references (CUP or SURF) alone do not identify a procedure.
        procedure=(r.get('entity'),r.get('procedure_id'))
        group=r.get('leakage_group') or (procedure if all(procedure) else r['id'])
        result.append({'id':r['id'],'text':contents,'expected':expected,'group':group,
                       'leakage_group':r.get('leakage_group'), 'document_sha256':r.get('document_sha256'),
                       'urls':[r.get('url'),r.get('document_url')]})
    return result

def fit(rows):
    counts={False:Counter(),True:Counter()}
    groups=Counter((r['expected'],r['group']) for r in rows)
    for r in rows:
        counts[r['expected']].update({k:v/groups[r['expected'],r['group']]
                                       for k,v in features(r['text']).items()})
    if not all(counts.values()):
        raise ValueError('Both classes must contain labelled text')
    vocab=set(counts[True])|set(counts[False])
    totals={k:sum(c.values())+len(vocab) for k,c in counts.items()}
    return counts,vocab,totals

def predict(model,text):
    counts,vocab,totals=model
    f=features(text)
    scores={label:sum(n*math.log((counts[label][word]+1)/totals[label])
                      for word,n in f.items() if word in vocab)
            for label in (False,True)}
    return scores[True]>scores[False]

def metrics(rows,key):
    tp=sum(r['expected'] and r[key] for r in rows)
    fp=sum(not r['expected'] and r[key] for r in rows)
    fn=sum(r['expected'] and not r[key] for r in rows)
    tn=sum(not r['expected'] and not r[key] for r in rows)
    total=2*tp+fp+fn
    return dict(tp=tp,fp=fp,fn=fn,tn=tn,precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None,f1=2*tp/total if total else None)

def evaluate(archive,sample,baseline=None):
    rows=training_rows(archive)
    seen={canonical(u) for r in rows for u in r['urls'] if u}
    metadata={key:{r[key] for r in rows if r[key]} for key in ('leakage_group','document_sha256')}
    training_text={' '.join(r['text'].casefold().split()) for r in rows}
    model=fit(rows)
    cases=[]; skipped=[]; group_overlap=[]; text_overlap=[]
    for c in sample['cases']:
        contents=c['title']+' '+c['body']
        sources=[c['source'],c.get('document_url')]
        if any(canonical(source) in seen for source in sources if source):
            skipped.append(c['id'])
            continue
        if any(c.get(key) in values for key,values in metadata.items()):
            group_overlap.append(c['id'])
            continue
        if ' '.join(contents.casefold().split()) in training_text:
            text_overlap.append(c['id'])
            continue
        record={'id':c['id'],'expected':c['expected'],
                'supervised':predict(model,contents)}
        if baseline is not None:
            record['baseline']=bool(baseline(c))
        cases.append(record)
    class_counts=Counter(r['expected'] for r in rows)
    result={'mode':'shadow','training_examples':len(rows),
            'training_positive':class_counts[True],'training_negative':class_counts[False],
            'validation_examples':len(cases),'excluded_source_overlap':skipped,
            'excluded_group_or_hash_overlap':group_overlap,'excluded_text_overlap':text_overlap,
            'supervised':metrics(cases,'supervised'),
            'limitations':['small and imbalanced training sample','historical validation used in prior rule/E5 experiments',
                           'no production decisions','unlabelled template families and near-duplicates require audit'],
            'cases':cases}
    if baseline is not None:
        result['rules']=metrics(cases,'baseline')
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('validation',type=Path)
    args=parser.parse_args()
    from scanner import classify_detail,title_route
    print(json.dumps(evaluate(json.loads(args.archive.read_text()),
                              json.loads(args.validation.read_text()),
                              lambda c: title_route(c['title']) and classify_detail(c['title'],c['body'])),
                     ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
