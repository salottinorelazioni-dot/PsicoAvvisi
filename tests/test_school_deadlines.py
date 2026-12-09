import json
from pathlib import Path
import unittest

from notice_details import extract_details
from validity import apply_reviewed_deadlines, deadline, set_status


class SchoolDeadlinesTests(unittest.TestCase):
    def setUp(self):
        self.reviews=Path(__file__).resolve().parents[1]/'deadline_reviews.json'
        self.review=json.loads(self.reviews.read_text())[0]

    def test_reads_school_deadline_in_peremptory_clause_with_decimal_comma(self):
        body='Gli interessati dovranno far pervenire '+self.review['evidence']+'.'
        closing, evidence=deadline(body)
        self.assertEqual(closing,'2026-03-03')
        self.assertEqual(extract_details([],evidence)['deadline_time'],'12:00')
        self.assertIn('03/03/2026',evidence)

    def test_reads_explicit_time_after_the_date_and_ignores_amounts(self):
        for text, expected in (
            ('Termini di presentazione delle candidature: 18 dicembre 2026 alle 9,30.','09:30'),
            ('Le domande devono pervenire entro il 18/12/2026 alle ore 15 : 00.','15:00'),
            ('Le domande devono pervenire entro il 18/12/2026. Compenso: euro 42,00.',None),
        ):
            with self.subTest(text=text):
                closing, evidence=deadline(text)
                self.assertEqual(closing,'2026-12-18')
                self.assertEqual(extract_details([],evidence)['deadline_time'],expected)

    def test_deadline_after_document_checklist_reaches_archive(self):
        checklist=' allegare copia del documento, curriculum e dichiarazione firmata,'*6
        body=('Le istanze di partecipazione, redatte sul modello A,'+checklist
              +' dovranno pervenire mediante posta certificata, entro le ore 13 del giorno 8 giugno 2026.')
        closing,evidence=deadline(body)
        self.assertEqual(closing,'2026-06-08')
        self.assertEqual(extract_details([],evidence)['deadline_time'],'13:00')
        self.assertIn('8 giugno 2026',evidence)
        self.assertLessEqual(len(evidence),280)

    def test_double_date_connector_after_time(self):
        closing,evidence=deadline('La candidatura deve pervenire entro le ore 23.59 del giorno 28/01/2025.')
        self.assertEqual(closing,'2025-01-28')
        self.assertEqual(extract_details([],evidence)['deadline_time'],'23:59')

    def test_checklist_cannot_borrow_a_date_from_the_next_article(self):
        body=('Le istanze di partecipazione, redatte sul modello A, devono pervenire via PEC. '
              'Art. 4 I rimborsi devono pervenire entro il giorno 8 giugno 2026.')
        self.assertEqual(deadline(body),(None,None))

    def test_only_exact_historical_document_is_corrected_and_can_be_archived(self):
        row={'source_id':'niglio','url':self.review['url'],'deadline':None}
        other={**row,'source_id':'altra-scuola'}
        conflicting={**row,'deadline_conflicts':[{'date':'2026-03-04'}]}
        reopened={**row,'replaced_by':{'type':'riapertura','deadline':'2026-12-19'}}
        self.assertEqual(apply_reviewed_deadlines([row,other,conflicting,reopened],'2026-03-02',self.reviews),0)
        self.assertEqual(apply_reviewed_deadlines([row,other,conflicting,reopened],'2026-12-09',self.reviews),1)
        self.assertEqual(set_status(row,'2026-12-09','lastscan')['status'],'scaduto')
        self.assertEqual(row['deadline_source'],self.review['url'])
        self.assertEqual(row['notice_details']['deadline_time'],'12:00')
        self.assertEqual(row['deadline_review']['page'],4)
        self.assertTrue(all(item['deadline'] is None for item in (other,conflicting,reopened)))
