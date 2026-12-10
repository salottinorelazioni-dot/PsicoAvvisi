"""PIB 0.4: offline, frozen independent evaluation. Never downloads notices."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit, parse_qsl, urlencode

ROOT = Path(__file__).resolve().parents[1]
KNOWN = ("supervised/reviews.json", "pib/cases-59-64.json",
         "pib/extraction-cases.json", "validation/semantica-campania-2026-12-09.json",
         "validation/campania-2026-12-09.json", "validation/campania-recente-2026-12-09.json",
         "validation/campania-riferimenti-2026-12-09.json")
TARGET = {True: 50, False: 50}
SHA = re.compile(r"[0-9a-f]{64}")
MIN_TEXT = 250

def digest(data):
    return hashlib.sha256(data).hexdigest()

def norm(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))

def canonical(url):
    p = urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("Invalid source URL")
    return (p.hostname.lower().removeprefix("www."), p.path.rstrip("/"),
            urlencode(sorted((k,v) for k,v in parse_qsl(p.query) if not k.startswith("utm_"))))

def shingles(text):
    words = norm(text).split()
    return set(zip(words, words[1:], words[2:], words[3:], words[4:]))

def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)

def known_index(root=ROOT):
    records = []
    for path in KNOWN:
        obj = json.loads((root/path).read_text(encoding="utf-8"))
        for r in walk(obj):
            urls = [r.get(k) for k in ("source", "url", "document_url", "publication_url")]
            if isinstance(r.get("official"), list):
                urls += r["official"]
            urls = {canonical(u) for u in urls if isinstance(u,str) and u.startswith(("http://","https://"))}
            evidence = r.get("evidence", [])
            body = r.get("body") or (evidence if isinstance(evidence,str) else
                   " ".join(e.get("text","") for e in evidence if isinstance(e,dict)) if isinstance(evidence,list) else "")
            if urls or r.get("title"):
                records.append({"id": r.get("id"), "urls": urls, "hash": r.get("document_sha256"),
                                "group": r.get("leakage_group"), "title": norm(r.get("title") or ""),
                                "shingles": shingles(body) if isinstance(body,str) else set()})
    from pib.development_exclusions import development_metadata
    metadata,_ = development_metadata(root)
    for item in metadata:
        records.append({"id":item["id"],
                        "urls":{canonical(item["value"])} if item["kind"]=="url" else set(),
                        "hash":item["value"] if item["kind"]=="hash" else None,
                        "group":None,"title":"","shingles":set()})
    return records

def local_file(base, relative):
    p = (base/relative).resolve()
    if not p.is_relative_to(base.resolve()) or not p.is_file():
        raise ValueError("Missing or unsafe local file: "+str(relative))
    return p

def read_case(c, base):
    required = ("id","family","procedure","source","kind","expected","document",
                "document_sha256","text","text_sha256","title","evidence","reviewed_on")
    if any(k not in c or c[k] is None or c[k] == "" for k in required) or type(c["expected"]) is not bool:
        raise ValueError("Incomplete case: "+str(c.get("id")))
    if not all(isinstance(c[k],str) for k in required if k != "expected"):
        raise ValueError("Invalid field type")
    if c.get("review_status") != "verified_full_document" or c.get("family_audit") != "checked":
        raise ValueError("Missing full-document/family review: "+c["id"])
    if not all(SHA.fullmatch(c[k]) for k in ("document_sha256","text_sha256")):
        raise ValueError("Invalid SHA-256")
    document = local_file(base,c["document"]).read_bytes()
    text = local_file(base,c["text"]).read_bytes()
    if not document or digest(document) != c["document_sha256"] or digest(text) != c["text_sha256"]:
        raise ValueError("Content hash mismatch: "+c["id"])
    body = text.decode("utf-8")
    if len(norm(body)) < MIN_TEXT or not norm(c["evidence"]) or norm(c["evidence"]) not in norm(body):
        raise ValueError("Missing/insufficient document evidence: "+c["id"])
    return {**c,"body":body,"url_key":canonical(c["source"]),
            "shingles":shingles(body),"title_key":norm(c["title"])}

def overlap(a,b):
    if a.get("id") and a["id"] == b.get("id"):
        return "id"
    if a["url_key"] in b["urls"]:
        return "url"
    if a["document_sha256"] == b.get("hash"):
        return "document_hash"
    if a["family"] == b.get("group"):
        return "family"
    if a["title_key"] and a["title_key"] == b.get("title"):
        return "title"
    left,right = a["shingles"],b["shingles"]
    if min(len(left),len(right)) >= 20 and len(left & right)/min(len(left),len(right)) >= .80:
        return "near_duplicate"
    return None

def audit(manifest, base, known):
    if manifest.get("schema_version") != 1 or manifest.get("role") != "independent_holdout":
        raise ValueError("Invalid manifest role/schema")
    cases = manifest["cases"]
    if not isinstance(cases,list):
        raise ValueError("Cases must be a list")
    if manifest.get("status") not in ("collecting","frozen"):
        raise ValueError("Invalid manifest status")
    counts = Counter()
    seen = []
    errors = []
    for raw in cases:
        c = read_case(raw,base)
        counts[c["expected"]] += 1
        for k in known:
            reason = overlap(c,k)
            if reason:
                errors.append({"case":c["id"],"reason":reason,"known":k["id"]})
        for prior in seen:
            k = {"id":prior["id"],"urls":{prior["url_key"]},"hash":prior["document_sha256"],
                 "title":prior["title_key"],"group":prior["family"],"shingles":prior["shingles"]}
            reason = overlap(c,k)
            if c["procedure"] == prior["procedure"]:
                reason = "same_procedure"
            if reason:
                errors.append({"case":c["id"],"reason":reason,"known":prior["id"]})
        seen.append(c)
    ready = manifest["status"] == "frozen" and counts == TARGET and not errors
    return {"ready":ready,"status":manifest["status"],"positive":counts[True],
            "negative":counts[False],"families":len({c["family"] for c in seen}),
            "overlaps":errors,"production_enabled":False},seen

def metrics(rows,key):
    tp=fp=tn=fn=ap=an=0
    for r in rows:
        y,p=r["expected"],r[key]
        if p is None:
            if y: ap+=1
            else: an+=1
        elif y and p: tp+=1
        elif y: fn+=1
        elif p: fp+=1
        else: tn+=1
    def ratio(a,b): return a/b if b else None
    return {"tp":tp,"fp":fp,"tn":tn,"fn":fn,"abstain_positive":ap,"abstain_negative":an,
            "precision":ratio(tp,tp+fp),"recall":ratio(tp,tp+fn+ap),
            "specificity":ratio(tn,tn+fp+an),"f1":ratio(2*tp,2*tp+fp+fn+ap),
            "coverage":ratio(tp+tn+fp+fn,len(rows))}

def evaluate(cases,root=ROOT,model_dir=None):
    from scanner import title_route, classify_detail
    from supervised_model import fit, predict, training_rows
    archive=json.loads((root/"supervised/reviews.json").read_text(encoding="utf-8"))
    model=fit(training_rows(archive))
    engine=None
    keys=["rules","supervised"]
    if model_dir:
        from semantic import SemanticAssessor, REVIEW_MARGIN
        from pib.semantic_eval import direct_margin
        engine=SemanticAssessor(model_dir,maximum=len(cases))
        keys+=["e5_ungated"]
    rows=[]
    for c in cases:
        title,body=c["title"],c["body"]
        row={"id":c["id"],"family":c["family"],"kind":c["kind"],"expected":c["expected"],
             "rules":bool(title_route(title) and classify_detail(title,body)),
             "supervised":predict(model,title+" "+body)}
        if engine:
            margin=direct_margin(engine,title,body)
            row.update(e5_ungated=margin>=REVIEW_MARGIN,e5_margin=margin)
        rows.append(row)
    return {"cases":rows,"metrics":{k:metrics(rows,k) for k in keys},
            "by_kind":{kind:{k:metrics([r for r in rows if r["kind"]==kind],k) for k in keys}
                       for kind in sorted({r["kind"] for r in rows})}}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",type=Path,default=ROOT/"pib/holdout-manifest.json")
    p.add_argument("--corpus-dir",type=Path,help="Private directory containing the frozen originals and texts")
    p.add_argument("--score",action="store_true")
    p.add_argument("--expected-manifest-sha256")
    p.add_argument("--model-dir",type=Path)
    args=p.parse_args()
    raw=args.manifest.read_bytes()
    report,cases=audit(json.loads(raw),args.corpus_dir or args.manifest.parent,known_index())
    report["manifest_sha256"]=digest(raw)
    report["role"]="independent_holdout"
    if args.score:
        if not report["ready"] or args.expected_manifest_sha256 != report["manifest_sha256"]:
            raise SystemExit("Holdout not ready or frozen manifest digest mismatch; scoring refused")
        report["evaluation"]=evaluate(cases,model_dir=args.model_dir)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if report["overlaps"]:
        raise SystemExit(1)

if __name__=="__main__":
    main()
