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
 def test_books(self): self.assertIsNone(classify('AVVISO PUBBLICO LIBRI DI TESTO SCUOLA SECONDARIA DI I E DI II GRADO','psicologo mentoring'))
 def test_middle_convocation(self): self.assertIsNone(classify('Selezione Dispersione Scolastica 1.4_Convocazione Colloquio','psicologo'))
 def test_dated_graduatoria(self): self.assertIsNone(classify('2025 29 Lug GRADUATORIA PROVVISORA Percorsi di Mentoring e Orientamento'))
 def test_student_mentoring(self): self.assertIsNone(classify('BANDO ADESIONE ALUNNI MODULI PNRR – PERCORSI DI MENTORING'))
 def test_only_internal(self): self.assertIsNone(classify('Avviso selezione docenti interni esperti mentoring'))
 def test_external_mentoring(self): self.assertEqual(classify('Bando selezione docenti interni o esperti esterni per mentoring e orientamento'),'da verificare')
 def test_generic_dropout(self): self.assertIsNone(classify('Avviso pubblico Agenda Sud contrasto alla dispersione scolastica'))
 def test_generic_role_requirement(self): self.assertEqual(classify('Avviso di selezione esperti esterni','Requisito: laurea in Psicologia'),'da verificare')
 def test_staff_assignment(self): self.assertIsNone(classify('Avviso interno per il personale ATA – mentoring'))
 def test_explicit_psychology_service(self): self.assertEqual(classify('Avviso pubblico per il servizio di supporto psicologico'),'alta')
if __name__=='__main__': unittest.main()


class ProfessionalQualificationTests(unittest.TestCase):
 def test_generic_competition_accepts_exact_qualification(self):
  self.assertEqual(classify('Concorso pubblico per due posti','Titoli di studio ammessi: Psicologia e Scienze dell’educazione.'),'da verificare')

 def test_narrow_selection_remains_excluded_from_open_listings(self):
  self.assertIsNone(classify('Avviso pubblico per lo sportello di ascolto',
                            'La procedura è riservata esclusivamente ai docenti interni.'))
