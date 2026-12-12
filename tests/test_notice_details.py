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
 def test_declared_total_after_hourly(self):
  d=extract_details([('x','Il compenso orario è determinato in € 70,00 (settanta euro) lordo stato, corrispondenti ad € 52,75 (cinquantadue/75 euro) lordo dipendente per un totale complessivo di € 700,00 onnicomprensivo, per 10 ore.')])
  self.assertEqual([(i['amount'],i['basis']) for i in d['totals']],[(700,'onnicomprensivo')])
  self.assertIn('onnicomprensivo',d['totals'][0]['evidence'])
 def test_total_basis_and_maximum(self):
  d=extract_details([('x','Compenso complessivo massimo lordo Stato: € 900,00. Compenso complessivo € 900,00 netto.')])
  self.assertEqual([(x['amount'],x['basis'],bool(x.get('maximum'))) for x in d['totals']],[(900,'lordo stato',True),(900,'netto',False)])
 def test_not_budget_or_hours(self):
  self.assertFalse(extract_details([('x','Il progetto ha un totale complessivo di € 700,00.')])['totals'])
  self.assertFalse(extract_details([('x','Compenso orario € 50 per un totale massimo di 100 ore.')])['totals'])
if __name__=='__main__': unittest.main()
