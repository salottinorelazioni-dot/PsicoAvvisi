"""Experimental native adapter. Keep historic adapter, comparator and pins intact."""
from pib.phase8_adapter import adapt as legacy, explicit
from pib.phase8_fields import normalize, canonical_text
from page_evidence import (mobility_requirements, SINGLE_POSITION, SINGLE_REQUIRED, DEGREES,
                           SCHOOL_PROFILE, SCHOOL_REQUIRED, SCHOOL_CLAUSE,
                           RELATIVE, HOLIDAY_EXTENSION, SCHOOL_PROFILE_PREAMBLE,
                           SCHOOL_HEADING_V2, SCHOOL_INTRO_V2, SCHOOL_CLAUSE_V2)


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
        if item.get('scope')=='mobility':
            supported=(not row.get('positions')
                       and any(proof['evidence']==item['evidence']
                               and all(proof[k]==v for k,v in value.items())
                               for proof in mobility_requirements(item['source'],[item['evidence']])))
        elif item.get('scope')=='single_position':
            proof=item.get('profile_evidence')
            role=SINGLE_POSITION.fullmatch(proof) if isinstance(proof,str) else None
            raw=item['evidence']
            requirement=value['requirement']
            supported=(type(item.get('profile_page')) is int and item['profile_page']>0
                       and role is not None and role['profile']==value['profile']
                       and raw.endswith(requirement) and SINGLE_REQUIRED.search(raw[:-len(requirement)])
                       and DEGREES.fullmatch(requirement) and requirement.endswith('.')
                       and '• ovvero ' in requirement.lower() and not row.get('positions'))
        elif item.get('scope')=='school_mandatory_v2':
            role=item.get('profile_evidence')
            heading=item.get('heading_evidence')
            section=item.get('section_evidence')
            hp=item.get('heading_page'); sp=item.get('section_page')
            supported=(item.get('profile_page')==1 and type(hp) is int and type(sp) is int
                       and 1<=hp<=sp<=item['page'] and sp-hp<=1
                       and isinstance(role,str) and (SCHOOL_PROFILE.fullmatch(role) or SCHOOL_PROFILE_PREAMBLE.fullmatch(role))
                       and isinstance(heading,str) and SCHOOL_HEADING_V2.fullmatch(heading)
                       and isinstance(section,str) and SCHOOL_INTRO_V2.fullmatch(section)
                       and value['profile']=='psicologo' and item['evidence']==value['requirement']
                       and SCHOOL_CLAUSE_V2.fullmatch(value['requirement']) and not row.get('positions'))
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
    # A relative rule is a documented fact even without a verified publication
    # date. Never transform it into an absolute deadline or a closed status.
    if not fields['deadline'] and not row.get('deadline_conflicts') and not row.get('positions'):
        relative=[]
        for item in row.get('page_evidence',[]):
            if (not explicit(item) or item.get('kind')!='relative_deadline'
                    or type(item.get('page')) is not int or item['page']<1
                    or item.get('anchor')!='InPA' or not isinstance(item['evidence'],str)):
                continue
            match=RELATIVE.match(item['evidence'])
            if not match or int(match[1])>23 or int(match[2])>59:
                continue
            tail=item['evidence'][match.end():]
            if tail and not HOLIDAY_EXTENSION.fullmatch(tail):
                continue
            if (item.get('days')!=int(match[3]) or item.get('time')!=f'{int(match[1]):02}:{match[2]}'
                    or bool(item.get('holiday_extension'))!=bool(tail)):
                continue
            value={'audience':'all','date':None,'time':item['time'],'relative_rule':item['evidence']}
            if normalize('deadline',value) not in [normalize('deadline',x) for x in relative]:
                relative.append(value)
        if len(relative)==1:
            fields['deadline'].append(relative[0])
            issues.add('deadline:relative_anchor_unverified')
        elif len(relative)>1:
            issues.add('deadline:conflicting_relative_rules')
    result['adapter_issues']=sorted(issues)
    return result
