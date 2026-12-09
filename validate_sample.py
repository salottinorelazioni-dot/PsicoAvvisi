"""Reproduce the bounded Rivelio comparison on an archive snapshot."""
import argparse
from collections import Counter
import json
from pathlib import Path

from dedup import url_key


def found_in_reference(notices, case):
    keys={url_key(address) for address in case['official']}
    return [
        row for row in notices
        if any(url_key(address) in keys for address in (
            row.get('url',''),*row.get('documents',[]),*row.get('alternate_urls',[])
        ))
    ]


def deadline_agrees(row, case):
    if case['deadline_conflict']:
        return (row.get('deadline') is None
                and sorted({value['date'] for value in row.get('deadline_conflicts',[])})==case['deadline_dates'])
    return (row.get('deadline') in case['deadline_dates']
            and (not case.get('deadline_time')
                 or row.get('notice_details',{}).get('deadline_time')==case['deadline_time']))


def compensation_agrees(row, case):
    expected=case['compensation']
    amounts=row.get('notice_details',{}).get(expected['unit'],[])
    return any(item['amount']==expected['amount'] for item in amounts)


def evaluate(archive, sample):
    notices=archive['notices']
    positives=[]
    for case in sample['positives']:
        matches=found_in_reference(notices,case)
        positives.append({
            'id':case['id'],
            'rivelio_listed':case['rivelio']['seen'],
            'matches':len(matches),
            'deadline_evidence_correct':any(deadline_agrees(row,case) for row in matches),
            'compensation_correct':any(compensation_agrees(row,case) for row in matches),
            'reference_has_conflict':case['deadline_conflict'],
        })
    controls=[{'id':item['id'],'matches':len(found_in_reference(notices,item))}
              for item in sample['negative_controls']]
    result={
        'archive_version':archive.get('version'),
        'sample_date':sample['date'],
        'positives':positives,
        'negative_controls':controls,
        'sample_found':sum(bool(case['matches']) for case in positives),
        'sample_size':len(positives),
        'sample_repeat_rows':sum(max(0,case['matches']-1) for case in positives),
        'sample_false_positives':sum(bool(case['matches']) for case in controls),
        'archive_statuses':dict(Counter(row.get('status','unknown') for row in notices)),
        'source_statuses':dict(Counter(source['status'] for source in archive['sources'])),
        'last_regional_scan':archive.get('last_scan'),
        'requests_regional':archive.get('requests'),
        'requests_targeted':archive.get('institutional_requests'),
    }
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('sample',type=Path)
    args=parser.parse_args()
    report=evaluate(json.loads(args.archive.read_text()),json.loads(args.sample.read_text()))
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
