"""Apply verified historical evidence, never use examples as future classifiers."""
import json
from dedup import url_key, primary_document

def apply_supervised_archive(rows,today,path):
    reviews=json.loads(path.read_text(encoding='utf-8'))['reviews']
    lookup={(r['source_id'],url_key(r['url'])):r for r in reviews if r.get('source_id') and url_key(r.get('url'))}
    count=0
    for row in rows:
        item=lookup.get((row.get('source_id'),url_key(row.get('url',''))))
        if not item or item.get('temporal_validity')!='expired' or row.get('replaced_by') or row.get('portal_status') or row.get('deadline_conflicts') or row.get('positions'):
            continue
        if row.get('deadline') and row['deadline']>=today:
            continue
        source=item.get('document_url') or item['url']
        if url_key(source) not in {url_key(row.get('url','')),url_key(primary_document(row))}:
            continue
        end=item.get('deadline') or item.get('project_end')
        if not end or end>=today:
            continue
        if item.get('deadline') and row.get('deadline') and row['deadline']!=item['deadline']:
            continue
        row['supervised_review']={key:item[key] for key in ('id','mandatory_requirements','preferred_requirements','scored_requirements','position_scope','contract','document_conflicts') if key in item}
        row['supervised_review']['source']=source
        restricted=item.get('external_access')=='restricted'
        proof=next((x['text'] for x in item.get('evidence',[]) if restricted and 'docente della scuola' in x['text']),item.get('deadline_evidence',''))
        row['manual_review']={'manual_outcome':'restricted' if restricted else 'expired','reviewed_on':item['reviewed_on'],'evidence':proof}
        if restricted:
            row.setdefault('document_evidence',{})['external_access']={'value':'restricted','source':source,'evidence':proof}
        if item.get('deadline'):
            row.update(deadline=item['deadline'],deadline_evidence=item['deadline_evidence'],deadline_source=source,validity_version=2)
        pay=item.get('compensation',{})
        if pay.get('hourly_eur'):
            row['hourly_rates']=[{'amount':pay['hourly_eur'],'currency':'EUR','basis':pay.get('basis'),'kind':'indicato','source':source,'evidence':'Verifica documentale '+item['id']}]
        detail=row.setdefault('notice_details',{})
        detail['deadline_time']=item.get('deadline_time')
        h=pay.get('hours_max') or pay.get('hours_per_path') or pay.get('hours_per_position') or pay.get('hours')
        if h:
            detail['durations']=[{'hours':h,'maximum':bool(pay.get('hours_max')),'source':source}]
        if item.get('duration_min_months'):
            detail['months']=[{'months':item['duration_min_months'],'minimum':True,'source':source}]
        declared=pay.get('total_max_eur') or pay.get('declared_per_path_eur')
        if declared:
            detail['totals']=[{'amount':declared,'maximum':bool(pay.get('total_max_eur')),'source':source}]
        calculated=pay.get('calculated_max_eur') or pay.get('calculated_per_path_eur') or pay.get('calculated_per_position_eur')
        if calculated:
            detail['calculated_totals']=[{'amount':calculated,'kind':'maximum' if pay.get('calculated_max_eur') else 'base','source':source}]
        if pay.get('conflict'):
            detail['compensation_conflicts']=[{'declared':pay['declared_per_path_eur'],'calculated':pay['calculated_per_path_eur'],'source':source}]
        count+=1
    return count
