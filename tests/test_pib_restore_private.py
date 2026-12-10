"""Synthetic tests for the private restoration plan. No network."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from pib.restore_private import private_plan, restore

class PrivateRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name)
        self.root=base/"repo"
        self.folder=self.root/"pib"
        self.folder.mkdir(parents=True)
        self.corpus=base/"private"
        self.corpus.mkdir()
        self.doc=b"%PDF-synthetic"
        self.body=b"synthetic extraction"
        self.ds=hashlib.sha256(self.doc).hexdigest()
        self.ts=hashlib.sha256(self.body).hexdigest()
        self.reg={"role":"holdout_candidate_register","cases":[
            {"id":"H001","format":"pdf"},{"id":"H002","format":"pdf"}]}
        self.ref={"role":"candidate_capture_only","classification_executed":False,"cases":[
            {"id":"H001","status":"captured_pending_family_audit","document_sha256":self.ds,"text_sha256":self.ts},
            {"id":"H002","status":"capture_failed"}]}
        self.write()

    def write(self):
        (self.folder/"holdout-candidates-01.json").write_text(json.dumps(self.reg))
        (self.folder/"result-candidate-capture-01-2026-12-10.json").write_text(json.dumps(self.ref))

    def test_only_previously_captured(self):
        self.assertEqual([r["state"] for r in private_plan(self.root,self.corpus)],
                         ["restore_pending","not_eligible"])

    def test_identical_and_conflict(self):
        (self.corpus/"H001.pdf").write_bytes(self.doc)
        (self.corpus/"H001.txt").write_bytes(self.body)
        self.assertEqual(private_plan(self.root,self.corpus)[0]["state"],"already_verified")
        (self.corpus/"H001.txt").write_bytes(b"different")
        self.assertEqual(private_plan(self.root,self.corpus)[0]["state"],"conflict_do_not_overwrite")

    def test_inside_repo_refused(self):
        with self.assertRaises(ValueError):
            private_plan(self.root,self.root/"archive")

    def test_missing_receipt_refused(self):
        self.ref["cases"].pop()
        self.write()
        with self.assertRaises(ValueError):
            private_plan(self.root,self.corpus)

    def test_ci_refused(self):
        with patch.dict("os.environ",{"CI":"true"}),patch("pib.restore_private.subprocess.run") as run:
            with self.assertRaises(ValueError):
                restore(self.root,self.corpus,private_plan(self.root,self.corpus))
            run.assert_not_called()

    def test_private_plan_skips_previously_verified_bytes(self):
        (self.corpus/"H001.pdf").write_bytes(self.doc)
        (self.corpus/"H001.txt").write_bytes(self.body)
        rows=private_plan(self.root,self.corpus)
        with patch.dict("os.environ",{},clear=True),patch("pib.restore_private.subprocess.run") as run:
            self.assertEqual(restore(self.root,self.corpus,rows),[])
            run.assert_not_called()

if __name__=="__main__":
    unittest.main()
