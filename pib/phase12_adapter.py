"""Experimental native adapter. Keep historic adapter, comparator and pins intact."""
from pib.phase8_adapter import adapt as legacy, explicit
from pib.phase8_fields import normalize, canonical_text


def adapt(prediction):
    result=legacy(prediction)
    row=prediction.get('native_row') or {}
    fields=result['fields']
    issues=set(result['adapter_issues'])
    for item in row.get('scoped_requirements',[]):
        if not explicit(item) or type(item.get('page')) is not int or item['page']<1:
            issues.add('requirements:missing_provenance')
            continue
        value={key:item.get(key) for key in ('profile','obligation','requirement')}
        if not all(isinstance(v,str) and v.strip() for v in value.values()) or not isinstance(item['evidence'],str):
            issues.add('requirements:invalid_value')
            continue
        evidence=canonical_text(item['evidence'])
        if (value['obligation']!='mandatory' or 'richiesto il possesso' not in evidence
                or any(canonical_text(value[k]) not in evidence for k in ('profile','requirement'))):
            issues.add('requirements:incomplete_support')
            continue
        if normalize('requirements',value) not in [normalize('requirements',x) for x in fields['requirements']]:
            fields['requirements'].append(value)
    result['adapter_issues']=sorted(issues)
    return result
