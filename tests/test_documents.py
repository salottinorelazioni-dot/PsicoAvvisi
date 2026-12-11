from io import BytesIO
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from bs4 import BeautifulSoup
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from acquisition import school_listing, load_robots
from dedup import notice_id
from documents import MAX_ARCHIVE_MEMBERS, extract_document, looks_like_attachment
from scanner import Crawler, FILTER_VERSION


TEXT='Avviso di selezione per psicologo. Presentare la domanda entro il 20/01/2027.'


def package(entries):
    data=BytesIO()
    with ZipFile(data,'w') as archive:
        for name,value in entries.items():
            archive.writestr(name,value)
    return data.getvalue()


def docx():
    xml=f'''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
      <w:body><w:p><w:r><w:t>{TEXT}</w:t></w:r></w:p></w:body></w:document>'''
    return package({'word/document.xml':xml})


def pdf():
    writer=PdfWriter()
    page=writer.add_blank_page(width=612,height=792)
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),
                           NameObject('/BaseFont'):NameObject('/Helvetica')})
    page[NameObject('/Resources')]=DictionaryObject({
        NameObject('/Font'):DictionaryObject({NameObject('/F1'):font}),
    })
    content=DecodedStreamObject()
    content.set_data(f'BT /F1 14 Tf 50 700 Td ({TEXT}) Tj ET'.encode())
    page[NameObject('/Contents')]=writer._add_object(content)
    data=BytesIO()
    writer.write(data)
    return data.getvalue()


class AttachmentTests(unittest.TestCase):
    def test_extract_docx_and_zip(self):
        no_ocr=Mock(return_value='')
        self.assertEqual(extract_document(docx(),'bando.docx','',no_ocr),('docx',TEXT))
        zipped=package({'../../never-written.docx':docx(),'other.exe':b'ignored'})
        self.assertEqual(extract_document(zipped,'avviso.zip','',no_ocr),('zip',TEXT))
        no_ocr.assert_not_called()

    def test_pdf_text_keeps_deadline(self):
        kind,text=extract_document(pdf(),'avviso.pdf','application/pdf',lambda data:'')
        self.assertEqual(kind,'pdf')
        self.assertIn('20/01/2027',text)

    def test_zip_owned_limits_and_file_patterns(self):
        zipped=package({f'bando{number}.docx':docx() for number in range(MAX_ARCHIVE_MEMBERS+1)})
        with self.assertRaisesRegex(ValueError,'limiti'):
            extract_document(zipped,'avviso.zip','',lambda data:'')
        self.assertTrue(looks_like_attachment('https://x.it/get?file=bando.pdf.p7m'))
        self.assertFalse(looks_like_attachment('https://x.it/get/bandopdf'))

    @unittest.skipUnless(shutil.which('openssl'),'OpenSSL non installato')
    def test_signed_docx_from_real_cms_envelope(self):
        with TemporaryDirectory() as work:
            folder=Path(work)
            (folder/'bando.docx').write_bytes(docx())
            subprocess.run(
                ['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout','key.pem',
                 '-out','cert.pem','-days','1','-subj','/CN=Test locale'],
                cwd=folder,check=True,capture_output=True,timeout=10,
            )
            subprocess.run(
                ['openssl','cms','-sign','-binary','-nodetach','-in','bando.docx','-signer','cert.pem',
                 '-inkey','key.pem','-outform','DER','-out','bando.docx.p7m'],
                cwd=folder,check=True,capture_output=True,timeout=10,
            )
            self.assertEqual(extract_document((folder/'bando.docx.p7m').read_bytes(),
                                               'bando.docx.p7m','',lambda data:''),('docx',TEXT))

    def test_conditional_document_is_reused_only_for_same_notice(self):
        link='https://school.example.it/bando.docx'
        base='https://school.example.it/'
        source={'id':'school','name':'Scuola','province':'Napoli','sector':'Scuole','url':base}
        title='Avviso selezione psicologo'
        key=notice_id('school',link)
        row={'id':key,'source_id':'school','url':link,'title':title,'document_etag':'"identico"',
             'compensation_checked':True,'filter_version':FILTER_VERSION,'positions_version':1,'documents':[link],
             'smart_validator_version':__import__('smart_validator').VERSION}
        crawler=Crawler()
        self.addCleanup(crawler.session.close)
        with patch.object(crawler,'get',side_effect=[
            ('html','',[(title,link)],base),('unchanged','',[],link),
        ]) as network:
            results,_=crawler.scan(source,{key:row})
        self.assertEqual(results,[row])
        network.assert_called_with(link,etag='"identico"')


class PublicListingTests(unittest.TestCase):
    def test_row_title_attaches_only_its_own_downloads_in_each_portal(self):
        markup='''<table>
          <thead><tr><th>Oggetto</th><th>Azioni</th></tr></thead>
          <tbody><tr><td>Avviso selezione psicologo</td><td><a href="/detail/1">Dettaglio</a>
          <a href="/file/uno.docx">Allegato</a></td></tr>
          <tr><td>Un altro oggetto</td><td><a href="/detail/2">Dettaglio</a>
          <a href="/file/due.p7m">Scarica</a></td></tr></tbody>
          </table><nav class="pagination"><a href="?page=2" rel="next">→</a></nav>'''
        for url in (
            'https://web.spaggiari.eu/sdg2/AlboOnline/NA001',
            'https://www.portaleargo.it/albopretorioPF3/frontend/atti.xhtml?codcli=NA001',
            'https://nuvola.madisoft.it/bacheca-digitale/bacheca/NA001',
            'https://www.portaleargo.it/amministrazionetrasparente/online/NA001',
        ):
            with self.subTest(url=url):
                root=url[:url.index('/',8)]
                links,attachments=school_listing(BeautifulSoup(markup,'html.parser'),url)
                self.assertEqual(links[0],('Avviso selezione psicologo',root+'/detail/1'))
                self.assertEqual(attachments[links[0][1]],[root+'/file/uno.docx'])
                self.assertEqual(links[-1][0],'Pagina successiva')

    def test_robot_wildcards_and_crawl_delay(self):
        response=Mock(status_code=200,is_redirect=False,
                      text='User-agent: *\nDisallow: /public/*/private\nCrawl-delay: 4')
        session=Mock()
        session.get.return_value=response
        rules,_,error=load_robots(session,'https://ente.it/robots.txt')
        self.assertEqual(error,'')
        self.assertFalse(rules.can_fetch('https://ente.it/public/albo/private','PsicoAvvisi'))
        self.assertTrue(rules.can_fetch('https://ente.it/public/albo/avviso','PsicoAvvisi'))
        self.assertEqual(rules.crawl_delay('PsicoAvvisi'),4)
