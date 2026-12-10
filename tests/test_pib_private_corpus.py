from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import unittest
from pib.private_corpus import select_cases, reference_matches, save_private

class PrivateCorpusTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name)
        self.repo=base/"repo"
        self.repo.mkdir()
        self.folder=base/"private"
        self.case={"id":"H001","format":"pdf"}

    def test_outside_and_no_overwrite(self):
        save_private(self.folder,self.case,b"document","text",self.repo)
        save_private(self.folder,self.case,b"document","text",self.repo)
        with self.assertRaises(ValueError):
            save_private(self.folder,self.case,b"changed","text",self.repo)
        self.assertEqual((self.folder/"H001.pdf").read_bytes(),b"document")
        with self.assertRaises(ValueError):
            save_private(self.repo/"private",self.case,b"document","text",self.repo)

    def test_reference_hashes(self):
        old={"id":"H001","document_sha256":"a"*64,"text_sha256":"b"*64}
        self.assertTrue(reference_matches(dict(old),old))
        self.assertFalse(reference_matches({**old,"text_sha256":"c"*64},old))
        self.assertFalse(reference_matches({"id":"H001"}, {"id":"H001"}))

    def test_select_known_only(self):
        rows=[self.case,{"id":"H002","format":"html"}]
        self.assertEqual(select_cases(rows,["H002"]),[rows[1]])
        for ids in (["H003"],["H001","H001"]):
            with self.assertRaises(ValueError):
                select_cases(rows,ids)
