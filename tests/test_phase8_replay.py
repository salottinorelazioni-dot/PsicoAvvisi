import unittest
from pib.phase8_replay import CANDIDATE,FIXTURES,INPUT_KEYS,PINS,classification,validate_inputs,version_pins

class ReplayTests(unittest.TestCase):
    def inputs(self):
        return [{k:v for k,v in c.items() if k in INPUT_KEYS} for c in FIXTURES]
    def test_blind_inputs(self):
        validate_inputs(self.inputs())
        with self.assertRaises(ValueError):validate_inputs(list(FIXTURES))
    def test_non_synthetic_and_duplicate_refused(self):
        a=self.inputs();a[0]["id"]="H001"
        with self.assertRaises(ValueError):validate_inputs(a)
        a=self.inputs();a[1]["id"]=a[0]["id"]
        with self.assertRaises(ValueError):validate_inputs(a)
    def test_review_is_not_confirmation_and_missing_positive_counts(self):
        r=classification({"a":True,"b":True,"c":False,"d":False},[
            {"id":"a","confirmed":False,"review_only":True},
            {"id":"c","confirmed":True,"review_only":False},
            {"id":"d","confirmed":False,"review_only":True}])
        self.assertEqual((r["tp"],r["fp"],r["tn"],r["fn"]),(0,1,1,2))
        self.assertEqual(r["confirmed_or_review_recall"],.5)
        self.assertEqual(r["missing_predictions"],1)
        self.assertEqual(r["f1"],0)
    def test_duplicate_unknown_and_double_prediction(self):
        a={"id":"a","confirmed":True,"review_only":False}
        for rows in ([a,a],[{**a,"id":"b"}],[{**a,"review_only":True}]):
            with self.assertRaises(ValueError):classification({"a":True},rows)
    def test_zero_denominator_not_perfect(self):
        r=classification({"a":False},[])
        self.assertIsNone(r["precision"])
        self.assertIsNone(r["recall"])
        self.assertIsNone(r["f1"])
    def test_candidate_pin_is_explicit_and_distinct(self):
        self.assertEqual(version_pins(),PINS)
        self.assertEqual(version_pins("a"*40)[CANDIDATE],"a"*40)
        for invalid in ("main","a"*39,PINS["Hybrid-1"]):
            with self.assertRaises(ValueError):version_pins(invalid)
