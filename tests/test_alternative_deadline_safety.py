"""Synthetic regressions for cross-page disagreement in alternative extraction."""
import unittest
from smart_validator import validate
from validity import verify,set_status
from notice_details import extract_details

URL="https://example.test/notice.pdf"
BODY="Avviso pubblico psicologo."
QUALITY={"flags":[],"declared_pages":2,"processed_pages":2,
         "pages":[{"page":1,"flags":[]},{"page":2,"flags":[]}]}

def row():
    result={"url":URL,"primary_document_url":URL,"documents":[URL],
            "title":BODY,"sector":"Scuole","last_seen":"2026-12-10"}
    verify(result,[(URL,BODY)])
    result["notice_details"]=extract_details([(URL,BODY)],result.get("deadline_evidence"))
    return result

def view(page,engine,hour=None,day="20"):
    text=f"Presentare domanda entro le ore {hour} del {day}/01/2027." if hour else f"Presentare domanda entro il {day}/01/2027."
    return {"page":page,"engine":engine,"text":text}

def run(views):
    r=row()
    validate(r,[(URL,BODY)],original=URL,views=views,report=QUALITY)
    return r

class AlternativeDeadlineSafetyTests(unittest.TestCase):
    def test_conflicting_time_across_pages_blocks_recovery(self):
        r=run([view(1,"raw","12:00"),view(1,"pypdf","12:00"),view(2,"raw","14:00")])
        self.assertIsNone(r["deadline"])
        self.assertTrue(r["smart_validation"]["deadline_review_required"])
        self.assertEqual(set_status(r,"2026-12-10","2026-12-10")["status"],"da ricontrollare")

    def test_conflicting_dates_across_pages_blocks_recovery(self):
        r=run([view(1,"raw","12:00"),view(1,"pypdf","12:00"),view(2,"raw","12:00","21")])
        self.assertIsNone(r["deadline"])
        self.assertTrue(r["smart_validation"]["deadline_review_required"])

    def test_confirmed_time_preferred_to_date_only_on_another_page(self):
        r=run([view(1,"raw"),view(1,"pypdf"),view(2,"raw","12:00"),view(2,"pypdf","12:00")])
        self.assertEqual(r["deadline"],"2027-01-20")
        self.assertEqual(r["notice_details"]["deadline_time"],"12:00")
        self.assertEqual(r["smart_validation"]["deadline_recovered"]["page"],2)

    def test_date_only_consensus_still_recovers(self):
        r=run([view(1,"raw"),view(1,"pypdf"),view(2,"raw")])
        self.assertEqual(r["deadline"],"2027-01-20")
        self.assertIsNone(r["notice_details"]["deadline_time"])
