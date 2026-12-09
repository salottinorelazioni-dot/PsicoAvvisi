"""Measure archive coverage and documentary accuracy against independent references."""
import argparse
from collections import Counter
from datetime import date, datetime
from zoneinfo import ZoneInfo
import json
from pathlib import Path

from dedup import url_key, primary_document
from validate_sample import deadline_agrees, found_in_reference


def fraction(correct,total):
    return {'correct':correct,'total':total,'percent':round(100*correct/total,1) if total else None}


def correct_compensation(row, amount):
    items=row.get('hourly_rates',[]) if amount['unit']=='hourly' else row.get('notice_details',{}).get(amount['unit'],[])
    return any(item['amount']==amount['amount'] for item in items)


def score_reference(archive_rows,case):
    matched=found_in_reference(archive_rows,case)
    facts=matched
    if case.get('position_pattern'):
        match=case['position_pattern'].casefold()
        facts=[position for row in facts for position in row.get('positions',[]) if match in position['title'].casefold()]
    deadline=any(deadline_agrees(row,case) for row in facts) if matched and case.get('deadline_dates') else None
    amount=any(correct_compensation(row,case['compensation']) for row in facts) if matched and case.get('compensation') else None
    delay=None
    if matched and case.get('publication_date'):
        observed=[datetime.fromisoformat(r['first_seen']).astimezone(ZoneInfo('Europe/Rome')).date()
                  for r in matched if r.get('first_seen')]
        if observed:
            delay=(min(observed)-date.fromisoformat(case['publication_date'])).days
    return {'id':case['id'],'group':case['group'],'sector':case['sector'],'found':len(matched),
            'deadline_ok':deadline,'compensation_ok':amount,'reported_conflict':case.get('deadline_conflict',False),
            'delay_calendar_days':delay}


def score_archive(archive, sample):
    archive_rows=archive['notices']
    positive=[score_reference(archive_rows,case) for case in sample['positives']]
    documentary=[score_reference(archive_rows,case) for case in sample.get('documentary_cases',[])]
    negative=[]
    for case in sample['negative_controls']:
        keys={url_key(url) for url in case['official']}
        matches=[row['id'] for row in archive_rows if keys.intersection(url_key(url) for url in (
            row['url'],primary_document(row),*row.get('alternate_urls',[])))]
        negative.append({'id':case['id'], 'matches':matches})
    groups={}
    for group in sorted({p['group'] for p in positive}):
        rows=[p for p in positive if p['group']==group]
        groups[group]=fraction(sum(bool(p['found']) for p in rows),len(rows))
    found=sum(bool(p['found']) for p in positive)
    false=sum(bool(n['matches']) for n in negative)
    per_source=Counter(s['status'] for s in archive.get('sources',[]))
    total=len(archive.get('sources',[]))
    reached=sum(s.get('pages',0)>0 for s in archive.get('sources',[]))
    paired=sample.get('paired_reference',[])
    paired_scores=[score_reference(archive_rows,case) for case in paired]
    paired_found=sum(bool(p['found']) for p in paired_scores)
    evaluated=positive+documentary+paired_scores
    measured=[p for p in evaluated if p['deadline_ok'] is not None and not p['reported_conflict']]
    conflicts=[p for p in evaluated if p['deadline_ok'] is not None and p['reported_conflict']]
    documented_amounts=[p for p in evaluated if p['compensation_ok'] is not None]
    stats={
        'reference_positives':len(positive), 'reference_negative_controls':len(negative),
        'detection_by_group':groups,
        'matched_references_relevant':fraction(found,found+false),
        'controls_excluded':fraction(len(negative)-false,len(negative)),
        'deadline_accuracy_where_found':fraction(sum(p['deadline_ok'] is True for p in measured),len(measured)),
        'documented_deadline_conflicts':fraction(sum(p['deadline_ok'] is True for p in conflicts),len(conflicts)),
        'compensation_accuracy_where_found':fraction(sum(p['compensation_ok'] is True for p in documented_amounts),len(documented_amounts)),
        'duplicate_cases_found':fraction(sum(p['found']>1 for p in positive),found),
        'common_public_sample':{'psicoavvisi':fraction(paired_found,len(paired)),
                                'rivelio':fraction(sum(p['rivelio_seen'] for p in paired),len(paired))},
        'sources':{'reached':fraction(reached,total),'status':dict(per_source)},
        'last_region_scan':archive.get('last_scan'), 'regional_requests':archive.get('requests'),
        'targeted_requests':archive.get('institutional_requests'),
        'regional_seconds':archive.get('regional_elapsed_seconds'),
        'targeted_seconds':archive.get('institutional_elapsed_seconds'),
        'observed_targeted_runs':sample.get('observed_targeted_runs',[]),
        'known_detection_delays':[{'id':p['id'],'calendar_days':p['delay_calendar_days']} for p in evaluated if p['delay_calendar_days'] is not None],
    }
    return {'version':archive.get('version'),'reference_date':sample['date'],'metrics':stats,'positives':positive,'documentary_cases':documentary,'paired_cases':paired_scores,'negative_controls':negative}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('sample',type=Path)
    parser.add_argument('--metrics-only',action='store_true')
    args=parser.parse_args()
    archive=json.loads(args.archive.read_text())
    sample=json.loads(args.sample.read_text())
    result=score_archive(archive,sample)
    print(json.dumps(result['metrics'] if args.metrics_only else result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
