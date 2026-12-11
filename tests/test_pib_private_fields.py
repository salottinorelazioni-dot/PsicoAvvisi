import copy
import unittest
from pib.private_fields import template, validate_annotations, validate_value, FIELDS

class PrivateFieldsTests(unittest.TestCase):
    def setUp(self):
        self.sha = "a"*64
        self.cases = [{"id": "H900", "document_sha256": "b"*64, "text_sha256": "c"*64,
                       "body": "Synthetic recruitment. Deadline 31 January. External applicants. Hourly remuneration 40 euro."}]
        self.obj = template(self.sha, self.cases)
        self.row = self.obj["cases"][0]
        self.row.update(reviewed_on="2026-12-11", full_fields_reviewed=True)
        for f in FIELDS:
            self.row["fields"][f] = {"state": "not_applicable", "reason": "Synthetic review", "items": []}
        self.present("act", {"kind": "recruitment", "original_reference": None}, "Synthetic recruitment")

    def present(self, field, value, evidence):
        self.row["fields"][field] = {"state": "present", "reason": "Synthetic review",
            "items": [{"value": value, "section": "p.1", "evidence": evidence}]}

    def validate(self):
        return validate_annotations(self.obj, self.sha, self.cases)

    def test_blank_template_not_ready(self):
        blank = template(self.sha, self.cases)
        self.assertTrue(all(f["state"] == "unreviewed" for f in blank["cases"][0]["fields"].values()))
        with self.assertRaises(ValueError):
            validate_annotations(blank, self.sha, self.cases)

    def test_manifest_and_document_binding(self):
        with self.assertRaisesRegex(ValueError, "Manifest digest"):
            validate_annotations(self.obj, "x"*64, self.cases)
        self.row["document_sha256"] = "x"*64
        with self.assertRaisesRegex(ValueError, "Document/text"):
            self.validate()

    def test_all_cases_exactly_once(self):
        self.obj["cases"].append(copy.deepcopy(self.row))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.validate()
        self.obj["cases"] = []
        with self.assertRaisesRegex(ValueError, "Every frozen case"):
            self.validate()

    def test_evidence_and_locator(self):
        self.present("access", {"profile":"psychologist", "category":"external"}, "unrelated text")
        with self.assertRaisesRegex(ValueError, "Evidence not found"):
            self.validate()
        self.row["fields"]["access"]["items"][0].update(evidence="External applicants", section="")
        with self.assertRaisesRegex(ValueError, "Page or section"):
            self.validate()

    def test_states_are_distinct(self):
        self.row["fields"]["deadline"] = {"state":"absent", "reason":"No applicable date found", "items":[]}
        self.row["fields"]["compensation"] = {"state":"ambiguous", "reason":"Conflicting figures",
             "items":[{"value":None,"section":"p.1","evidence":"40 euro"}]}
        result = self.validate()
        self.assertEqual(result["state_counts"]["deadline"], {"absent":1})
        self.assertEqual(result["state_counts"]["duration"], {"not_applicable":1})
        self.assertEqual(result["state_counts"]["compensation"], {"ambiguous":1})
        self.assertFalse(result["scoring_executed"])
        self.row["fields"]["compensation"]["items"][0]["value"] = "40"
        with self.assertRaisesRegex(ValueError, "must not assert"):
            self.validate()

    def test_deadline_date_time_and_relative(self):
        v = {"audience":"external", "date":"2027-01-31", "time":"12:30", "relative_rule":None}
        validate_value("deadline", v)
        validate_value("deadline", {**v, "date":None, "relative_rule":"15 days after publication"})
        for changes in ({"date":"2027-02-31"},{"time":"25:00"},{"date":None},{"date":"20270131"}):
            with self.assertRaises(ValueError):
                validate_value("deadline", {**v, **changes})

    def test_multi_profile_and_amounts(self):
        value = {"profile":"psychologist", "amount_eur":"40.00", "maximum_eur":None,
                 "unit":"hour", "basis":"gross"}
        self.present("compensation", value, "40 euro")
        self.row["fields"]["compensation"]["items"].append({"value":{**value,"profile":"psychotherapist"},
            "section":"p.1","evidence":"40 euro"})
        self.assertEqual(self.validate()["state_counts"]["compensation"], {"present":1})
        for changes in ({"amount_eur":"NaN"},{"amount_eur":40},{"maximum_eur":"20"},{"unit":"unknown"}):
            with self.assertRaises(ValueError):
                validate_value("compensation",{**value,**changes})

    def test_required_preferred_and_access(self):
        validate_value("requirements", {"profile":"psychologist","obligation":"mandatory","requirement":"degree"})
        validate_value("requirements", {"profile":"psychologist","obligation":"preferred","requirement":"experience"})
        validate_value("access", {"profile":"psychologist","category":"internal_priority_external"})
        with self.assertRaises(ValueError):
            validate_value("requirements", {"profile":"psychologist","obligation":"maybe","requirement":"degree"})

    def test_no_unreviewed_or_absent_act(self):
        self.row["fields"]["act"]["state"] = "unreviewed"
        with self.assertRaises(ValueError):
            self.validate()
        self.row["fields"]["act"] = {"state":"absent","reason":"unknown","items":[]}
        with self.assertRaisesRegex(ValueError,"Act cannot be absent"):
            self.validate()
