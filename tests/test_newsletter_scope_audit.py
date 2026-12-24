"""Privacy-safe third-party newsletter coverage regressions."""
import json
from pathlib import Path
from unittest import TestCase
from newsletter_scope_audit import report, scope

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "validation" / "newsletter-scuole-2026-12-24.json"


class NewsletterScopeTests(TestCase):
    def test_digest_case_count_scope_and_missing_identity(self):
        sample = json.loads(REFERENCE.read_text(encoding="utf-8"))
        self.assertEqual(len(sample["cases"]), 30)
        self.assertTrue(sample["not_training_data"])
        self.assertEqual(sum(scope(row) == "outside_regions" for row in sample["cases"]), 29)
        self.assertEqual(sum(scope(row) == "lazio_non_school" for row in sample["cases"]), 1)
        result = report(sample, {"version": "test", "notices": []})
        self.assertEqual(result["scoped_identifiable_cases"], 0)
        self.assertIsNone(result["scope_adjusted_recall"])
        self.assertEqual(result["states"], {"outside_regions": 29, "lazio_non_school": 1})
        self.assertNotIn("nyQ54", REFERENCE.read_text(encoding="utf-8"))

    def test_unverifiable_or_out_of_scope_not_counted_as_missed_bids(self):
        cases = [
            {"id": "campania-unidentified", "region": "Campania", "sector": "school"},
            {"id": "lazio-university", "region": "Lazio", "sector": "university",
             "official_url": "https://example.edu.it/bando"},
            {"id": "rome-school", "region": "Lazio", "sector": "school",
             "official_url": "https://example.edu.it/bando"},
            {"id": "campania-absent", "region": "Campania", "sector": "school",
             "official_url": "https://example.edu.it/other"},
        ]
        result = report({"cases": cases}, {"notices": [
            {"url": "https://example.edu.it/bando?utm_source=newsletter", "status": "scadenza rilevata"}
        ]})
        self.assertEqual(result["scoped_identifiable_cases"], 2)
        self.assertEqual(result["identified_archive_matches"], 1)
        self.assertEqual(result["scope_adjusted_recall"], 0.5)
        self.assertEqual(result["states"]["identity_unverifiable"], 1)
        self.assertEqual(result["states"]["lazio_non_school"], 1)
