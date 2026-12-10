"""Bounded local multi-view PDF extraction; no labels, URLs, network or model inference."""
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unicodedata
from pypdf import PdfReader

MAX_PAGES=80
MAX_BYTES=12*1024*1024
MAX_VIEW_CHARS=1_000_000
MIN_PAGE_CHARS=30

def normalized(text):
    return " ".join(re.findall(r"\w+",unicodedata.normalize("NFKC",text).casefold()))

def quality(text):
    words=normalized(text)
    return len(words)

def usable(text):
    return quality(text)>=MIN_PAGE_CHARS

def split_pages(text):
    parts=text.split("\f")
    if len(parts)>1 and not parts[-1].strip():
        parts.pop()
    return parts

def poppler(path, mode):
    result=subprocess.run(["pdftotext","-f","1","-l",str(MAX_PAGES),mode,str(path),"-"],
                          capture_output=True,check=True,timeout=15)
    if len(result.stdout)>MAX_VIEW_CHARS*4:
        raise ValueError("PDF text limit")
    return split_pages(result.stdout.decode("utf-8","replace"))

def printed_totals(text):
    # Explicit page footer/header only, not dates or ordinary ratios.
    return [(int(m.group(1)),int(m.group(2))) for m in re.finditer(
        r"(?im)^\s*(?:pagina|page)\s+(\d{1,4})\s*(?:di|of|/)\s*(\d{1,4})\s*$",text)]

@dataclass
class Page:
    number:int
    views:dict=field(default_factory=dict)
    selected:str=""
    flags:list=field(default_factory=list)

    @property
    def text(self):
        return self.views.get(self.selected,"")

@dataclass
class Extraction:
    pages:list=field(default_factory=list)
    flags:list=field(default_factory=list)
    declared_pages:int|None=None

    @property
    def text(self):
        return "\f".join(p.text for p in self.pages)

    def alternatives(self):
        """Yield page-provenanced distinct alternative text, never concatenate views."""
        for page in self.pages:
            selected=normalized(page.text)
            for engine,text in page.views.items():
                if engine!=page.selected and text.strip() and normalized(text)!=selected:
                    yield {"page":page.number,"engine":engine,"text":text}

    def metadata(self):
        # No original text or extracted content in diagnostics.
        return {"declared_pages":self.declared_pages,"processed_pages":len(self.pages),
                "flags":self.flags,"pages":[{"page":p.number,"selected":p.selected,
                "flags":p.flags,"view_chars":{k:len(v) for k,v in p.views.items()}} for p in self.pages],
                "complete_verified":False}

def sparse_raster_page(reader,index,page):
    """Short text overlay on a large raster sheet; metadata only."""
    if reader is None or index>=len(reader.pages) or max((quality(t) for t in page.views.values()),default=0)>450:
        return False
    try:
        resources=reader.pages[index].get("/Resources")
        if not resources:return False
        objects=resources.get_object().get("/XObject")
        if not objects:return False
        for ref in list(objects.get_object().values())[:40]:
            item=ref.get_object()
            if item.get("/Subtype")=="/Image" and int(item.get("/Width",0))>=1000 and int(item.get("/Height",0))>=1000:
                return True
    except Exception:
        return False
    return False

def choose_page(page):
    # Preserve physical layout whenever adequate. Do not mix alternative views
    # or choose a view using expected evidence / downstream classifications.
    if "sparse_raster_text" in page.flags and quality(page.views.get("ocr",""))>=max(300,2*max((quality(v) for k,v in page.views.items() if k!="ocr"),default=0)):
        return "ocr"
    if usable(page.views.get("layout","")):
        return "layout"
    order=("layout","raw","pypdf","ocr")
    existing=[k for k in order if k in page.views]
    return max(existing,key=lambda k:quality(page.views[k]),default="")

def extract_pdf(data,ocr=None,*,ocr_pages=None,extended=False):
    if len(data)>MAX_BYTES:
        raise ValueError("PDF exceeds size limit")
    result=Extraction()
    if not data.startswith(b"%PDF-"):
        result.flags.append("invalid_pdf_header")
        return result
    if b"%%EOF" not in data[-4096:]:
        result.flags.append("eof_not_found_near_end")
    reader=None
    try:
        reader=PdfReader(BytesIO(data),strict=False)
        result.declared_pages=len(reader.pages)
        if result.declared_pages>MAX_PAGES:
            result.flags.append("page_limit")
    except Exception:
        result.flags.append("page_count_unverified")
        reader=None
    extracted={}
    with TemporaryDirectory() as work:
        path=Path(work)/"notice.pdf"
        path.write_bytes(data)
        for key,mode in (("layout","-layout"),("raw","-raw")):
            try:
                extracted[key]=poppler(path,mode)
            except (OSError,ValueError,subprocess.SubprocessError):
                result.flags.append(key+"_unavailable")
    counts=[len(v) for v in extracted.values()]
    if result.declared_pages is not None:
        counts.append(min(result.declared_pages,MAX_PAGES))
    if counts and len(set(counts))>1:
        result.flags.append("page_count_mismatch")
    n=min(MAX_PAGES,max(counts,default=0))
    missing=[]
    for i in range(n):
        page=Page(i+1)
        for key,values in extracted.items():
            if i<len(values):
                page.views[key]=values[i]
        layout=page.views.get("layout","")
        raw=page.views.get("raw","")
        if normalized(layout)!=normalized(raw) and layout.strip() and raw.strip():
            page.flags.append("text_order_or_content_disagreement")
        if re.search(r"\S[ \t]{3,}\S",layout):
            page.flags.append("possible_table_or_columns")
        if reader is not None and (not usable(layout) or "text_order_or_content_disagreement" in page.flags):
            try:
                if i<result.declared_pages:
                    value=reader.pages[i].extract_text() or ""
                    if len(value)<=MAX_VIEW_CHARS:
                        page.views["pypdf"]=value
                    else:
                        page.flags.append("pypdf_text_limit")
            except Exception:
                page.flags.append("pypdf_page_error")
        if sparse_raster_page(reader,i,page):
            page.flags.append("sparse_raster_text")
        page.selected=choose_page(page)
        if not usable(page.text) or "sparse_raster_text" in page.flags:
            missing.append(i+1)
        result.pages.append(page)
    if missing:
        requested=missing[:16 if extended else 3]
        if ocr_pages is not None:
            try:
                output=ocr_pages(data,requested) or {}
                for number in requested:
                    value=output.get(number,"")
                    if isinstance(value,str) and value.strip() and len(value)<=MAX_VIEW_CHARS:
                        result.pages[number-1].views["ocr"]=value
            except Exception:
                result.flags.append("ocr_error")
        elif ocr is not None and any(number<= (16 if extended else 3) for number in missing):
            # Legacy callback only renders the first N pages. Never reassign
            # page 1 text to a later missing page.
            try:
                for i,value in enumerate(split_pages(ocr(data) or "")[:n]):
                    if i+1 in missing and value.strip() and len(value)<=MAX_VIEW_CHARS:
                        result.pages[i].views["ocr"]=value
            except Exception:
                result.flags.append("ocr_error")
        for number in missing:
            page=result.pages[number-1]
            page.selected=choose_page(page)
            if "sparse_raster_text" in page.flags and page.selected!="ocr":
                page.flags.append("sparse_raster_unresolved")
            if not usable(page.text):
                page.flags.append("low_text_unresolved")
            elif page.selected=="ocr":
                page.flags.append("ocr_recovered")
    for page in result.pages:
        for index,total in printed_totals(page.text):
            if total>n or index>n:
                result.flags.append("printed_page_count_mismatch")
                break
    if any("low_text_unresolved" in p.flags or "sparse_raster_unresolved" in p.flags for p in result.pages):
        result.flags.append("unresolved_pages")
    result.flags=list(dict.fromkeys(result.flags))
    return result
