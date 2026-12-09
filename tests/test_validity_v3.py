import unittest
from validity import deadline, application_time
class RelativeTests(unittest.TestCase):
 def test_relative(self): self.assertEqual(deadline('Data di pubblicazione: 01/12/2026. Le domande devono pervenire entro 15 giorni dalla pubblicazione.')[0],'2026-12-16')
 def test_no_anchor(self): self.assertIsNone(deadline('Le domande entro 15 giorni dalla pubblicazione.')[0])
 def test_working_days(self): self.assertIsNone(deadline('Data di pubblicazione: 01/12/2026. Le domande entro 15 giorni lavorativi dalla pubblicazione.')[0])
 def test_end_of_day(self):
  d,e=deadline('La candidatura deve pervenire entro le ore 24:00 del 19/11/2026.')
  self.assertEqual(d,'2026-11-19')
  self.assertEqual(application_time(e),'24:00')
 def test_invalid_midnight_minutes(self):
  self.assertIsNone(application_time('ore 24:30 del 19/11/2026'))
if __name__=='__main__': unittest.main()
