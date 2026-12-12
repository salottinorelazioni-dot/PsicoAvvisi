import unittest
from unittest.mock import Mock,patch
from hybrid import HybridAssessor,combine,nb_signal,review_sort_key,load_training
from supervised_model import fit
from scanner import Crawler

class HybridTests(unittest.TestCase):
    def setUp(self):
        self.body="Requisiti di accesso: colloqui di ascolto, sostegno relazionale e regolazione emotiva."
        self.title="Concorso pubblico per il Centro Famiglia"
        self.model=fit([{"expected":True,"group":"a","text":self.title+" "+self.body},
                        {"expected":False,"group":"b","text":"graduatoria finale verbale esito commissione conclusa"}])
    def test_pinned_development(self):
        rows=load_training()
        self.assertTrue(all(r["id"].startswith("review-") for r in rows))
        self.assertEqual(len({r["expected"] for r in rows}),2)
    def test_votes_conflict_never_veto(self):
        for nb,e5 in [(0.5,-0.1),(-0.5,0.1)]:
            v=combine(nb,e5)
            self.assertTrue(v["conflict"])
            self.assertTrue(v["review_recommended"])
        self.assertFalse(combine(-0.5,-0.1)["review_recommended"])
        self.assertFalse(combine(None,None)["review_recommended"])
    def test_unknown_text_abstains(self):
        self.assertIsNone(nb_signal(self.model,"zzzz yyy xxx"))
    def test_nb_budget_and_missing_e5(self):
        h=HybridAssessor(self.model,maximum=1)
        r=h.assess(self.title,self.body)
        self.assertTrue(r["review_recommended"])
        self.assertIsNone(r["margin"])
        self.assertIn(r["passage"],self.body)
        self.assertIsNone(h.assess(self.title,self.body))
        self.assertEqual(h.scored,1)
    def test_e5_positive_retained_even_if_nb_negative(self):
        e=Mock(error=None)
        e.assess.return_value={"margin":0.07,"passage":self.body}
        h=HybridAssessor(self.model,e)
        with patch("hybrid.nb_signal",return_value={"margin":-0.5,"coverage":1,"matched":10}):
            r=h.assess(self.title,self.body)
        self.assertTrue(r["review_recommended"])
        self.assertTrue(r["hybrid"]["conflict"])
        self.assertEqual(r["margin"],0.07)
    def test_failure_fallback(self):
        e=Mock(error=None)
        e.assess.side_effect=RuntimeError("test")
        h=HybridAssessor(self.model,e)
        r=h.assess(self.title,self.body)
        self.assertTrue(r["review_recommended"])
        self.assertEqual(h.e5_errors,1)
    def test_sort_preserves_legacy_e5(self):
        rows=[{"margin":None,"url":"a"},{"margin":0.04,"url":"b"},{"margin":0.09,"url":"c"}]
        self.assertEqual([x["url"] for x in sorted(rows,key=review_sort_key)],["c","b","a"])
    def scan(self,title,body,engine,burc=False):
        base="https://ente.example.it/albo";link="https://ente.example.it/bandi/caso";doc="https://ente.example.it/files/bando.pdf"
        src={"id":"test","name":"Ente","province":"Napoli","sector":"Enti pubblici","url":base,"semantic_pilot":True}
        if burc:
            src.pop("semantic_pilot")
            src["burc_reference_codes"]=["NAIC000001"]
        crawler=Crawler(10,semantic=engine)
        self.addCleanup(crawler.session.close)
        responses={base:("html","",[(title,link)],base),link:("html","",[("Bando",doc)],link),doc:("pdf",body,[],doc)}
        with patch.object(crawler,"get",side_effect=responses.__getitem__):
            return crawler.scan(src)
    def test_nb_only_is_review_not_catalogue(self):
        rows,diag=self.scan(self.title,self.body,HybridAssessor(self.model))
        self.assertEqual(rows,[])
        self.assertTrue(diag["semantic_reviews"][0]["hybrid"]["review_recommended"])
    def test_rule_positive_immune_to_model(self):
        h=Mock()
        rows,diag=self.scan(self.title,"Requisiti di accesso: laurea magistrale in Psicologia (LM-51).",h)
        self.assertEqual(len(rows),1)
        h.assess.assert_not_called()
    def test_internal_not_promoted(self):
        h=Mock()
        rows,diag=self.scan(self.title,"Riservato al personale già in servizio presso l’ente.",h)
        self.assertEqual(rows,[])
        h.assess.assert_not_called()

    def test_reconciled_school_enables_advisory_review_not_catalogue(self):
        rows,diag=self.scan(self.title,self.body,HybridAssessor(self.model),burc=True)
        self.assertEqual(rows,[])
        self.assertTrue(diag["semantic_reviews"][0]["hybrid"]["review_recommended"])
        self.assertFalse(diag["semantic_reviews"][0]["hybrid"]["catalog_authority"])
    def test_reconciled_school_does_not_make_internal_call_eligible(self):
        h=Mock()
        rows,diag=self.scan(self.title,"Riservato al personale già in servizio presso l’ente.",h,burc=True)
        self.assertEqual(rows,[])
        h.assess.assert_not_called()
