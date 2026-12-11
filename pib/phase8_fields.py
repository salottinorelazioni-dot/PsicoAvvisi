"""Score normalized field sets; never infer predictions from expected answers.

Pure comparator. No real corpus access or automatic normalization of native rows.
The upstream adapter must provide normalized predictions without ground truth.
"""
from collections import Counter
from datetime import date,timedelta
from decimal import Decimal
import re
import unicodedata
from pib.private_fields import FIELDS,validate_value

def canonical_text(s):
    return " ".join(unicodedata.normalize("NFKC",s).casefold().split())

def normalize(field, value):
    v=dict(value)
    # Both gold and predicted deadline must express the same end-of-day instant.
    if field=="deadline" and v.get("time")=="24:00":
        if not v.get("date"):
            raise ValueError("24:00 without absolute date is not normalized")
        v["date"]=(date.fromisoformat(v["date"])+timedelta(days=1)).isoformat()
        v["time"]="00:00"
    validate_value(field,v)
    for k,val in v.items():
        if isinstance(val,str):
            if k in ("amount_eur","maximum_eur"):
                v[k]=format(Decimal(val).normalize(),"f")
            else:
                v[k]=canonical_text(val)
    return tuple(sorted(v.items()))

def normalized_set(field,values):
    if not isinstance(values,list):
        raise ValueError("Values must be a list")
    result={normalize(field,v) for v in values}
    if len(result)!=len(values):
        raise ValueError("Duplicate normalized values")
    return result

def field_score(truth,predictions,confirmed,expected_class):
    """truth: frozen annotation rows; predictions: independently normalized maps.

    Missing or unsupported predictions count as missing for present fields.
    For positive acts, failure to enter the catalogue also fails professional
    fields. Act type and explicitly applicable negative fields are evaluated
    separately, even when the negative is correctly excluded. Do not equate missing with successful abstention.
    A nonempty prediction for absent/non-applicable truth is spurious.
    """
    t={}
    for row in truth:
        cid=row["id"]
        if cid in t or set(row["fields"])!=set(FIELDS):
            raise ValueError("Invalid truth coverage")
        t[cid]=row
    p={}
    for row in predictions:
        cid=row["id"]
        if cid in p or cid not in t or set(row["fields"])-set(FIELDS):
            raise ValueError("Invalid prediction coverage")
        p[cid]=row["fields"]
    if set(confirmed)-set(t) or any(type(v) is not bool for v in confirmed.values()):
        raise ValueError("Invalid confirmation map")
    if set(expected_class)!=set(t) or any(type(v) is not bool for v in expected_class.values()):
        raise ValueError("Invalid expected classification map")
    counts={f:Counter() for f in FIELDS}
    for cid,row in t.items():
        for f,gold in row["fields"].items():
            c=counts[f]
            c["documents"]+=1
            state=gold["state"]
            if state not in ("present","absent","not_applicable","ambiguous"):
                raise ValueError("Unreviewed field")
            actual=normalized_set(f,p.get(cid,{}).get(f,[]))
            c[state]+=1
            if state=="present":
                wanted=normalized_set(f,[i["value"] for i in gold["items"]])
                if not wanted:
                    raise ValueError("Empty present truth")
                if expected_class[cid] and f!="act" and not confirmed.get(cid,False):
                    c["unconfirmed_present"]+=1
                    actual=set()
                hit=len(wanted&actual)
                c["expected_items"]+=len(wanted)
                c["predicted_items"]+=len(actual)
                c["matched_items"]+=hit
                c["missing_items"]+=len(wanted-actual)
                c["extra_items"]+=len(actual-wanted)
                c["exact_documents"]+=int(wanted==actual)
                if confirmed.get(cid,False):
                    c["confirmed_present"]+=1
                    c["confirmed_exact"]+=int(wanted==actual)
            elif state in ("absent","not_applicable"):
                if gold["items"]:
                    raise ValueError("Invalid empty-state truth")
                c["spurious_documents"]+=int(bool(actual))
                c["spurious_items"]+=len(actual)
            else:
                c["ambiguous_asserted"]+=int(bool(actual))
    def ratio(a,b):return a/b if b else None
    return {f:{**dict(c),
        "exact_accuracy":ratio(c["exact_documents"],c["present"]),
        "conditional_exact_accuracy":ratio(c["confirmed_exact"],c["confirmed_present"]),
        "item_recall":ratio(c["matched_items"],c["expected_items"]),
        "item_precision":ratio(c["matched_items"],c["predicted_items"]),
        "spurious_rate":ratio(c["spurious_documents"],c["absent"]+c["not_applicable"])}
        for f,c in counts.items()}
