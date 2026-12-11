import json
import tempfile
import unittest
from pathlib import Path
from pib.independent import canonical, digest
from pib.private_review import inspect_private, review_template, build_frozen, write_new

class PrivateReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.root, self.corpus = base / "repo", base / "private"
        (self.root / "pib").mkdir(parents=True)
        self.corpus.mkdir()

    def fixture(self, n=2, duplicate=False):
        cases, receipts = [], []
        for i in range(n):
            cid = f"H{i+200:03d}"
            raw = f"synthetic original {i}".encode()
            text = " ".join(f"term{i}_{j}" for j in range(90))
            if duplicate and i == (20 if n > 20 else 1):
                text = " ".join(f"term0_{j}" for j in range(90))
            evidence = text.split()[0]
            c = {"id": cid, "title": f"Case {i}", "family": f"family{i}",
                 "procedure": f"procedure{i}", "source": f"https://example.test/{i}",
                 "kind": "synthetic", "format": "pdf", "evidence": evidence,
                 "expected_provisional": i % 2 == 0}
            r = {"id": cid, "status": "captured_pending_family_audit",
                 "document_sha256": digest(raw), "text_sha256": digest(text.encode()),
                 "final_url": f"https://example.test/final{i}"}
            cases.append(c)
            receipts.append(r)
            (self.corpus / (cid + ".pdf")).write_bytes(raw)
            (self.corpus / (cid + ".txt")).write_bytes(text.encode())
        # Exercise cross-register checking, not only within one batch.
        for ix, start in enumerate(range(0, n, 20), 1):
            self.put(f"holdout-candidates-{ix:02}.json", {"role": "holdout_candidate_register", "cases": cases[start:start+20]})
            self.put(f"result-candidate-capture-{ix:02}-test.json", {"role": "candidate_capture_only",
                     "classification_executed": False, "cases": receipts[start:start+20]})
        return cases

    def put(self, name, obj):
        (self.root / "pib" / name).write_text(json.dumps(obj), encoding="utf-8")

    def reviewed(self, cases, records):
        obj = review_template(records)
        lookup = {c["id"]: c for c in cases}
        for d in obj["cases"]:
            c = lookup[d["id"]]
            d.update(decision="admit", expected=c["expected_provisional"], evidence=c["evidence"],
                     review_reason="Synthetic test review", reviewed_on="2026-12-11",
                     full_document_verified=True, family_verified=True)
        return obj

    def test_hash_missing_and_conflict(self):
        self.fixture()
        (self.corpus / "H200.txt").unlink()
        (self.corpus / "H201.pdf").write_bytes(b"tampered")
        report, records = inspect_private(self.root, self.corpus, [])
        self.assertEqual(report["counts"], {"restore_pending": 1, "conflict_do_not_overwrite": 1})
        self.assertFalse(records)

    def test_manual_template_never_prefills_labels_or_decisions(self):
        self.fixture()
        report, records = inspect_private(self.root, self.corpus, [])
        self.assertFalse(report["admission_performed"])
        self.assertNotIn("term0_1", json.dumps(report))
        for d in review_template(records)["cases"]:
            self.assertIsNone(d["decision"])
            self.assertIsNone(d["expected"])
            self.assertFalse(d["full_document_verified"])
            self.assertFalse(d["family_verified"])

    def test_redirect_known_overlap_blocks(self):
        self.fixture()
        known = [{"id": "dev", "urls": {canonical("https://example.test/final0")}, "shingles": set()}]
        report, records = inspect_private(self.root, self.corpus, known)
        self.assertTrue(report["rows"][0]["blocked"])
        self.assertEqual([x["id"] for x in review_template(records)["cases"]], ["H201"])

    def test_text_duplicate_flag(self):
        self.fixture(duplicate=True)
        report, _ = inspect_private(self.root, self.corpus, [])
        self.assertIn("same_text_sha256", report["full_text_pair_flags"][0]["reasons"])

    def test_partial_review_refused(self):
        cases = self.fixture()
        _, records = inspect_private(self.root, self.corpus, [])
        obj = self.reviewed(cases, records)
        with self.assertRaisesRegex(ValueError, "exactly 50"):
            build_frozen(self.root, self.corpus, obj, [])
        obj["cases"][0]["family_verified"] = False
        with self.assertRaisesRegex(ValueError, "Explicit"):
            build_frozen(self.root, self.corpus, obj, [])

    def test_review_hash_mismatch(self):
        cases = self.fixture()
        _, records = inspect_private(self.root, self.corpus, [])
        obj = self.reviewed(cases, records)
        obj["cases"][0]["text_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            build_frozen(self.root, self.corpus, obj, [])

    def test_freeze_exactly_100_explicit_reviews(self):
        cases = self.fixture(100)
        _, records = inspect_private(self.root, self.corpus, [])
        obj = self.reviewed(cases, records)
        manifest, result = build_frozen(self.root, self.corpus, obj, [])
        self.assertTrue(result["ready"])
        self.assertEqual((result["positive"], result["negative"]), (50, 50))
        self.assertEqual(manifest["status"], "frozen")
        self.assertFalse((self.corpus / "manifest.json").exists())
        write_new(self.corpus, "manifest.json", manifest)
        with self.assertRaises(FileExistsError):
            write_new(self.corpus, "manifest.json", manifest)

    def test_selected_duplicate_refused(self):
        cases = self.fixture(100, duplicate=True)
        _, records = inspect_private(self.root, self.corpus, [])
        obj = self.reviewed(cases, records)
        with self.assertRaisesRegex(ValueError, "Selected cases overlap"):
            build_frozen(self.root, self.corpus, obj, [])

    def test_inside_repository_refused(self):
        with self.assertRaisesRegex(ValueError, "outside repository"):
            inspect_private(self.root, self.root / "private", [])
