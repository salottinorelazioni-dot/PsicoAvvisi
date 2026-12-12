"""Experimental native adapter. Keep historic adapter, comparator and pins intact."""
from pib.phase8_adapter import adapt as legacy, explicit
from pib.phase8_fields import normalize, canonical_text
from page_evidence import (SINGLE_POSITION, SINGLE_REQUIRED, DEGREES,
                           SCHOOL_PROFILE, SCHOOL_REQUIRED, SCHOOL_CLAUSE)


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
        if item.get('scope')=='single_position':
            proof=item.get('profile_evidence')
            role=SINGLE_POSITION.fullmatch(proof) if isinstance(proof,str) else None
            raw=item['evidence']
            requirement=value['requirement']
            supported=(type(item.get('profile_page')) is int and item['profile_page']>0
                       and role is not None and role['profile']==value['profile']
                       and raw.endswith(requirement) and SINGLE_REQUIRED.search(raw[:-len(requirement)])
                       and DEGREES.fullmatch(requirement) and requirement.endswith('.')
                       and '• ovvero ' in requirement.lower() and not row.get('positions'))
        elif item.get('scope')=='school_mandatory':
            role=item.get('profile_evidence')
            section=item.get('section_evidence')
            supported=(type(item.get('profile_page')) is int and item['profile_page']>0
                       and type(item.get('section_page')) is int and 0<item['section_page']<=item['page']
                       and isinstance(role,str) and SCHOOL_PROFILE.fullmatch(role)
                       and isinstance(section,str) and SCHOOL_REQUIRED.fullmatch(section)
                       and value['profile']=='psicologo' and item['evidence']==value['requirement']
                       and SCHOOL_CLAUSE.fullmatch(value['requirement']) and not row.get('positions'))
        else:
            supported=('richiesto il possesso' in evidence
                       and all(canonical_text(value[k]) in evidence for k in ('profile','requirement')))
        if value['obligation']!='mandatory' or not supported:
            issues.add('requirements:incomplete_support')
            continue
        if normalize('requirements',value) not in [normalize('requirements',x) for x in fields['requirements']]:
            fields['requirements'].append(value)
    result['adapter_issues']=sorted(issues)
    return result
