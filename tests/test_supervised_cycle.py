import unittest
from pathlib import Path
import json
from compensation import extract_hourly
from notice_details import extract_details
from evidence import extract_evidence
from validity import deadline
from supervised_archive import apply_supervised_archive

URL='https://example.edu.it/bando.pdf'
class SupervisedCycle(unittest.TestCase):
    def test_internal_not_future_external(self):
        text="Il dirigente potrà adottare sistemi di reclutamento all’esterno. Il requisito di accesso per il conferimento dell’incarico in oggetto è essere docente della scuola in servizio da almeno 5 anni."
        self.assertEqual(extract_evidence([(URL,text)])['external_access']['value'],'restricted')
    def test_priority_not_internal(self):
        text="Sono ammessi a partecipare gli esperti esterni. Priorità ai docenti interni."
        self.assertNotEqual(extract_evidence([(URL,text)]).get('external_access',{}).get('value'),'restricted')
    def test_importo_orario(self):
        self.assertEqual(extract_hourly('Importo orario Lordo stato € 42,00.',URL)[0]['amount'],42)
    def test_prior_assignments(self):
        text="VISTI gli incarichi attribuiti a: DSGA compenso orario di € 27,00. RENDE NOTO Art. 1 Oggetto. Per l'incarico di psicologo compenso 70,00 euro/ora."
        self.assertEqual([x['amount'] for x in extract_hourly(text,URL)],[70])
    def test_maximum(self):
        text="Compenso orario € 50,00 (cinquanta) omnicomprensivo di tutti gli oneri, per un totale massimo di 100 ore. Durata minima di almeno 6 mesi."
        details=extract_details([(URL,text)])
        self.assertEqual(details['calculated_totals'][0]['amount'],5000)
        self.assertTrue(details['durations'][0]['maximum'])
        self.assertEqual(details['months'][0]['months'],6)
    def test_table_conflict(self):
        text="Durata oraria   Compenso orario lordo stato   Compenso per singola edizione\nEsperto mentoring   10   20 ore   € 42,00   € 420,00"
        self.assertEqual(extract_details([(URL,text)])['compensation_conflicts'][0]['calculated'],840)
    def test_registration_not_experience(self):
        text="Essere iscritti da almeno due anni all’albo professionale degli Psicologi. Essere titolari di Partita IVA. Costituisce titolo preferenziale l’esperienza professionale di almeno due anni con famiglie e minori."
        d=extract_evidence([(URL,text)])
        self.assertIn('registration_seniority',d)
        self.assertIn('vat_requirement',d)
        self.assertIn('preferred_experience',d)
    def test_ordinal_relative_requires_publication(self):
        clause="La candidatura deve pervenire entro e non oltre le ore 13.00 del quindicesimo giorno dalla pubblicazione."
        self.assertIsNone(deadline(clause)[0])
        self.assertEqual(deadline("Data di pubblicazione: 01/12/2026. "+clause)[0],'2026-12-16')
    def test_archive_cannot_overwrite_reopening(self):
        path=Path(__file__).resolve().parents[1]/'supervised/reviews.json'
        entry=json.loads(path.read_text())['reviews'][-1]
        row={'source_id':entry['source_id'],'url':entry['url'],'documents':[entry['document_url']],'deadline':'2026-12-30'}
        self.assertEqual(apply_supervised_archive([row],'2026-12-09',path),0)
        self.assertEqual(row['deadline'],'2026-12-30')
