import unittest
from schools import group_schools,site_url
from scanner import classify
class SchoolTests(unittest.TestCase):
 def test_counseling(self): self.assertEqual(classify('Avviso selezione esperto counseling'),'da verificare')
 def test_counselling(self): self.assertEqual(classify('Bando counselling scolastico'),'da verificare')
 def test_group(self):
  base={'kind':'statali','institution_code':'NAIC000001','institution_name':'Istituto','province':'Napoli','municipality':'Napoli','grade':'SCUOLA MEDIA','name':'Scuola'}
  rows=[dict(base,code='NAIC000001',url='https://example.edu.it/'),dict(base,code='NAMM000001',url='')]
  groups=group_schools(rows); self.assertEqual(len(groups),1); self.assertEqual(len(groups[0]['schools']),2)
 def test_invalid_url(self): self.assertEqual(site_url('ND'),'')
if __name__=='__main__': unittest.main()
