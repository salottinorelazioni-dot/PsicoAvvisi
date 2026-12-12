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


class NuvolaOriginalTests(unittest.TestCase):
 base='https://nuvola.madisoft.it/bacheca-digitale/bacheca/NAIC123456/7/0/aaa/show'
 detail='https://nuvola.madisoft.it/bacheca-digitale/12/documento/NAIC123456/34'
 file='https://nuvola.madisoft.it/file/api/public-file-preview/NAIC123456/12345678-1234-1234-1234-123456789abc'
 download='https://nuvola.madisoft.it/file/api/public-download-file-from-entity/NAIC123456/12345678-1234-1234-1234-123456789abc'
 other='https://nuvola.madisoft.it/file/api/public-download-file-from-entity/NAIC654321/12345678-1234-1234-1234-123456789abc'
 title='AVVISO PER LA SELEZIONE DI ESPERTO PSICOLOGO'
 def board(self,detail=None,label=None):
  return BeautifulSoup('<table><thead><tr><th>Azioni</th><th>Visualizza</th><th><a>Oggetto</a></th><th>Registro</th></tr>'
    '<tr><th>Ricerca</th><th>Ricerca</th><th><select><option>Uguale</option></select><input></th><th>Registro</th></tr></thead>'
    f'<tbody><tr><td></td><td><a href="{detail or self.detail}" title="Clicca per vedere il documento" aria-label="{label or self.title}"> </a></td><td>{self.title}</td><td>Protocollo</td></tr></tbody></table>','html.parser')
 def test_actual_header_and_view_label(self):
  from acquisition import school_listing
  links,files=school_listing(self.board(),self.base)
  self.assertIn((self.title,self.detail),links)
  self.assertIn(self.detail,files)
  self.assertFalse(list(public_links(self.board(),self.base)))
  for soup in (self.board(detail=self.detail.replace('NAIC123456','NAIC654321')),
               self.board(label='Altra pubblicazione')):
   self.assertEqual(school_listing(soup,self.base)[0],[])
 def test_deduplicate_public_routes_and_isolate_school(self):
  from acquisition import nuvola_detail_files,public_attachment
  html=f'<div><a href="{self.file}">Avviso di selezione.pdf</a><a href="{self.download}">Scarica</a><a href="{self.other}">Bando</a></div>'
  self.assertTrue(public_attachment(self.download))
  self.assertEqual(nuvola_detail_files(BeautifulSoup(html,'html.parser'),self.detail),
                   ([('Avviso di selezione.pdf',self.file)],{self.file}))
  self.assertEqual(nuvola_detail_files(BeautifulSoup(html,'html.parser'),self.base),([],set()))
 def test_requires_principal_original(self):
  from scanner import Crawler
  def replay(original,hash_present=True,ambiguous=False):
   c=Crawler(20)
   self.addCleanup(c.session.close)
   c.school_attachments[self.base]={self.detail:[]}
   c.principal_links[self.detail]={self.file}
   if hash_present:
    c.pdf_hashes[self.file]='a'*64
   links=[('Avviso di selezione.pdf',self.file)]
   if ambiguous:
    extra=self.file.replace('123456789abc','123456789abd')
    links.append(('Avviso di selezione.pdf',extra))
    c.principal_links[self.detail].add(extra)
    c.pdf_hashes[extra]='b'*64
   def fetch(url,**kwargs):
    if url==self.base: data=('html','',[(self.title,self.detail)],url)
    elif url==self.detail: data=('html','',links,url)
    else: data=('pdf',original,[],url)
    c.cache[url]=data
    return data
   c.get=fetch
   return c.scan(dict(id='sc',name='Scuola',province='NA',sector='Scuole',url=self.base))
  original='AVVISO PUBBLICO PER LA SELEZIONE DI UNO PSICOLOGO. Gli aspiranti dovranno far pervenire la propria candidatura entro le ore 12 del giorno 12 giugno 2026. Requisiti: laurea in psicologia e iscrizione all albo.'
  rows,diag=replay(original)
  self.assertEqual(len(rows),1)
  self.assertEqual(rows[0]['primary_document_url'],self.file)
  self.assertEqual(diag['acquisition']['nuvola_original_confirmed'],1)
  self.assertFalse(replay(original,False)[0])
  self.assertFalse(replay(original,ambiguous=True)[0])
  self.assertFalse(replay('Graduatoria definitiva. '+original)[0])


class NuvolaPriorityTests(unittest.TestCase):
 def test_priority_does_not_change_title_classification(self):
  from scanner import nuvola_candidate_priority,title_route
  cases=[('Avviso selezione esperto psicologo',0),
         ('Avviso selezione esperti educazione affettiva',1),
         ('Avviso selezione esperti mentoring',2),
         ('Avviso selezione esperti PNRR',3)]
  self.assertEqual([nuvola_candidate_priority(t) for t,_ in cases],[p for _,p in cases])
  self.assertTrue(all(title_route(t)=='regular' for t,_ in cases))
  self.assertIsNone(title_route('Graduatoria definitiva psicologo'))
 def test_later_board_direct_notice_gets_first_document_slot(self):
  from scanner import Crawler
  base=NuvolaOriginalTests.base
  detail=NuvolaOriginalTests.detail
  file=NuvolaOriginalTests.file
  target=base.replace('/aaa/','/bbb/')
  direct='AVVISO PER LA SELEZIONE DI ESPERTO PSICOLOGO'
  generic=[('Avviso selezione esperti PNRR '+str(i),detail.rsplit('/',1)[0]+'/'+str(100+i)) for i in range(18)]
  c=Crawler(60)
  self.addCleanup(c.session.close)
  c.school_attachments[base]={url:[] for _,url in generic}
  c.school_attachments[target]={detail:[]}
  c.principal_links[detail]={file}
  c.pdf_hashes[file]='a'*64
  passage='AVVISO PUBBLICO PER LA SELEZIONE DI UNO PSICOLOGO. Gli aspiranti dovranno far pervenire la propria candidatura entro le ore 12 del giorno 12 giugno 2026. Requisiti: laurea in psicologia e iscrizione all albo.'
  seen=[]
  def fetch(url,**kwargs):
   seen.append(url);c.count+=1
   if url==base:data=('html','',generic+[('Sezione albo: Bandi di concorso',target)],url)
   elif url==target:data=('html','',[(direct,detail)],url)
   elif url==detail:data=('html','',[('Avviso di selezione.pdf',file)],url)
   elif url==file:data=('pdf',passage,[],url)
   else:data=('html','',[],url)
   c.cache[url]=data
   return data
  c.get=fetch
  rows,diag=c.scan(dict(id='sc',name='Scuola',province='NA',sector='Scuole',url=base))
  self.assertEqual(seen[:4],[base,target,detail,file])
  self.assertEqual(len(rows),1)
  self.assertEqual(diag['details'],18)
  self.assertEqual(diag['acquisition']['nuvola_confirmed_rank_0'],1)
  self.assertEqual(diag['acquisition']['nuvola_deferred_rank_3'],1)
  self.assertEqual(diag['acquisition']['nuvola_reject_principal_missing'],17)


class NuvolaDisambiguationTests(unittest.TestCase):
 def test_only_proven_ancillary_or_identical_bytes_can_be_removed(self):
  from scanner import disambiguate_nuvola_primary
  one,two='https://example.edu.it/a.pdf','https://example.edu.it/b.pdf'
  original='AVVISO PUBBLICO PER LA SELEZIONE DI UNO PSICOLOGO. La domanda di partecipazione deve essere trasmessa entro il 19/11/2026.'
  outcome='OGGETTO: Decreto di pubblicazione della graduatoria provvisoria di cui all’Avviso di selezione. IL DIRIGENTE SCOLASTICO. VISTI gli atti.'
  actual={one:('pdf',original,[],one),two:('pdf',outcome,[],two)}
  hashes={one:'a'*64,two:'b'*64}
  self.assertEqual(disambiguate_nuvola_primary({one,two},[one,two],actual,hashes),one)
  self.assertIsNone(disambiguate_nuvola_primary({one,two},[one,two,'unread'],actual,hashes))
  actual[two]=('pdf',original,[],two)
  self.assertIsNone(disambiguate_nuvola_primary({one,two},[one,two],actual,hashes))
  hashes[two]=hashes[one]
  self.assertEqual(disambiguate_nuvola_primary({one,two},[one,two],actual,hashes),one)
