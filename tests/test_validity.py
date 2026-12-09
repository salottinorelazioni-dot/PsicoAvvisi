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


class ReviewedSchoolTests(unittest.TestCase):
 def test_short_numeric_year(self):
  from validity import application_time
  d,e=deadline('Le candidature dovranno essere inviate entro e non oltre le ore 12.00 del 22/1/25')
  self.assertEqual(d,'2025-01-22')
  self.assertEqual(application_time(e),'12:00')
 def test_submission_section(self):
  self.assertEqual(deadline('Art. 5 - PRESENTAZIONE DELLE DOMANDE. Tutti gli interessati dovranno far pervenire al protocollo dell’I.C. di Lusciano entro e non oltre le ore 12:00 del 13 dicembre 2023. Art. 6 - Cause di esclusione')[0],'2023-12-13')
 def test_protocol_not_deadline(self):
  from validity import protocol_evidence
  text='Prot. 0002613/U del 01/12/2023 12:59 IV.5 - Progetti. OGGETTO: Avviso mentoring. VISTO il decreto del 06/05/2021'
  self.assertEqual(protocol_evidence(text)[0],'2023-12-01')
  self.assertIsNone(deadline(text)[0])
 def test_protocol_only_stays_unverified(self):
  r=verify({'url':URL,'sector':'Scuole'},[(URL,'Prot. n. 1023 IV.5.1-PNRR del 03.05.2024. Oggetto: bando psicologo')])
  self.assertEqual(set_status(r,'2026-12-09',None)['status'],'storico da verificare')
  self.assertIsNone(r['deadline'])
 def test_internal_requirement(self):
  from evidence import external_access
  from scanner import classify
  text='Requisiti Professionali: Essere personale docente in servizio presso l’Istituto.'
  self.assertEqual(external_access([(URL,text)])['value'],'restricted')
  self.assertIsNone(classify('Bando selezione esperti mentoring',text))
 def test_title_conflicts_with_mandatory_internal(self):
  from scanner import classify
  self.assertIsNone(classify('Bando selezione docenti interni o esperti esterni per mentoring','Sono ammessi a partecipare solo i docenti interni a tempo indeterminato.'))
 def test_internal_priority_not_exclusion(self):
  from scanner import classify
  self.assertIsNotNone(classify('Bando selezione docenti interni o esperti esterni per mentoring','La selezione è rivolta prioritariamente al personale docente interno.'))
 def test_manual_review_no_fake_date(self):
  from validity import apply_reviewed_deadlines
  from pathlib import Path
  import json
  path=Path(__file__).resolve().parents[1]/'deadline_reviews.json'
  items=json.loads(path.read_text())
  for item in (i for i in items if i.get('manual_outcome')):
   r={'source_id':item['source_id'],'url':item['url'],'sector':'Scuole'}
   apply_reviewed_deadlines([r],'2026-12-09',path)
   self.assertEqual(set_status(r,'2026-12-09',None)['status'],'scaduto' if item['manual_outcome']=='expired' else 'riservato agli interni')
   if item.get('exact_deadline'): self.assertTrue(r.get('deadline'),item['url'])
   else: self.assertIsNone(r.get('deadline'))
