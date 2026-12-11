import unittest
from datetime import datetime,timezone
from email.utils import formatdate
from source_memory import SourceMemory,freshness,digest,MemoryDeferred,MAX_FRESH_SECONDS
from pib.sourcememory_benchmark import compare,fixture_poppler,retry_recovery
from unittest.mock import patch

NOW=1796886000
URL="https://example.test/avviso.pdf"
SRC={"id":"demo","url":"https://example.test/list","sector":"Scuole"}
H={"Date":formatdate(NOW,usegmt=True),"Cache-Control":"public, max-age=604800, immutable","ETag":'"tag"'}
HASH="a"*64

class SourceMemoryTests(unittest.TestCase):
    def prior(self):
        return {"source_id":"demo","url":URL,"title":"Avviso pubblico psicologo","documents":[URL],
                "primary_document_url":URL,"validity_version":2,"filter_version":99,"positions_version":1,
                "deadline_document_read":True,"deadline_source":URL,"deadline_evidence":"entro il 01/01/2025",
                "recruitment_evidence":"selezione","compensation_checked":True,"status":"scaduto",
                "deadline":"2025-01-01","primary_hashes":[HASH],"document_etag":'"tag"'}

    def memory(self):
        m=SourceMemory(SRC,now=NOW)
        m.remember_pdf(URL,HASH,H,complete=True)
        return m

    def test_explicit_freshness_and_limits(self):
        self.assertEqual(freshness(H,NOW),NOW+MAX_FRESH_SECONDS)
        for changes in [{"Cache-Control":"public, max-age=604800"},{"Cache-Control":"public, immutable, max-age=604800, no-cache"},{"Vary":"Cookie"},{"Set-Cookie":"session=secret"},{"Age":"604801"},{"Date":"invalid"}]:
            self.assertIsNone(freshness({**H,**changes},NOW))
        self.assertIsNone(freshness({**H,"Cache-Control":"public, immutable, max-age=3600","Age":"3600"},NOW))

    def test_persistent_metadata_and_identity(self):
        state=self.memory().checkpoint("school","ok")
        self.assertNotIn(URL,str(state))
        self.assertNotIn('"tag"',str(state))
        m=SourceMemory(SRC,state,now=NOW+86400)
        self.assertTrue(m.reusable(SRC,self.prior()["title"],URL,self.prior(),"2026-12-10",99))
        self.assertFalse(SourceMemory({**SRC,"url":"https://example.test/new"},state,now=NOW+86400).records)
        self.assertFalse(SourceMemory(SRC,state,now=NOW+MAX_FRESH_SECONDS).records)

    def test_uncertain_or_active_or_changed_never_reused(self):
        m=self.memory()
        for change in [{"deadline":"2027-01-01"},{"deadline":None},{"deadline_conflicts":[{}]},{"amendment":{},"replaced_by":{"type":"proroga"}},{"document_etag":'"changed"'},{"primary_hashes":["b"*64]},{"deadline_document_read":False},{"positions":[{}]},{"status":"da ricontrollare"},{"filter_version":98},{"primary_document_url":None}]:
            self.assertFalse(m.reusable(SRC,self.prior()["title"],URL,{**self.prior(),**change},"2026-12-10",99),change)
        self.assertFalse(m.reusable(SRC,"Nuovo titolo",URL,self.prior(),"2026-12-10",99))
        self.assertFalse(m.reusable(SRC,self.prior()["title"],URL,self.prior(),"2026-12-10",99,update=True))

    def test_retry_after_persisted_and_expires(self):
        m=SourceMemory(SRC,now=NOW)
        m.note_http(URL,429,{"Retry-After":"90000"})
        state=m.checkpoint("school","partial")
        m=SourceMemory(SRC,state,now=NOW+86400)
        with self.assertRaises(MemoryDeferred):m.before_request(URL)
        m.before_request("https://example.test/other.pdf")
        m=SourceMemory(SRC,state,now=NOW+90000)
        m.before_request(URL)
        self.assertFalse(m.records)
        m.note_http(URL,404,{"Retry-After":"99999"})
        self.assertFalse(m.records)

    def test_multi_day_end_to_end(self):
        # Unit suite remains deterministic on systems without native PDF tools.
        # The dedicated CLI benchmark below in CI runs actual Poppler.
        with patch('multi_pdf.poppler',side_effect=fixture_poppler):
            report=compare()
        self.assertTrue(report["gate_passed"],report)
        self.assertEqual(report["baseline"]["confirmed"],report["memory"]["confirmed"])
        self.assertEqual(report["baseline"]["catalog"],report["memory"]["catalog"])
        self.assertLess(report["memory"]["requests"],report["baseline"]["requests"])


    def test_temporary_refusal_preserves_proof_and_retries(self):
        with patch("multi_pdf.poppler",side_effect=fixture_poppler):
            result=retry_recovery()
        self.assertTrue(result["passed"],result)
