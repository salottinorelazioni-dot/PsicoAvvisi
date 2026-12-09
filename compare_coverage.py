"""Measure a fixed recent sample while keeping unobservable listings out of the comparison."""
import argparse
import json
from pathlib import Path

from benchmark import fraction, score_reference
from notify_preview import live_deadlines
from validate_sample import deadline_agrees, found_in_reference


def evaluate(archive, reference, historical_metrics=None):
    rows = archive['notices']
    cases = []
    for case in reference['positives']:
        score = score_reference(rows, case)
        matches = found_in_reference(rows, case)
        position_pattern = case.get('position_pattern','').casefold()
        current = any(
            position_pattern in position['title'].casefold()
            and deadline_agrees(position, case)
            and live_deadlines({**row, 'positions':[position]}, reference['date'], reference['as_of_time'])
            for row in matches for position in row.get('positions') or [row]
        )
        cases.append({
            **score,
            'title':case['title'],
            'official':case['official'],
            'rivelio_visibility':case['rivelio_visibility'],
            'verified_candidate':current and not score['reported_conflict'],
        })
    controls = [{'id':case['id'],'found':len(found_in_reference(rows,case))}
                for case in reference['negative_controls']]
    comparison = [case for case in cases if case['rivelio_visibility']=='osservato']
    dated = [case for case in cases if case['deadline_ok'] is not None and not case['reported_conflict']]
    conflicts = [case for case in cases if case['deadline_ok'] is not None and case['reported_conflict']]
    paid = [case for case in cases if case['compensation_ok'] is not None]
    matched = [case for case in cases if case['found']]
    return {
        'version':archive.get('version'),
        'reference_date':reference['date'],
        'reference_time':reference['as_of_time'],
        'timezone':reference['timezone'],
        'selection':reference['selection'],
        'rivelio_page':reference['rivelio_page'],
        'metrics':{
            'coverage':fraction(len(matched),len(cases)),
            'false_positives':fraction(sum(bool(case['found']) for case in controls),len(controls)),
            'duplicate_references':fraction(sum(case['found']>1 for case in matched),len(matched)),
            'verified_candidates_at_cutoff':sum(case['verified_candidate'] for case in cases),
            'verified_deadlines':fraction(sum(case['deadline_ok'] is True for case in dated),len(dated)),
            'preserved_conflicts':fraction(sum(case['deadline_ok'] is True for case in conflicts),len(conflicts)),
            'verified_compensation':fraction(sum(case['compensation_ok'] is True for case in paid),len(paid)),
            'public_rivelio_overlap':fraction(sum(bool(case['found']) for case in comparison),len(comparison)),
            'rivelio_visibility_unknown':len(cases)-len(comparison),
            'sources':(historical_metrics or {}).get('sources'),
            'last_regional_scan':archive.get('last_scan'),
            'regional_requests':archive.get('requests'),
            'regional_seconds':archive.get('regional_elapsed_seconds'),
            'last_targeted_scan':archive.get('last_institutional_scan'),
            'targeted_requests':archive.get('institutional_requests'),
            'targeted_seconds':archive.get('institutional_elapsed_seconds'),
            'cost_eur':0,
        },
        'cases':cases,
        'controls':controls,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('reference',type=Path)
    parser.add_argument('--historical',type=Path)
    args = parser.parse_args()
    historical = json.loads(args.historical.read_text())['metrics'] if args.historical else None
    report = evaluate(json.loads(args.archive.read_text()),json.loads(args.reference.read_text()),historical)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
