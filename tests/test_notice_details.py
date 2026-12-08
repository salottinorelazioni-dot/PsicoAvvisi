import unittest
from notice_details import extract_details
class DetailsTests(unittest.TestCase):
 def test_total_and_hours(self):
  d=extract_details([('https://example.edu.it/bando.pdf','Compenso complessivo € 900,00. Durata complessiva: 30 ore.')])
  self.assertEqual(d['totals'][0]['amount'],900); self.assertEqual(d['durations'][0]['hours'],30)
 def test_no_inferred_total(self): self.assertEqual(extract_details([('x','Compenso € 30/ora per 30 ore')])['totals'],[])
 def test_date_time(self): self.assertEqual(extract_details([],'domande entro le ore 15:00 del 18 dicembre 2026')['deadline_time'],'15:00')
 def test_no_random_hours(self): self.assertEqual(extract_details([('x','La riunione inizia alle ore 15:00')])['durations'],[])
 def test_conflict(self): self.assertIsNone(extract_details([],'ore 15:00 o ore 16:00')['deadline_time'])
 def test_multiple(self): self.assertEqual(len(extract_details([('x','Monte ore: 30 ore. Monte ore: 40 ore.')])['durations']),2)
if __name__=='__main__': unittest.main()
