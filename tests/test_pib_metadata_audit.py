import unittest
from pib.metadata_audit import audit_metadata

def candidate(i,family="shared",procedure=None,source=None):
    return {"id":i,"family":family,"procedure":procedure or i,
            "source":source or "https://example.test/"+i,"title":"Title "+i,"expected_provisional":True}

def reg(*cases):
    return {"role":"holdout_candidate_register","cases":list(cases),"quarantine":[]}

def capture(*cases):
    return {"role":"candidate_capture_only","classification_executed":False,"cases":list(cases)}

class MetadataAuditTests(unittest.TestCase):
    def test_family_across_batches(self):
        result=audit_metadata([reg(candidate("H001")),reg(candidate("H002"))],[])
        self.assertIn({"reason":"family","ids":["H001","H002"]},result["flags"])
        self.assertEqual(result["admitted"],0)

    def test_duplicate_id_rejected(self):
        with self.assertRaises(ValueError):
            audit_metadata([reg(candidate("H001")),reg(candidate("H001"))],[])

    def test_hash_across_batches_and_missing_capture(self):
        rows=[reg(candidate("H001","f1")),reg(candidate("H002","f2"),candidate("H003","f3"))]
        caps=[capture({"id":"H001","status":"evidence_missing","document_sha256":"same"}),
              capture({"id":"H002","status":"captured_pending_family_audit","document_sha256":"same","evidence_found":True})]
        result=audit_metadata(rows,caps)
        self.assertIn({"reason":"document_sha256","ids":["H001","H002"]},result["flags"])
        self.assertEqual((result["originals_recovered"],result["evidence_confirmed"]),(2,1))
        self.assertEqual(result["without_capture_report"],["H003"])

    def test_unknown_capture_rejected(self):
        with self.assertRaises(ValueError):
            audit_metadata([reg(candidate("H001"))],[capture({"id":"H002","status":"capture_failed"})])
