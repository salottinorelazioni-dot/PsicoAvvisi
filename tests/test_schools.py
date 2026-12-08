import unittest
from schools import group_schools,site_url,parse_csv
from scanner import classify
class SchoolTests(unittest.TestCase):
 def test_counseling(self): self.assertEqual(classify('Avviso selezione esperto counseling'),'da verificare')
 def test_counselling(self): self.assertEqual(classify('Bando selezione esperti counselling scolastico'),'da verificare')
 def test_group(self):
  base={'kind':'statali','institution_code':'NAIC000001','institution_name':'Istituto','province':'Napoli','municipality':'Napoli','grade':'SCUOLA MEDIA','name':'Scuola'}
  rows=[dict(base,code='NAIC000001',url='https://example.edu.it/'),dict(base,code='NAMM000001',url='')]
  groups=group_schools(rows); self.assertEqual(len(groups),1); self.assertEqual(len(groups[0]['schools']),2)
 def test_invalid_url(self): self.assertEqual(site_url('ND'),'')
 def test_pdf_counselling(self): self.assertEqual(classify('Avviso selezione esperti esterni','Progetto di counselling scolastico'),'da verificare')
 def test_semicolon_csv(self):
  header='REGIONE;PROVINCIA;CODICESCUOLA;DENOMINAZIONESCUOLA;SITOWEBSCUOLA;ANNOSCOLASTICO\n'
  body='\n'.join('CAMPANIA;'+p+';'+p+'MM000001;Scuola '+p+';www.example.edu.it;202627' for p in ['AV','BN','CE','NA','SA'])
  rows=parse_csv((header+body).encode(),'statali')
  self.assertEqual(len(rows),5)
 def test_file_url(self): self.assertEqual(site_url('https://example.edu.it/index.php?id=2'),'https://example.edu.it/index.php?id=2')
if __name__=='__main__': unittest.main()

