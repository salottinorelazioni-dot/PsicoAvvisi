import unittest
from bs4 import BeautifulSoup
from acquisition import portal_kind,public_links,rss_links
class AcquisitionTests(unittest.TestCase):
 def test_nuvola(self): self.assertEqual(portal_kind('https://nuvola.madisoft.it/bacheca-digitale/bacheca/NAIC123456/1/IN_PUBBLICAZIONE/0/show'),'nuvola')
 def test_spaggiari(self): self.assertEqual(portal_kind('https://web.spaggiari.eu/sdg2/AlboOnline/NAII0001'),'spaggiari')
 def test_argo(self): self.assertEqual(portal_kind('https://www.portaleargo.it/albopretorio/online/#/?codice=123'),'argo')
 def test_iframe(self):
  s=BeautifulSoup('<iframe src="https://web.spaggiari.eu/sdg2/AlboOnline/NAII0001"></iframe>','html.parser')
  self.assertEqual(list(public_links(s,'https://example.edu.it/'))[0][0],'Albo pretorio spaggiari')
 def test_rss(self):
  s=BeautifulSoup('<rss><channel><item><title>Avviso psicologo</title><link>https://example.edu.it/a</link></item></channel></rss>','xml')
  self.assertEqual(list(rss_links(s,'https://example.edu.it/')),[('Avviso psicologo','https://example.edu.it/a')])
if __name__=='__main__': unittest.main()


class PublicSchoolBoardConnectorTests(unittest.TestCase):
 def test_tenant_scoped_categories(self):
  from acquisition import board_navigation,BOARD_SECTION_PREFIX
  roots=[
   ('https://nuvola.madisoft.it/bacheca-digitale/bacheca/NAIC123456/7/0/aaa/show',
    'https://nuvola.madisoft.it/bacheca-digitale/bacheca/NAIC123456/7/0/bbb/show',
    'https://nuvola.madisoft.it/bacheca-digitale/bacheca/NAIC654321/7/0/bbb/show'),
   ('https://trasparenza-pa.net/?codcli=SC29079',
    'https://trasparenza-pa.net/?codcli=SC29079&node=995217',
    'https://trasparenza-pa.net/?codcli=SC29080&node=995217'),
   ('https://www.portaleargo.it/albopretorio/online/#/?customerCode=SS12345',
    'https://www.portaleargo.it/albopretorio/online/#/?customerCode=SS12345&category=2',
    'https://www.portaleargo.it/albopretorio/online/#/?customerCode=SS54321&category=2'),
   ('https://web.spaggiari.eu/sdg2/AlboOnline/NAII0001',
    'https://web.spaggiari.eu/sdg2/AlboOnline/NAII0001?category=1',
    'https://web.spaggiari.eu/sdg2/AlboOnline/NAII0002?category=1')]
  for root,target,other in roots:
   with self.subTest(root=root):
    self.assertEqual(board_navigation('Bandi di concorso',root,target),BOARD_SECTION_PREFIX+'Bandi di concorso')
    self.assertIsNone(board_navigation('Bandi di concorso',root,other))
    self.assertIsNone(board_navigation('Accedi',root,target))
    soup=BeautifulSoup(f'<a href="{target}">Bandi di concorso</a>','html.parser')
    self.assertEqual(list(public_links(soup,root)),[(BOARD_SECTION_PREFIX+'Bandi di concorso',target)])
 def test_public_downloads_and_paginated_tenant(self):
  from acquisition import public_attachment,board_navigation
  base='https://trasparenza-pa.net/?codcli=SC29079&node=995217'
  self.assertEqual(portal_kind(base),'trasparenza_pa')
  self.assertFalse(portal_kind('https://trasparenza-pa.net/action/download.php?file_id=1234'))
  self.assertFalse(portal_kind('https://trasparenza-pa.net/?codcli=SC29079&codcli=SC29080'))
  self.assertEqual(board_navigation('Successiva',base,base+'&contentsPage=2'),'Pagina successiva')
  self.assertIsNone(board_navigation('Successiva',base,base.replace('995217','995218')+'&contentsPage=2'))
  self.assertTrue(public_attachment('https://nuvola.madisoft.it/file/api/public-file-preview/NAIC123456/12345678-1234-1234-1234-123456789abc'))
  self.assertFalse(public_attachment('https://other.it/file/api/public-file-preview/NAIC123456/12345678-1234-1234-1234-123456789abc'))
 def test_row_attachment_scope(self):
  from acquisition import school_listing
  base='https://trasparenza-pa.net/?codcli=SC29079&node=995217'
  html='<table><thead><tr><th>Oggetto</th><th>Allegati</th></tr></thead><tbody><tr><td>Avviso selezione psicologo</td><td><a href="/action/download.php?file_id=11">Domanda</a><a href="/action/download.php?file_id=12">Bando</a><a href="https://other.it/bando.pdf">Bando</a></td></tr><tr><td>Altro avviso</td><td><a href="/action/download.php?file_id=21">File A</a><a href="/action/download.php?file_id=22">File B</a></td></tr></tbody></table>'
  links,files=school_listing(BeautifulSoup(html,'html.parser'),base)
  principal='https://trasparenza-pa.net/action/download.php?file_id=12'
  self.assertEqual(links,[('Avviso selezione psicologo',principal)])
  self.assertEqual(files[principal],['https://trasparenza-pa.net/action/download.php?file_id=11',principal])
 def test_scan_follows_published_category_under_existing_limit(self):
  from scanner import Crawler
  base='https://trasparenza-pa.net/?codcli=SC29079'
  category=base+'&node=995217'
  detail='https://trasparenza-pa.net/action/download.php?file_id=12'
  title='Avviso selezione psicologo'
  c=Crawler(24)
  self.addCleanup(c.session.close)
  seen=[]
  def fetch(url,**kwargs):
   seen.append(url)
   links=[('Sezione albo: Bandi di concorso',category)] if url==base else [(title,detail)] if url==category else []
   return ('pdf' if url==detail else 'html','',links,url)
  c.get=fetch
  _,diag=c.scan(dict(id='sc',name='Scuola',province='NA',sector='Scuole',url=base))
  self.assertEqual(seen,[base,category,detail])
  self.assertEqual((diag['pages'],diag['details']),(2,1))
  self.assertEqual(diag['acquisition']['board_section_queued'],1)
