"""PIB phase 7: bounded, local, advisory hybrid. No catalog authority."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from threading import Lock
from semantic import passages, REVIEW_MARGIN, E5_LIMIT
from supervised_model import features, fit, training_rows

ROOT=Path(__file__).resolve().parent
TRAINING_BLOB="77dea626bfdc7eca87780c5130bf941ec2723ac1"
POLICY="hybrid-1"
NB_MARGIN=0.10
MIN_HITS=8
MIN_COVERAGE=0.15

def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()

def load_training():
    # Fixed allowlist and immutable blob; no arbitrary dataset, holdout or feedback input.
    path=ROOT/"supervised/reviews.json"
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("Unsafe training path")
    data=path.read_bytes()
    if git_blob(data)!=TRAINING_BLOB:
        raise ValueError("Training archive changed; explicit candidate revision required")
    rows=training_rows(json.loads(data))
    if any(not r["id"].startswith("review-") for r in rows):
        raise ValueError("Unexpected training identifier")
    return rows

def nb_signal(model,text):
    counts,vocab,totals=model
    f=features(text)
    matched=sum(n for w,n in f.items() if w in vocab)
    coverage=matched/max(1,sum(f.values()))
    if matched<MIN_HITS or coverage<MIN_COVERAGE:
        return None
    # Mean log-likelihood ratio; balanced priors and family weighting in fit().
    score=math.fsum(n*(math.log((counts[True][w]+1)/totals[True])-
                       math.log((counts[False][w]+1)/totals[False]))
                    for w,n in sorted(f.items()) if w in vocab)/matched
    return {"margin":round(score,6),"coverage":round(coverage,6),"matched":matched}

def vote(value,threshold):
    if value is None:
        return "abstain"
    if value>=threshold:
        return "positive"
    if value<=-threshold:
        return "negative"
    return "neutral"

def combine(nb,e5):
    n=vote(nb,NB_MARGIN)
    s=vote(e5,REVIEW_MARGIN)
    return {"nb_vote":n,"e5_vote":s,"conflict":{n,s}=={"positive","negative"},
            "review_recommended":"positive" in (n,s)}

def review_sort_key(row):
    # Preserve the priority of existing E5-positive review entries.
    margin=row.get("margin")
    return (0 if margin is not None and margin>=REVIEW_MARGIN else 1,
            -(margin if margin is not None else -1),row["url"])

class HybridAssessor:
    def __init__(self,model,semantic=None,maximum=E5_LIMIT):
        self.model=model
        self.semantic=semantic
        self.maximum=max(0,min(maximum,E5_LIMIT))
        self.scored=0
        self.positive=0
        self.needs_review=0
        self.error=None
        self.nb_errors=0
        self.e5_errors=0
        self.lock=Lock()

    def assess(self,title,body,matched=False):
        sections=passages(body)
        if not sections:
            return None
        with self.lock:
            if self.scored>=self.maximum:
                return None
            self.scored+=1
            nb=None
            nb_passage=None
            try:
                for excerpt in sections:
                    candidate=nb_signal(self.model,title[:180]+" "+excerpt)
                    if candidate and (nb is None or candidate["margin"]>nb["margin"]):
                        nb,nb_passage=candidate,excerpt
            except Exception:
                self.nb_errors+=1
                nb,nb_passage=None,None
            sem=None
            if self.semantic:
                try:
                    sem=self.semantic.assess(title,body,matched)
                    if self.semantic.error:
                        self.e5_errors+=1
                    if sem and (not math.isfinite(sem["margin"]) or sem["passage"] not in sections):
                        raise ValueError("Invalid semantic evidence")
                except Exception:
                    self.e5_errors+=1
                    sem=None
            e5=sem["margin"] if sem else None
            nm=nb["margin"] if nb else None
            decision=combine(nm,e5)
            if decision["review_recommended"]:
                self.positive+=1
                self.needs_review+=int(not matched)
            if not nb and not sem:
                return None
            # E5-positive evidence first; NB-only evidence must be verbatim too.
            excerpt=sem["passage"] if sem and (e5>=REVIEW_MARGIN or nb is None) else nb_passage
            return {"margin":e5,"passage":excerpt,"review_recommended":decision["review_recommended"],
                    "hybrid":{"policy":POLICY,**decision,"nb":nb,
                              "e5_margin":e5,"catalog_authority":False}}

    def summary(self):
        return {"policy":POLICY,"training_blob":TRAINING_BLOB,"budget":self.maximum,
                "nb_errors":self.nb_errors,"e5_errors":self.e5_errors,
                "e5_available":self.semantic is not None,"catalog_authority":False}
