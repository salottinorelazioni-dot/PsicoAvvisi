"""Conservative native-output adapter, identical policy for all replay pins.

Does not read source bodies or labels. Unsupported facts remain missing rather
than being reconstructed from expected answers or a new extractor.
"""
from decimal import Decimal
import re
from pib.phase8_fields import normalize, canonical_text
from pib.private_fields import FIELDS

CHANGE = {"proroga":"extension","rettifica":"correction","riapertura":"reopening",
          "revoca":"revocation","annullamento":"revocation"}
ACCESS = {"allowed":"external","restricted":"internal_only",
          "conditional":"internal_priority_external"}

def explicit(item):
    return isinstance(item,dict) and bool(item.get("evidence")) and bool(item.get("source"))

def profile(row,scoped=False):
    if scoped:
        label=row.get("title")
        return canonical_text(label) if isinstance(label,str) and label.strip() else None
    item=row.get("document_evidence",{}).get("profession")
    if explicit(item) and isinstance(item.get("value"),str):
        return canonical_text(item["value"])
    return None

def basis(item):
    v=canonical_text(str(item.get("basis") or ""))
    if re.fullmatch(r"lord[oaie]",v): return "gross"
    if re.fullmatch(r"lord[oaie] stato",v): return "gross_employer"
    if re.fullmatch(r"lord[oaie] dipendente",v): return "gross_employee"
    if re.fullmatch(r"nett[oaie]",v): return "net"
    if re.fullmatch(r"o(?:mni|nni)comprensiv[oaie]",v): return "all_inclusive"
    return "unspecified" if not v else None

def adapt(prediction):
    fields={f:[] for f in FIELDS}
    issues=[]
    def add(field,value):
        try:
            key=normalize(field,value)
        except (ValueError,TypeError,KeyError,ArithmeticError):
            issues.append(field+":invalid_native_value")
            return
        if key not in [normalize(field,v) for v in fields[field]]:
            fields[field].append(value)
    row=prediction.get("native_row")
    if not isinstance(row,dict):
        issues.append("no_native_catalog_row")
    changes=prediction.get("native_amendments",[])
    # An amendment of another row must never change the act type of that row.
    # Only the current replay unit's explicitly linked amendment is eligible.
    matching=[c for c in changes if isinstance(c,dict) and c.get("type") in CHANGE
              and c.get("original") and c.get("url")==prediction.get("input_url")]
    if len(matching)==1:
        c=matching[0]
        add("act",{"kind":CHANGE[c["type"]],"original_reference":c["original"]})
    elif len(matching)>1:
        issues.append("act:multiple_linked_amendments")
    elif row and row.get("recruitment_evidence") and not row.get("amendment"):
        add("act",{"kind":"recruitment","original_reference":None})
    else:
        issues.append("act:native_type_unavailable")
    if not row:
        return {"id":prediction["id"],"fields":fields,"adapter_issues":sorted(set(issues))}
    scoped=row.get("positions")
    parts=scoped if isinstance(scoped,list) and scoped else [row]
    for part in parts:
        name=profile(part,parts is scoped)
        doc=part.get("document_evidence",{})
        detail=part.get("notice_details",{})
        # Scope is all applicants unless native data identifies a position.
        # Do not infer different application audiences from access eligibility.
        if part.get("deadline") and part.get("deadline_evidence") and not part.get("deadline_conflicts"):
            audience=name if parts is scoped else "all"
            if audience:
                add("deadline",{"audience":audience,"date":part["deadline"],
                                "time":detail.get("deadline_time"),"relative_rule":None})
            else: issues.append("deadline:missing_scope")
        elif part.get("deadline_conflicts"):
            issues.append("deadline:native_conflict")
        else: issues.append("deadline:missing_native_deadline")
        if not name:
            issues.append("profile:unresolved")
            continue
        access=doc.get("external_access")
        if explicit(access) and access.get("value") in ACCESS:
            add("access",{"profile":name,"category":ACCESS[access["value"]]})
        elif explicit(access):
            issues.append("access:unmapped_or_conflicting")
        preferred=doc.get("preferred_experience")
        if explicit(preferred) and isinstance(preferred.get("value"),str):
            add("requirements",{"profile":name,"obligation":"preferred","requirement":preferred["value"]})
        # The baseline extract_evidence signals do not prove obligation or
        # logical alternatives; mapping them as mandatory would add facts.
        if any(k in doc for k in ("degree","register","specialization","experience",
                                   "degree_scope","registration_seniority","vat_requirement")):
            issues.append("requirements:unscoped_native_evidence")
        for unit,items in (("hour",part.get("hourly_rates",[])),
                           ("total",detail.get("totals",[])),("year",detail.get("annual",[]))):
            for item in items:
                if not explicit(item) or item.get("currency","EUR")!="EUR":
                    issues.append("compensation:unverified_native_item")
                    continue
                b=basis(item)
                if b is None:
                    issues.append("compensation:unsupported_basis")
                    continue
                try: amount=format(Decimal(str(item["amount"])),"f")
                except (ArithmeticError,KeyError,ValueError):
                    issues.append("compensation:invalid_amount")
                    continue
                ceiling=item.get("kind")=="massimo" or item.get("maximum") is True
                add("compensation",{"profile":name,"amount_eur":None if ceiling else amount,
                                    "maximum_eur":amount if ceiling else None,"unit":unit,"basis":b})
        # No calculated_totals are copied as declared compensation.
        for key,number,unit in (("months","months","months"),("durations","hours","hours"),
                                 ("weekly","hours","hours/week")):
            for item in detail.get(key,[]):
                if not explicit(item) or type(item.get(number)) is not int or item[number]<=0:
                    issues.append("duration:invalid_native_item")
                    continue
                prefix="max " if item.get("maximum") else "min " if item.get("minimum") else ""
                add("duration",{"profile":name,"duration":f"{prefix}{item[number]} {unit}"})
    return {"id":prediction["id"],"fields":fields,"adapter_issues":sorted(set(issues))}
