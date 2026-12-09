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
 def test_explicit_psychology_service(self): self.assertIsNone(classify('Avviso pubblico per il servizio di supporto psicologico'))
 def test_communication_about_resumed_pupil_service_is_not_a_job(self):
  self.assertIsNone(classify('Servizio di sostegno psicologico per studentesse e studenti. Riapertura del servizio'))
 def test_reopened_selection_for_psychology_service_is_a_job(self):
  self.assertEqual(classify('Riapertura termini selezione psicologo per il servizio di ascolto'),'alta')
 def test_peremptory_application_deadline_retains_hour_after_comma(self):
  from notice_details import extract_details
  d,e=deadline('Scadenza presentazione domande: entro il termine perentorio del giorno 09/11/2026, ore 12:00.')
  self.assertEqual(d,'2026-11-09')
  self.assertEqual(extract_details([],e)['deadline_time'],'12:00')
if __name__=='__main__': unittest.main()


class ProfessionalQualificationTests(unittest.TestCase):
 def test_generic_competition_accepts_exact_qualification(self):
  self.assertEqual(classify('Concorso pubblico per due posti','Titoli di studio ammessi: Psicologia e Scienze dell’educazione.'),'da verificare')

 def test_narrow_selection_remains_excluded_from_open_listings(self):
  self.assertIsNone(classify('Avviso pubblico per lo sportello di ascolto',
                            'La procedura è riservata esclusivamente ai docenti interni.'))


class RecruitmentIntentTests(unittest.TestCase):
 def test_service_179(self):
  from scanner import retain_recruitment,review_allowed,title_route
  title="Avviso 179 Sportello d'ascolto"
  body="A partire dal mese di febbraio sarà attivo presso il nostro Istituto uno spazio di ascolto. L’attività sarà a cura della referente dello Sportello d’ascolto. Gli studenti e le studentesse interessate potranno rivolgersi per le prenotazioni dei colloqui alle seguenti docenti."
  self.assertIsNotNone(title_route(title))
  self.assertIsNone(classify(title,body))
  self.assertIsNone(classify(title))
  self.assertFalse(review_allowed(title,body))
  self.assertFalse(retain_recruitment({'title':title}))
 def test_generic_service_real_call(self):
  from scanner import recruitment_signal,retain_recruitment
  title="Avviso 179 Sportello d'ascolto"
  body="È indetta una selezione per il conferimento di un incarico professionale di psicologo. Le domande di partecipazione devono pervenire entro il 18 dicembre 2026."
  self.assertEqual(classify(title,body),'alta')
  evidence=recruitment_signal(title,body)
  self.assertEqual(evidence['kind'],'document')
  self.assertTrue(retain_recruitment({'title':title,'recruitment_evidence':evidence}))
 def test_professional_call(self):
  self.assertEqual(classify("Avviso di selezione esperto psicologo per sportello d’ascolto"),'alta')
 def test_service_public_title_is_not_enough(self):
  self.assertIsNone(classify("Avviso pubblico per il servizio di supporto psicologico","Lo sportello sarà attivo da febbraio. Gli studenti potranno prenotare i colloqui."))
 def test_mentoring_information(self):
  self.assertIsNone(classify("Avviso pubblico percorsi di mentoring","Gli studenti potranno rivolgersi al referente per gli incontri."))
 def test_mentoring_selection(self):
  self.assertEqual(classify("Avviso di selezione esperti esterni per percorsi di mentoring"),'da verificare')
