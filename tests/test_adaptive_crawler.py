import unittest
from adaptive_crawler import profile_for,navigation_reason,contextual_candidate
from pib.adaptive_benchmark import compare_case,fixtures

class AdaptiveCrawlerTests(unittest.TestCase):
    def test_all_profiles_and_special_routes(self):
        for case in fixtures():
            self.assertEqual(profile_for(case["source"]).name,case["profile"])
        for src in [{"id":"inpa"},{"id":"burc"},{"id":"gazzetta"},{"source_type":"unisa_teaching"}]:
            self.assertEqual(profile_for(src).name,"special")

    def test_section_exact_and_same_origin(self):
        p=profile_for({"sector":"Sanità"})
        root="https://example.test/concorsi"
        self.assertEqual(navigation_reason(p,"Borse di studio e ricerca",root,"https://example.test/borse"),"section")
        self.assertIsNone(navigation_reason(p,"Borse di studio e ricerca",root,"https://other.test/borse"))
        self.assertIsNone(navigation_reason(p,"Borse di studio e ricerca",root,"https://example.test/bando.pdf"))
        self.assertIsNone(navigation_reason(p,"Borse di studio e ricerca per psicologi",root,"https://example.test/borse"))
        self.assertEqual(navigation_reason(p,"Pagina successiva",root,"https://example.test/concorsi?page=2"),"pagination")

    def test_no_special_portal_navigation_change(self):
        p=profile_for({"id":"inpa"})
        self.assertIsNone(navigation_reason(p,"Pagina successiva","https://example.test/1","https://example.test/2"))

    def test_context_profiles_not_interchangeable(self):
        self.assertTrue(contextual_candidate(profile_for({"sector":"Sanità"}),"Borsa di ricerca in salute mentale"))
        self.assertFalse(contextual_candidate(profile_for({"sector":"Scuole"}),"Borsa di ricerca in salute mentale"))

    def test_end_to_end_opportunities_and_negative_controls(self):
        for case in fixtures():
            with self.subTest(case=case["id"]):
                r=compare_case(case)
                self.assertEqual(r["baseline"]["matched"],1)
                self.assertEqual(r["adaptive"]["matched"],2)
                self.assertEqual(r["adaptive"]["negative"],0)
                self.assertEqual(r["adaptive"]["unexpected"],0)
                self.assertLessEqual(r["adaptive"]["requests"],16)


    def test_explicit_archive_next_not_article_navigation(self):
        p=profile_for({"sector":"Ordine professionale"})
        a="https://example.test/concorsi/"
        b="https://example.test/concorsi/page/2/"
        self.assertEqual(navigation_reason(p,"Successivo »",a,b),"pagination")
        self.assertIsNone(navigation_reason(p,"Successivo »",b,a))
        self.assertIsNone(navigation_reason(p,"Pagina successiva","https://example.test/eventi/uno","https://example.test/eventi/due"))
        self.assertIsNone(navigation_reason(p,"Successivo »",a,"https://example.test/concorsi/page/2/?search=altro"))
        self.assertEqual(navigation_reason(p,"Pagina successiva","https://example.test/archive?p=2","https://example.test/archive?p=3"),"pagination")
