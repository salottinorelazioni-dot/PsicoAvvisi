import unittest
from compensation import extract_hourly,collect_hourly
URL='https://example.edu.it/bando.pdf'
class CompensationTests(unittest.TestCase):
 def amount(self,text): return [r['amount'] for r in extract_hourly(text,URL)]
 def test_mentoring(self): self.assertEqual(self.amount('Esperto mentoring: euro 42,00 per ora'),[42])
 def test_euro_hour(self): self.assertEqual(self.amount('Compenso: 40,50 €/ora'),[40.5])
 def test_prefix(self): self.assertEqual(self.amount('Compenso orario lordo Stato: € 42,00'),[42])
 def test_basis(self): self.assertEqual(extract_hourly('Compenso € 42,00 lordi per ora',URL)[0]['basis'],'lordi')
 def test_postfix_basis(self): self.assertEqual(extract_hourly('Compenso € 42,00/ora lordo Stato',URL)[0]['basis'],'lordo stato')
 def test_total(self): self.assertEqual(self.amount('Compenso complessivo € 2.400,00 per 60 ore'),[])
 def test_several(self): self.assertEqual(set(self.amount('Compenso mentor € 42,00/ora; compenso esperto € 79,00/ora')),{42,79})
 def test_unrelated(self): self.assertEqual(self.amount('Parcheggio € 2/ora'),[])
 def test_hour_unit_first(self): self.assertEqual(self.amount('Tariffa esperto €/h 42,00'),[42])
 def test_number_first(self): self.assertEqual(self.amount('Compenso 42 euro all’ora'),[42])
 def test_maximum(self): self.assertEqual(extract_hourly('Compenso massimo € 50/ora',URL)[0]['kind'],'massimo')
 def test_source(self): self.assertEqual(collect_hourly([(URL,'Compenso € 42/ora')])[0]['source'],URL)
 def test_sentence_period(self): self.assertEqual(self.amount('Compenso orario: € 42,00. Durata 30 ore.'),[42])
 def test_ocr_euro_with_explicit_corroboration(self):
  self.assertEqual(self.amount('compenso orario pari ad £ 50,00 (cinquanta,00 euro) omnicomprensivo'),[50])
  self.assertEqual(self.amount('compenso orario pari ad £ 50,00 (cinquanta sterline)'),[])
 def test_two_gross_bases(self):
  rows=extract_hourly('Il compenso orario è determinato in € 70,00 (settanta euro) lordo stato, corrispondenti ad € 52,75 (cinquantadue/75 euro) lordo dipendente.',URL)
  self.assertEqual({(r['amount'],r['basis']) for r in rows},{(70,'lordo stato'),(52.75,'lordo dipendente')})
 def test_basis_parenthesized_amount(self):
  self.assertEqual(extract_hourly('compenso orario pari ad € 50,00 (cinquanta) omnicomprensivo',URL)[0]['basis'],'omnicomprensivo')
 def test_basis_before_rate(self):
  self.assertEqual(extract_hourly('Compenso esperto lordo Stato: € 70/ora',URL)[0]['basis'],'lordo stato')
 def test_hours_ceiling_not_pay_ceiling(self):
  for text in ('L’incarico si compone di massimo 125 ore; compenso orario onnicomprensivo, pari ad € 40,00.',
               'Per un massimo di 100 ore, compenso € 50/ora',
               'Compenso massimo € 60/ora; compenso tutor € 40/ora'):
   rows=extract_hourly(text,URL)
   self.assertEqual(rows[-1]['kind'],'indicato')
   self.assertNotIn('massimo',rows[-1]['evidence'].lower())
 def test_explicit_ceiling_and_evidence(self):
  for text in ('Compenso massimo € 50/ora','Compenso non superiore a € 50/ora','Compenso fino a € 50/ora'):
   row=extract_hourly(text,URL)[0]
   self.assertEqual(row['kind'],'massimo')
   self.assertIn('€ 50/ora',row['evidence'])
   self.assertTrue(any(x in row['evidence'] for x in ('massimo','non superiore','fino a')))
 def test_qualifier_in_evidence(self):
  row=extract_hourly('Compenso orario pari ad € 50,00 (cinquanta) omnicomprensivo',URL)[0]
  self.assertEqual(row['basis'],'omnicomprensivo')
  self.assertIn('omnicomprensivo',row['evidence'])
if __name__=='__main__': unittest.main()
