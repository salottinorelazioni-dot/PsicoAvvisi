import unittest
from scanner import classify,deadline,canonical
class ScannerTest(unittest.TestCase):
 def test_direct(self): self.assertEqual(classify('Avviso pubblico per psicologo'), 'alta')
 def test_indirect(self): self.assertEqual(classify('Avviso selezione esperti mentoring'), 'da verificare')
 def test_pdf_requirement(self): self.assertEqual(classify('Selezione esperti esterni','Laurea LM-51 richiesta'), 'da verificare')
 def test_graduatoria(self): self.assertIsNone(classify('Graduatoria provvisoria psicologi'))
 def test_students(self): self.assertIsNone(classify('Avviso selezione alunni destinatari mentoring'))
 def test_non_pertinent(self): self.assertIsNone(classify('Concorso infermieri'))
 def test_deadline(self): self.assertEqual(deadline('Le domande devono pervenire entro il 20 dicembre 2026.')[0], '2026-12-20')
 def test_unknown(self): self.assertEqual(deadline('Pubblicato il 10 dicembre 2026'), (None,None))
 def test_conflict(self): self.assertEqual(deadline('Scadenza del bando: 20/12/2026. Scadenza del bando: 21/12/2026.'),(None,None))
 def test_posting_end(self): self.assertEqual(deadline('Data di scadenza 20 dicembre 2026'),(None,None))
 def test_bad_url(self): self.assertEqual(canonical('https://example.org','javascript:alert(1)'), '')
if __name__=='__main__': unittest.main()
