"""Conservative source memory, persisted as metadata only.
No stored document body, cookies, credentials, query strings or URLs.
An immutable HTTP response may be reused only for an already verified expired
single-document notice; all active/unknown notices and listings stay daily.
"""
from datetime import date
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json,re,time
from urllib.parse import urlsplit

STATE_KEY="__source_memory_v1__"
VERSION=1
MAX_RECORDS=128
MAX_FRESH_SECONDS=48*3600
HASH=re.compile(r"^[0-9a-f]{64}$")
ETAG=re.compile(r'^"[!#-~]{1,250}"$')

def digest(value):
    return sha256(value.encode("utf-8")).hexdigest()

def config_key(source):
    return digest(json.dumps(source,sort_keys=True,ensure_ascii=False,separators=(",",":")))

def timestamp(value):
    try:
        dt=parsedate_to_datetime(value)
        return dt.timestamp() if dt.tzinfo else None
    except (ValueError,TypeError,OverflowError):
        return None

def freshness(headers,now):
    # Explicit public immutable responses only, not heuristic freshness.
    if headers.get("Set-Cookie") or headers.get("Vary") or headers.get("Pragma"):
        return None
    directives=[x.strip().lower() for x in headers.get("Cache-Control","").split(",")]
    if not {"public","immutable"}<=set(directives):
        return None
    if any(x.split("=")[0].strip() in {"no-cache","no-store","private","must-revalidate","proxy-revalidate"} for x in directives):
        return None
    maxages=[x for x in directives if x.startswith("max-age=")]
    if len(maxages)!=1 or not re.fullmatch(r"max-age=\d{1,10}",maxages[0]):
        return None
    raw_age=headers.get("Age","0")
    server_date=timestamp(headers.get("Date"))
    if not raw_age.isdecimal() or server_date is None or server_date>now+60:
        return None
    age=max(int(raw_age),max(0,now-server_date))
    remaining=min(MAX_FRESH_SECONDS,int(maxages[0].split("=")[1])-age)
    return int(now+remaining) if remaining>0 else None

def retry_deadline(headers,now):
    raw=headers.get("Retry-After","").strip()
    if re.fullmatch(r"\d{1,10}",raw):
        target=now+int(raw)
    else:
        target=timestamp(raw)
    return int(target) if target is not None and target>now else None

class MemoryDeferred(RuntimeError):
    pass

class SourceMemory:
    def __init__(self,source,state=None,*,now=None):
        self.now=int(time.time() if now is None else now)
        self.identity=config_key(source)
        self.records={}
        self.profile=None
        if not isinstance(state,dict) or state.get("version")!=VERSION or state.get("config")!=self.identity:
            return
        if not isinstance(state.get("records"),dict):
            return
        for key,value in list(state["records"].items())[:MAX_RECORDS]:
            if not isinstance(key,str) or not HASH.fullmatch(key) or not isinstance(value,dict):
                continue
            checked=value.get("checked_at")
            if type(checked) is not int or checked>self.now or checked<0:
                continue
            item={"checked_at":checked}
            until=value.get("fresh_until")
            if (type(until) is int and checked<until<=checked+MAX_FRESH_SECONDS and until>self.now
                    and isinstance(value.get("sha256"),str) and HASH.fullmatch(value["sha256"])
                    and isinstance(value.get("etag_sha256"),str) and HASH.fullmatch(value["etag_sha256"])):
                item.update(fresh_until=until,sha256=value["sha256"],etag_sha256=value["etag_sha256"])
            retry=value.get("retry_until")
            if type(retry) is int and retry>self.now and value.get("http_status") in (429,503):
                item.update(retry_until=retry,http_status=value["http_status"])
            if len(item)>1:
                self.records[key]=item

    def before_request(self,url):
        key=digest(url)
        previous=self.records.get(key,{})
        if previous.get("retry_until",0)>self.now:
            raise MemoryDeferred("source_memory_retry_after")
        # A real request invalidates earlier freshness unless confirmed anew.
        self.records.pop(key,None)

    def note_http(self,url,status,headers):
        if status in (429,503):
            until=retry_deadline(headers,self.now)
            if until:
                self.records[digest(url)]={"checked_at":self.now,"retry_until":until,"http_status":status}
                self.trim()

    def remember_pdf(self,url,fingerprint,headers,*,complete):
        p=urlsplit(url)
        validator=headers.get("ETag","")
        until=freshness(headers,self.now)
        if (not complete or not until or p.query or p.fragment or p.username or p.password
                or not p.path.lower().endswith(".pdf") or not ETAG.fullmatch(validator)
                or not HASH.fullmatch(fingerprint)):
            return
        self.records[digest(url)]={"checked_at":self.now,"fresh_until":until,
                                  "sha256":fingerprint,"etag_sha256":digest(validator)}
        self.trim()

    def reusable(self,source,title,url,prior,today,filter_version,*,update=False,exploratory=False):
        if update or exploratory or not prior or config_key(source)!=self.identity:
            return False
        p=urlsplit(url)
        if p.query or p.fragment or not p.path.lower().endswith(".pdf"):
            return False
        record=self.records.get(digest(url),{})
        if record.get("fresh_until",0)<=self.now:
            return False
        deadline=prior.get("deadline")
        try:
            if date.fromisoformat(deadline)>=date.fromisoformat(today):
                return False
        except (ValueError,TypeError):
            return False
        validator=prior.get("document_etag","")
        return bool(
            prior.get("source_id")==source["id"] and prior.get("url")==url
            and prior.get("title")==title[:400] and set(prior.get("documents",[]))=={url}
            and prior.get("primary_document_url")==url
            and prior.get("validity_version")==2 and prior.get("filter_version")==filter_version
            and prior.get("positions_version")==1 and prior.get("deadline_document_read") is True
            and prior.get("deadline_source")==url and prior.get("deadline_evidence")
            and prior.get("recruitment_evidence") and prior.get("compensation_checked")
            and prior.get("status")=="scaduto"
            and not prior.get("smart_validation",{}).get("deadline_review_required")
            and not any(prior.get(k) for k in ("deadline_conflicts","replaced_by","amendment","positions","portal_status","deadline_review","manual_review"))
            and prior.get("primary_hashes")==[record.get("sha256")]
            and isinstance(validator,str) and ETAG.fullmatch(validator)
            and digest(validator)==record.get("etag_sha256")
        )

    def trim(self):
        if len(self.records)>MAX_RECORDS:
            self.records=dict(sorted(self.records.items(),key=lambda item:item[1]["checked_at"],reverse=True)[:MAX_RECORDS])

    def checkpoint(self,profile,status):
        self.trim()
        return {"version":VERSION,"config":self.identity,"profile":profile,
                "last_status":status,"records":self.records.copy()}
