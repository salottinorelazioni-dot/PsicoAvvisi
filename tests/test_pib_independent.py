import tempfile
import unittest
from pathlib import Path
from pib.independent import audit, digest, metrics, canonical, shingles

class IndependentTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)
        self.body="Domande di candidatura entro il giorno indicato. " + " ".join("parola"+str(i) for i in range(80))
        (self.base/"doc").write_bytes(b"synthetic test document")
        (self.base/"text").write_text(self.body,encoding="utf-8")
        self.case={"id":"synthetic","family":"test_family","procedure":"test_procedure",
                   "source":"https://example.test/a.pdf","kind":"recruitment","expected":True,
                   "document":"doc","document_sha256":digest(b"synthetic test document"),
                   "text":"text","text_sha256":digest(self.body.encode()),"title":"Esempio sintetico",
                   "evidence":"Domande di candidatura entro il giorno indicato",
                   "reviewed_on":"2026-12-10","review_status":"verified_full_document","family_audit":"checked"}

    def manifest(self,cases,status="collecting"):
        return {"schema_version":1,"role":"independent_holdout","status":status,"cases":cases}

    def test_empty_not_ready(self):
        report,_=audit(self.manifest([]),self.base,[])
        self.assertFalse(report["ready"])
        self.assertEqual(report["positive"],0)

    def test_partial_not_ready_even_frozen(self):
        report,_=audit(self.manifest([self.case],"frozen"),self.base,[])
        self.assertFalse(report["ready"])
        self.assertEqual(report["positive"],1)

    def test_hash_and_evidence(self):
        with self.assertRaises(ValueError):
            audit(self.manifest([{**self.case,"text_sha256":"0"*64}]),self.base,[])
        with self.assertRaises(ValueError):
            audit(self.manifest([{**self.case,"evidence":"not present"}]),self.base,[])
        with self.assertRaises(ValueError):
            audit(self.manifest([{**self.case,"text":"../outside"}]),self.base,[])

    def test_known_url(self):
        known=[{"id":"old","urls":{canonical("http://www.example.test/a.pdf#p=2")}}]
        report,_=audit(self.manifest([self.case]),self.base,known)
        self.assertEqual(report["overlaps"][0]["reason"],"url")

    def test_near_duplicate(self):
        known=[{"id":"old","urls":set(),"shingles":shingles(self.body)}]
        report,_=audit(self.manifest([self.case]),self.base,known)
        self.assertEqual(report["overlaps"][0]["reason"],"near_duplicate")

    def test_same_procedure(self):
        report,_=audit(self.manifest([self.case,{**self.case,"id":"another"}]),self.base,[])
        self.assertEqual(report["overlaps"][0]["reason"],"same_procedure")

    def test_same_family_distinct_procedure(self):
        raw=b"another synthetic document"
        body="Independent second text for a different procedure. "+" ".join("different"+str(i) for i in range(80))
        (self.base/"doc2").write_bytes(raw)
        (self.base/"text2").write_text(body,encoding="utf-8")
        other={**self.case,"id":"second","procedure":"different","title":"Second title",
               "source":"https://example.test/b.pdf","document":"doc2","document_sha256":digest(raw),
               "text":"text2","text_sha256":digest(body.encode()),"evidence":"Independent second text"}
        report,_=audit(self.manifest([self.case,other]),self.base,[])
        self.assertEqual(report["overlaps"],[{"case":"second","reason":"family","known":"synthetic"}])

    def test_abstention_not_true_negative(self):
        result=metrics([{"expected":True,"p":True},{"expected":True,"p":None},
                        {"expected":False,"p":False},{"expected":False,"p":None}],"p")
        self.assertEqual((result["recall"],result["specificity"],result["coverage"]),(.5,.5,.5))
