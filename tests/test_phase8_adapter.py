import unittest
from pib.phase8_adapter import adapt

def item(value,**kw):
    return {"value":value,"evidence":"synthetic evidence","source":"synthetic.pdf",**kw}

class NativeAdapterTests(unittest.TestCase):
    def test_explicit_native_fields(self):
        r=adapt({"id":"S99","native_row":{"recruitment_evidence":"select",
            "deadline":"2027-01-15","deadline_evidence":"explicit",
            "document_evidence":{"profession":item("Psicologo"),
              "external_access":item("allowed"),"degree":item("LM51"),
              "preferred_experience":item("esperienza")},
            "notice_details":{"deadline_time":"12:00",
              "totals":[item(None,amount=2000,basis="lordo")],
              "months":[item(None,months=12)]}}})
        f=r["fields"]
        self.assertEqual(f["act"][0]["kind"],"recruitment")
        self.assertEqual(f["deadline"][0]["date"],"2027-01-15")
        self.assertEqual(f["access"][0]["category"],"external")
        self.assertEqual(f["requirements"][0]["obligation"],"preferred")
        self.assertIn("requirements:unscoped_native_evidence",r["adapter_issues"])
        self.assertEqual(f["compensation"][0]["amount_eur"],"2000")
        self.assertEqual(f["duration"][0]["duration"],"12 months")
    def test_missing_stays_missing(self):
        r=adapt({"id":"S99","native_row":None,"expected":True})
        self.assertTrue(all(not v for v in r["fields"].values()))
    def test_amendment_link_scope(self):
        change={"type":"proroga","url":"https://example.test/a","original":"https://example.test/b"}
        r=adapt({"id":"S99","input_url":change["url"],"native_amendments":[change]})
        self.assertEqual(r["fields"]["act"][0]["kind"],"extension")
        r=adapt({"id":"S99","input_url":"https://example.test/c","native_amendments":[change]})
        self.assertEqual(r["fields"]["act"],[])
    def test_no_invented_compensation_or_deadline(self):
        r=adapt({"id":"S99","native_row":{"deadline":"2027-01-15",
            "document_evidence":{"profession":item("Psicologo")},
            "notice_details":{"totals":[item(None,amount=99,kind="massimo",basis="lordo stato"),
                {"amount":100}], "calculated_totals":[item(None,amount=500)]}}})
        self.assertEqual(r["fields"]["compensation"],[{
            "profile":"psicologo","amount_eur":None,"maximum_eur":"99",
            "unit":"total","basis":"gross_employer"}])
        self.assertEqual(r["fields"]["deadline"],[])
