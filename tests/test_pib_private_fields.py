import copy
import json
from pathlib import Path
import tempfile
import unittest
from pib.independent import digest
from pib.private_fields import template, validate_annotations, validate_value, frozen_manifest, FIELDS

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


class FieldManifestIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.root, self.corpus = base / "repo", base / "corpus"
        self.root.mkdir()
        self.corpus.mkdir()
        self.cases = []
        for i in range(100):
            cid = f"H{i+300:03d}"
            raw = f"synthetic original {i}".encode()
            text = " ".join(f"unique{i}_{j}" for j in range(90))
            doc, txt = cid + ".pdf", cid + ".txt"
            (self.corpus / doc).write_bytes(raw)
            (self.corpus / txt).write_bytes(text.encode())
            self.cases.append({"id":cid,"family":f"family{i}","procedure":f"procedure{i}",
                "source":f"https://example.test/{i}","kind":"synthetic","expected":i%2==0,
                "document":doc,"document_sha256":digest(raw),"text":txt,"text_sha256":digest(text.encode()),
                "title":f"Synthetic case {i}","evidence":text.split()[0],"reviewed_on":"2026-12-11",
                "review_status":"verified_full_document","family_audit":"checked"})
        self.manifest = {"schema_version":1,"role":"independent_holdout","status":"frozen",
                         "target":{"positive":50,"negative":50},"cases":self.cases}
        self.save_manifest()

    def save_manifest(self):
        (self.corpus / "manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")

    def test_complete_private_ground_truth_integration(self):
        sha, cases = frozen_manifest(self.root,self.corpus,known=[])
        obj = template(sha,cases)
        for row, case in zip(obj["cases"], cases):
            row.update(reviewed_on="2026-12-11",full_fields_reviewed=True)
            for f in FIELDS:
                row["fields"][f] = {"state":"not_applicable","reason":"Synthetic fixture","items":[]}
            row["fields"]["act"] = {"state":"present","reason":"Synthetic fixture","items":[
                {"value":{"kind":"recruitment" if case["expected"] else "ranking","original_reference":None},
                 "evidence":case["evidence"],"section":"p.1"}]}
        result = validate_annotations(obj,sha,cases)
        self.assertEqual(result["reviewed_cases"],100)
        self.assertEqual(result["state_counts"]["act"],{"present":100})
        self.assertFalse(result["scoring_executed"])
        self.assertFalse((self.corpus / "fields-frozen.json").exists())
        self.manifest["cases"][0]["reviewed_on"]="2026-12-10"
        self.save_manifest()
        new_sha, new_cases = frozen_manifest(self.root,self.corpus,known=[])
        with self.assertRaisesRegex(ValueError,"Manifest digest"):
            validate_annotations(obj,new_sha,new_cases)

    def test_collecting_partial_and_tampered_manifest_refused(self):
        self.manifest["status"]="collecting"
        self.save_manifest()
        with self.assertRaisesRegex(ValueError,"not ready"):
            frozen_manifest(self.root,self.corpus,known=[])
        self.manifest["status"]="frozen"
        self.manifest["cases"]=self.cases[:-1]
        self.save_manifest()
        with self.assertRaisesRegex(ValueError,"not ready"):
            frozen_manifest(self.root,self.corpus,known=[])
        self.manifest["cases"]=self.cases
        self.save_manifest()
        (self.corpus/"H300.pdf").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError,"hash mismatch"):
            frozen_manifest(self.root,self.corpus,known=[])
