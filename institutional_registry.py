"""Public Indice PA directory. Only institutional websites and school codes are used."""
from collections import defaultdict
from io import BytesIO
import re

from openpyxl import load_workbook
import requests

IPA_DATASET = (
    'https://indicepa.gov.it/ipa-dati/dataset/5baa3eb8-266e-455a-8de8-b1f434c279b2/'
    'resource/d09adf99-dc10-4349-8c53-27b1e5aa97b6/download/enti.xlsx'
)
CAMPANIA_ISTAT = ('061', '062', '063', '064', '065')
LAZIO_ISTAT = ('056','057','058','059','060')
MAX_DATASET_BYTES = 12 * 1024 * 1024


def ipa_school_sites(content, normalize_url, province_prefixes=CAMPANIA_ISTAT):
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    matches = defaultdict(dict)
    try:
        rows = workbook.active.values
        headers = {str(value).strip().lower(): i for i, value in enumerate(next(rows, ()))}
        columns = ('codice_categoria', 'codice_miur', 'codice_comune_istat', 'sito_istituzionale')
        if not all(name in headers for name in columns):
            raise ValueError('Tracciato Indice PA non riconosciuto')
        indices = [headers[name] for name in columns]
        for row in rows:
            category, codes, municipality, address = (row[i] for i in indices)
            if category != 'L33' or not str(municipality).zfill(6).startswith(province_prefixes):
                continue
            url = normalize_url(str(address or ''))
            if not url:
                continue
            for code in re.findall(r'(?<![A-Z0-9])[A-Z0-9]{10}(?![A-Z0-9])', str(codes or '').upper()):
                # Multiple records with the same code and conflicting websites are ambiguous.
                key = re.sub(r'^https?://(?:www\.)?', '', url).rstrip('/')
                existing = matches[code].get(key)
                if not existing or url.startswith('https://'):
                    matches[code][key] = url
    finally:
        workbook.close()
    if not matches:
        raise ValueError('Indice PA non contiene siti scolastici associabili nelle province richieste')
    return {code: next(iter(urls.values())) for code, urls in matches.items() if len(urls) == 1}


def fetch_ipa_school_sites(normalize_url):
    content = bytearray()
    with requests.get(IPA_DATASET, timeout=(8, 35), stream=True) as response:
        response.raise_for_status()
        for chunk in response.iter_content(64 * 1024):
            content.extend(chunk)
            if len(content) > MAX_DATASET_BYTES:
                raise ValueError('Dataset Indice PA troppo grande')
    return ipa_school_sites(content, normalize_url, CAMPANIA_ISTAT+LAZIO_ISTAT)
