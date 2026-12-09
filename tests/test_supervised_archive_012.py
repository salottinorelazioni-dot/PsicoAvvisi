import json
import tempfile
import unittest
from pathlib import Path
from supervised_archive import apply_supervised_archive

class SupervisedArchive012Tests(unittest.TestCase):
    def test_incomplete_example_does_not_break_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'reviews.json'
            p.write_text(json.dumps({'reviews':[{'id':'supplement','url':'https://example.edu.it/bando.pdf','temporal_validity':'unknown'}]}))
            self.assertEqual(apply_supervised_archive([], '2026-12-09', p),0)
