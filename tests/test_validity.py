import unittest
from validity import deadline,verify,set_status,publication_hint
URL='https://example.edu.it/bando.pdf'
class ValidityTests(unittest.TestCase):
 def test_application(self): self.assertEqual(deadline('Le domande devono pervenire entro e non oltre le ore 15:00 del 18 dicembre 2026.')[0],'2026-12-18')
 def test_numeric(self): self.assertEqual(deadline('Le istanze di partecipazione dovranno essere inviate entro il giorno 18/12/2026.')[0],'2026-12-18')
 def test_label(self): self.assertEqual(deadline('Termine per la presentazione delle domande: 18 dicembre 2026')[0],'2026-12-18')
 def test_publication_end(self): self.assertEqual(deadline('Data di scadenza 18 dicembre 2026'),(None,None))
 def test_contract_end(self): self.assertEqual(deadline('Il contratto termina entro il 18 dicembre 2026'),(None,None))
 def test_no_date_from_discovery(self):
  r=verify(dict(url=URL,first_seen='2026-12-09',deadline='2026-12-18'),[])
  self.assertIsNone(r['deadline']);self.assertEqual(set_status(r,'2026-12-09',None)['status'],'documento da acquisire')
 def test_annex(self): self.assertIsNone(verify(dict(url=URL,documents=['https://example.edu.it/allegato-A.pdf']),[('https://example.edu.it/allegato-A.pdf','Le domande entro il 18 dicembre 2026')])['deadline'])
 def test_old(self):
  r=verify(dict(url=URL,last_seen='now'),[(URL,'Le domande entro il 18 dicembre 2023')])
  self.assertEqual(set_status(r,'2026-12-09','now')['status'],'scaduto')
 def test_hint_not_deadline(self):
  r=verify(dict(url='https://example.edu.it/wp-content/uploads/2023/10/bando.pdf'),[])
  self.assertEqual(r['publication_year_hint'],2023);self.assertIsNone(r['deadline'])
if __name__=='__main__': unittest.main()
