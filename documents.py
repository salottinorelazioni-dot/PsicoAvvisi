"""Bounded text extraction from public notice attachments."""
from io import BytesIO
from pathlib import Path, PurePosixPath
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import unquote
from xml.etree import ElementTree
from zipfile import ZipFile, is_zipfile

from pypdf import PdfReader
from pypdf.errors import PyPdfError

FILE_EXTENSIONS = r'pdf|docx|zip|p7m'
MAX_CONTENT_BYTES = 12 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 12
MAX_ARCHIVE_BYTES = 24 * 1024 * 1024
WORD = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def looks_like_attachment(value):
    return bool(re.search(r'\.(?:' + FILE_EXTENSIONS + r')(?=$|[?&#;/\s])', unquote(value), re.I))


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


def word_text(archive):
    info=archive.getinfo('word/document.xml')
    if info.file_size>MAX_CONTENT_BYTES:
        raise ValueError('Testo DOCX oltre il limite consentito')
    root=ElementTree.fromstring(archive.read(info))
    return '\n'.join(''.join(n.text or '' for n in p.iter(WORD+'t')) for p in root.iter(WORD+'p'))


def extract_signed(data):
    with TemporaryDirectory() as work:
        source=Path(work)/'notice.p7m'
        result=Path(work)/'content'
        source.write_bytes(data)
        encoding='PEM' if data.startswith(b'-----BEGIN') else 'DER'
        subprocess.run(
            ['openssl','cms','-verify','-binary','-noverify','-inform',encoding,'-in',str(source),'-out',str(result)],
            check=True,capture_output=True,timeout=12,
        )
        if result.stat().st_size>MAX_CONTENT_BYTES:
            raise ValueError('Contenuto P7M oltre il limite consentito')
        return result.read_bytes()


def extract_document(data, url, content_type, ocr, nested=False, extended=False):
    """Return kind and text, or None for HTML. Signed envelopes preserve their inner format."""
    if data.startswith(b'%PDF-') or 'application/pdf' in content_type:
        return 'pdf',pdf_text(data,ocr,extended)
    if is_zipfile(BytesIO(data)):
        with ZipFile(BytesIO(data)) as archive:
            if 'word/document.xml' in archive.namelist():
                return 'docx',word_text(archive)
            members=[member for member in archive.infolist()
                     if not member.is_dir() and looks_like_attachment(PurePosixPath(member.filename).name)]
            if nested or len(members)>MAX_ARCHIVE_MEMBERS or sum(m.file_size for m in members)>MAX_ARCHIVE_BYTES:
                raise ValueError('Archivio ZIP oltre i limiti consentiti')
            parts=[]
            for member in members:
                if member.file_size>MAX_CONTENT_BYTES or member.flag_bits & 1:
                    continue
                try:
                    document=extract_document(archive.read(member),member.filename,'',ocr,nested=True)
                except (ValueError,ElementTree.ParseError,subprocess.SubprocessError,RuntimeError, OSError):
                    continue
                if document and document[1].strip():
                    parts.append(document[1])
            return 'zip','\n\n'.join(parts)
    if re.search(r'\.p7m(?:$|[?&#;/])',unquote(url),re.I) or 'pkcs7-mime' in content_type:
        if data.lstrip().startswith((b'<!DOCTYPE',b'<html',b'<!doctype')):
            return None
        payload=extract_signed(data)
        return extract_document(payload,re.sub(r'\.p7m.*$','',url,flags=re.I),'',ocr,nested=True)
    return None
