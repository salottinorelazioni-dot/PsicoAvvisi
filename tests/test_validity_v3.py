import unittest
from validity import deadline
class RelativeTests(unittest.TestCase):
 def test_relative(self): self.assertEqual(deadline('Data di pubblicazione: 01/12/2026. Le domande devono pervenire entro 15 giorni dalla pubblicazione.')[0],'2026-12-16')
 def test_no_anchor(self): self.assertIsNone(deadline('Le domande entro 15 giorni dalla pubblicazione.')[0])
 def test_working_days(self): self.assertIsNone(deadline('Data di pubblicazione: 01/12/2026. Le domande entro 15 giorni lavorativi dalla pubblicazione.')[0])
if __name__=='__main__': unittest.main()
