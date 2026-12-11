import unittest
from pib.phase8_fields import normalize,field_score
from pib.private_fields import FIELDS

def annotation(cid,field,values):
    return {"id":cid,"fields":{f:{"state":"present" if f==field else "not_applicable",
            "items":[{"value":v} for v in values] if f==field else []} for f in FIELDS}}
def pay(profile="psicologo",amount="35.00",unit="hour",basis="gross"):
    return {"profile":profile,"amount_eur":amount,"maximum_eur":None,"unit":unit,"basis":basis}
def deadline(day="2026-12-20",time="24:00"):
    return {"audience":"external","date":day,"time":time,"relative_rule":None}
class FieldsTests(unittest.TestCase):
    def test_midnight_and_amount_normalization(self):
        self.assertEqual(normalize("deadline",deadline()),normalize("deadline",deadline("2026-12-21","00:00")))
        self.assertEqual(normalize("compensation",pay(amount="35")),normalize("compensation",pay(amount="35.00")))
    def test_profile_unit_basis_are_not_interchangeable(self):
        a=normalize("compensation",pay())
        for v in (pay(profile="tutor"),pay(unit="total"),pay(basis="net")):
            self.assertNotEqual(a,normalize("compensation",v))
    def test_missing_and_review_only_are_errors(self):
        t=[annotation("a","compensation",[pay()]),annotation("b","compensation",[pay()])]
        r=field_score(t,[{"id":"a","fields":{"compensation":[pay()]}}],{"a":False,"b":True},{"a":True,"b":True})["compensation"]
        self.assertEqual(r["exact_accuracy"],0)
        self.assertEqual(r["missing_items"],2)
        self.assertEqual(r["conditional_exact_accuracy"],0)
    def test_extra_value_fails_document_exactness(self):
        r=field_score([annotation("a","compensation",[pay()])],
                      [{"id":"a","fields":{"compensation":[pay(),pay("tutor")]}}],{"a":True},{"a":True})["compensation"]
        self.assertEqual(r["exact_accuracy"],0)
        self.assertEqual(r["item_recall"],1)
        self.assertEqual(r["item_precision"],.5)
    def test_full_multi_profile_set(self):
        v=[pay(),pay("psicoterapeuta",amount="45")]
        r=field_score([annotation("a","compensation",v)],[{"id":"a","fields":{"compensation":v[::-1]}}],{"a":True},{"a":True})
        self.assertEqual(r["compensation"]["exact_accuracy"],1)
        self.assertIsNone(r["deadline"]["exact_accuracy"])
    def test_spurious_and_ambiguous_separate(self):
        t=annotation("a","compensation",[pay()])
        t["fields"]["deadline"]={"state":"ambiguous","items":[{"value":None}]}
        p={"id":"a","fields":{"deadline":[deadline()],"access":[{"profile":"psicologo","category":"external"}]}}
        r=field_score([t],[p],{"a":True},{"a":True})
        self.assertEqual(r["deadline"]["ambiguous_asserted"],1)
        self.assertIsNone(r["deadline"]["exact_accuracy"])
        self.assertEqual(r["access"]["spurious_rate"],1)
    def test_unknown_duplicate_invalid_prediction(self):
        t=[annotation("a","compensation",[pay()])]
        p={"id":"a","fields":{"compensation":[pay(),pay(amount="35")]}}
        with self.assertRaises(ValueError):field_score(t,[p],{"a":True},{"a":True})
        with self.assertRaises(ValueError):field_score(t,[{"id":"x","fields":{}}],{},{"a":True})

    def test_correct_negative_act_can_be_identified_without_confirmation(self):
        val={"kind":"ranking","original_reference":None}
        t=annotation("a","act",[val])
        p={"id":"a","fields":{"act":[val]}}
        self.assertEqual(field_score([t],[p],{"a":False},{"a":False})["act"]["exact_accuracy"],1)
        self.assertEqual(field_score([t],[],{"a":False},{"a":False})["act"]["exact_accuracy"],0)
