"""Verify the known development board against the original reviewed PDF hash."""
import json,sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scanner import Crawler,retain_notice
from positions import school_role_table_scope
from smart_discovery import failure_category
from dedup import deduplicate
EXPECTED='8a7600dabe9e2267aa9b24c92dde2c290fbda9fd77261118f3f69e91b0774446'
OUTCOME='5ee5eee2e00b1192a69f8469f43482934b13a3034cf9aadfe4ef60799f5cc862'
def main():
    review=next(r for r in json.loads((ROOT/'supervised/reviews.json').read_text())['reviews']
                if r['id']=='review-041' and r['split']=='training_candidate')
    c=Crawler(60)
    totals=Counter()
    try:
        rows,diag=c.scan(dict(id='dev',name='Development school',province='SA',sector='Scuole',url=review['url']))
        catalog=deduplicate(row for row in rows if retain_notice(row))
        totals.update(pages=diag['pages'],details=diag['details'],documents=diag['acquisition']['documents_read'],
                      catalog=len(catalog))
        for k,v in diag['acquisition'].items():
            if k.startswith(('nuvola_','acquisition_','school_table_scope')):totals[k]=v
        for url,digest in c.pdf_hashes.items():
            if digest==OUTCOME:totals['reviewed_outcome_hash_match']+=1
            if digest!=EXPECTED:continue
            totals['reviewed_original_hash_match']+=1
            scope=school_role_table_scope(url,c.document_layout.get(url,''))
            if scope and len(scope[0])==1:
                role=scope[0][0]
                fields=role['document_evidence']
                checks=dict(role=role['title'].casefold()=='esperto psicologo',
                    count=fields.get('positions',{}).get('value')==1,
                    hours=any(x['hours']==23 for x in role['notice_details']['durations']),
                    pay=any(x['amount']==80 for x in role['hourly_rates']),
                    calculated=any(x['amount']==1840 for x in role['notice_details'].get('calculated_totals',[])),
                    deadline=role['deadline']=='2026-11-19',
                    vat='vat_requirement' in fields,registration_seniority='registration_seniority' in fields,
                    access=fields.get('external_access',{}).get('value')=='conditional')
                print(json.dumps({'authentic_original_checks':checks}))
        totals['reviewed_original_catalogued']=sum(EXPECTED in r.get('primary_hashes',[]) for r in catalog)
    except Exception as exc:
        totals[failure_category(exc)]+=1
    finally:
        totals['requests']=c.count;c.session.close()
    print(json.dumps({'role':'review041_development_original','totals':totals,
                      'limitation':'Known development source; exact PDF hash required for authentic checks; not independent and not open opportunity.'}))
if __name__=='__main__':main()
