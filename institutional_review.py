"""Reviewed official notices, kept separate from autonomous acquisition/training.

An exact reviewed URL can be published on its review day. Later dates require
fresh official confirmation, so a recorded deadline does not guarantee validity.
"""
import json
from pathlib import Path
from dedup import notice_id, url_key

ROOT=Path(__file__).parent

def apply_reviewed_inpa(rows, today, path=ROOT/'institutional_reviews.json'):
    reviews=json.loads(path.read_text(encoding='utf-8'))
    known={url_key(row.get('url')) for row in rows}
    for item in reviews:
        if item['reviewed_on']!=today or item['deadline']<today or url_key(item['url']) in known:
            continue
        doc=item['document']
        row=dict(item['row'])
        row.update(id=notice_id('inpa',item['url']), source_id='inpa',url=item['url'],
                   documents=[doc],primary_document_url=doc,deadline=item['deadline'],
                   deadline_source=doc,deadline_evidence=item['deadline_evidence'],
                   validity_version=2,deadline_document_read=True,filter_version=2,
                   positions_version=1,category='Psicologia',relevance='alta',
                   hourly_rates=[],compensation_checked=True,primary_hashes=[],
                   first_seen=today,last_seen=today,
                   manual_review={'manual_outcome':'open','reviewed_on':today,
                                  'evidence':item['review_evidence'],'source':doc},
                   match_reason='Profilo e termine controllati nel documento ufficiale',
                   recruitment_evidence={'kind':'document','evidence':item['review_evidence']})
        rows.append(row)
        known.add(url_key(item['url']))
    return rows
