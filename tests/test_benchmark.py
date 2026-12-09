import json
from pathlib import Path
from unittest import TestCase

from benchmark import score_archive
from dedup import url_key


class BenchmarkTests(TestCase):
    def test_reference_sizes_and_distinct_records(self):
        sample=json.loads(Path('validation/campania-riferimenti-2026-12-09.json').read_text())
        self.assertEqual(len(sample['positives']),50)
        self.assertEqual(len(sample['negative_controls']),20)
        seen=set()
        for case in sample['positives']+sample['negative_controls']:
            keys={url_key(url) for url in case['official']}
            self.assertTrue(keys)
            self.assertTrue(seen.isdisjoint(keys),case['id'])
            seen.update(keys)

    def test_unavailable_comparator_is_unmeasured_and_attachments_do_not_create_false_controls(self):
        url='https://ente.example.it/avviso'; attachment='https://ente.example.it/modello.pdf'
        sample={'date':'2026-12-09','positives':[{'id':'one','official':[url],'sector':'Scuole','group':'storico'}],
                'negative_controls':[{'id':'two','official':[attachment]}]}
        report=score_archive({'notices':[{'url':url,'documents':[attachment]}]},sample)['metrics']
        self.assertEqual(report['detection_by_group']['storico']['correct'],1)
        self.assertEqual(report['controls_excluded']['correct'],1)
        self.assertIsNone(report['common_public_sample']['rivelio']['percent'])
        self.assertIsNone(report['deadline_accuracy_where_found']['percent'])
