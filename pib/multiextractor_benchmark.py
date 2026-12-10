"""Development-only synthetic PDF benchmark. Never reads holdout files or real notices."""
import json
from io import BytesIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time
from pypdf import PdfReader
from pypdf.errors import PyPdfError
from multi_pdf import extract_pdf,normalized
from acquisition import ocr_pdf,ocr_pdf_pages

def pdf_text(data, ocr, extended=False):
    with TemporaryDirectory() as work:
        source=Path(work)/'notice.pdf'
        source.write_bytes(data)
        try:
            result=subprocess.run(
                ['pdftotext','-f','1','-l','80','-layout',str(source),'-'],
                capture_output=True,check=True,timeout=15,
            )
            text=result.stdout.decode('utf-8','replace')
        except (OSError,subprocess.SubprocessError):
            text=''
    if len(text.strip()) < 80:
        try:
            reader=PdfReader(BytesIO(data))
            fallback='\n'.join(page.extract_text() or '' for page in reader.pages[:80])
            if len(fallback.strip())>len(text.strip()):
                text=fallback
        except (PyPdfError,ValueError,TypeError,KeyError,AttributeError):
            pass
    pages=text.split('\f')
    blank_majority=sum(len(page.strip())<30 for page in pages)>len(pages)//2
    if len(text.strip()) < 80 or (extended and blank_majority):
        ocr_text=ocr(data)
        if len(ocr_text.strip())>len(text.strip()):
            text='\n'.join(filter(None,(text.split('\f',1)[0].strip(),ocr_text))) if extended else ocr_text
    return text



def fixtures():
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    from PIL import Image,ImageDraw,ImageFont
    def build(draw):
        data=BytesIO()
        c=canvas.Canvas(data,pagesize=(595,842))
        draw(c)
        c.save()
        return data.getvalue()
    def ordinary(c):
        c.drawString(40,770,"Avviso pubblico di selezione professionista esterno.")
        c.drawString(40,745,"Presentare domanda entro il 20/01/2027.")
        c.showPage()
    def columns(c):
        c.drawString(40,770,"Requisito obbligatorio")
        c.drawString(40,745,"Laurea magistrale")
        c.drawString(40,725,"in Psicologia")
        c.drawString(320,745,"Compenso complessivo")
        c.drawString(320,725,"Euro 2400")
        c.showPage()
    def mixed(c):
        ordinary(c)
        for _ in range(3):
            c.drawString(40,770,"Condizioni amministrative e documenti da allegare alla domanda.")
            c.showPage()
        image=Image.new("RGB",(1500,650),"white")
        draw=ImageDraw.Draw(image)
        font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",48)
        draw.text((40,60),"Scadenza definitiva: 15/02/2027",font=font,fill="black")
        draw.text((40,155),"Iscrizione obbligatoria all'Albo",font=font,fill="black")
        c.drawImage(ImageReader(image),30,450,width=535,height=232)
        c.showPage()
    def missing(c):
        c.drawString(40,770,"Avviso pubblico per la selezione di un professionista.")
        c.drawString(40,40,"Pagina 1 di 2")
        c.showPage()
    return [("D001","ordinary",build(ordinary),["20/01/2027"]),
            ("D002","columns",build(columns),["Laurea magistrale in Psicologia","Euro 2400"]),
            ("D003","mixed_late_scan",build(mixed),["15/02/2027","Iscrizione obbligatoria"]),
            ("D004","printed_count",build(missing),["Avviso pubblico"])]

def main():
    rows=[]
    for cid,kind,data,expected in fixtures():
        start=time.monotonic()
        old=pdf_text(data,ocr_pdf)
        old_seconds=time.monotonic()-start
        start=time.monotonic()
        new=extract_pdf(data,ocr_pdf,ocr_pages=ocr_pdf_pages)
        new_seconds=time.monotonic()-start
        rows.append({"id":cid,"kind":kind,"expected_fields":len(expected),
                     "legacy_fields":sum(normalized(x) in normalized(old) for x in expected),
                     "primary_fields":sum(normalized(x) in normalized(new.text) for x in expected),
                     "available_in_any_view":sum(any(normalized(x) in normalized(v)
                       for p in new.pages for v in p.views.values()) for x in expected),
                     "legacy_seconds":round(old_seconds,3),"hybrid_seconds":round(new_seconds,3),
                     "quality":new.metadata()})
    report={"role":"synthetic_development_only","cases":rows,
            "legacy_fields":sum(r["legacy_fields"] for r in rows),
            "primary_fields":sum(r["primary_fields"] for r in rows),
            "available_in_any_view":sum(r["available_in_any_view"] for r in rows),
            "expected_fields":sum(r["expected_fields"] for r in rows),
            "holdout_read":False,"classification_executed":False,"production_enabled":False}
    print(json.dumps(report,indent=2))
    assert rows[2]["primary_fields"]==2, "late scan OCR did not recover both fields"
    assert "printed_page_count_mismatch" in rows[3]["quality"]["flags"]
    assert rows[1]["available_in_any_view"]==2, "column alternative lost evidence"
    assert "possible_table_or_columns" in rows[1]["quality"]["pages"][0]["flags"]
    assert all(r["primary_fields"]>=r["legacy_fields"] for r in rows)
    assert report["primary_fields"]>report["legacy_fields"]

if __name__=="__main__":
    main()
