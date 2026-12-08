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
