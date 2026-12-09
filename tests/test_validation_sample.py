import json
from pathlib import Path
from unittest import TestCase

from validate_sample import evaluate


class LiveValidationRegressionTests(TestCase):
    def test_sample_distinguishes_correctly_reported_conflict_from_verified_deadline(self):
        sample=json.loads((Path(__file__).parents[1]/'validation/campania-2026-12-09.json').read_text())
        a=sample['positives'][0]
        row={'url':'https://ente.example.it/page','documents':a['official'],
             'deadline':None,'deadline_conflicts':[{'date':value} for value in a['deadline_dates']],
             'notice_details':{'annual':[{'amount':25000}]},'status':'scadenze in conflitto'}
        report=evaluate({'notices':[row],'sources':[]},sample)
        self.assertEqual(report['sample_found'],1)
        self.assertTrue(report['positives'][0]['deadline_evidence_correct'])
        self.assertTrue(report['positives'][0]['compensation_correct'])
        wrong=evaluate({'notices':[{**row,'deadline':'2026-12-24'}],'sources':[]},sample)
        self.assertFalse(wrong['positives'][0]['deadline_evidence_correct'])
