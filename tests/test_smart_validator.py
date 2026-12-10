import unittest
from evidence import extract_evidence,linked_amendment
from validity import verify
from smart_validator import validate,validate_amendment
from notice_details import extract_details

URL="https://example.test/notice.pdf"
OTHER="https://example.test/annex.pdf"
PREF="Costituisce titolo preferenziale l’esperienza professionale di almeno 2 anni, anche non continuativi, con famiglie e minori."
def row(body):
    item={"url":URL,"primary_document_url":URL,"documents":[URL],"title":"Avviso pubblico psicologo","sector":"Scuole"}
    verify(item,[(URL,body)])
    item["document_evidence"]=extract_evidence([(URL,body)])
    item["notice_details"]=extract_details([(URL,body)],item.get("deadline_evidence"))
    return item

class SmartValidatorTests(unittest.TestCase):
    def test_preferred_is_not_generic_required_experience(self):
        body="Essere iscritti da almeno due anni all’albo professionale degli Psicologi. "+PREF
        item=row(body)
        self.assertIn("experience",item["document_evidence"])
        validate(item,[(URL,body)],original=URL)
        fields=item["document_evidence"]
        self.assertNotIn("experience",fields)
        self.assertIn("registration_seniority",fields)
        self.assertIn("preferred_experience",fields)

    def test_distinct_experience_is_preserved(self):
        body=PREF+" È richiesta comprovata esperienza in psicologia scolastica."
        item=row(body);validate(item,[(URL,body)],original=URL)
        self.assertIn("comprovata",item["document_evidence"]["experience"]["evidence"])

    def test_access_or_logic_not_mandatory_all(self):
        body="Requisiti di accesso (almeno uno tra quelli indicati): laurea, abilitazione, albo."
        item=row(body);validate(item,[(URL,body)],original=URL)
        self.assertEqual(item["smart_validation"]["access_list_logic"][0]["value"]["minimum"],1)

    def test_amendment_explicit_link_and_revocation(self):
        link="https://example.test/change"
        body="Il termine per la presentazione delle domande è prorogato al 20/01/2027."
        links=[("Bando originale",URL)]
        self.assertIsNone(linked_amendment("Proroga avviso",link,links,body).get("deadline"))
        self.assertEqual(validate_amendment("Proroga avviso",link,links,body)["deadline"],"2027-01-20")
        self.assertIsNone(validate_amendment("Proroga avviso",link,[],body))
        self.assertNotIn("deadline",validate_amendment("Revoca avviso",link,links,body))

    def test_hours_only_explicit_trusted_and_unique(self):
        item=row("Avviso pubblico psicologo.")
        validate(item,[(URL,"Fino ad un massimo di 40 ore."),(OTHER,"Fino ad un massimo di 100 ore.")],original=URL)
        self.assertEqual(item["notice_details"]["durations"][0]["hours"],40)
        self.assertTrue(item["notice_details"]["durations"][0]["maximum"])

    def test_alternatives_no_single_view_promotion_or_conflict_overwrite(self):
        item=row("Avviso pubblico psicologo.")
        report={"flags":[],"declared_pages":1,"processed_pages":1,"pages":[{"page":1,"flags":[]}]}
        view={"page":1,"engine":"raw","text":"Presentare domanda entro il 20/01/2027."}
        validate(item,[(URL,"Avviso pubblico psicologo.")],original=URL,views=[view],report=report)
        self.assertIsNone(item["deadline"])
        validate(item,[(URL,"Avviso pubblico psicologo.")],original=URL,views=[view,{**view,"engine":"pypdf"}],report=report)
        self.assertEqual(item["deadline"],"2027-01-20")
        self.assertEqual(item["smart_validation"]["deadline_recovered"]["page"],1)
        item=row("Presentare domanda entro il 21/01/2027.")
        validate(item,[(URL,"Presentare domanda entro il 21/01/2027.")],original=URL,views=[view],report=report)
        self.assertEqual(item["deadline"],"2027-01-21")
        self.assertTrue(item["smart_validation"]["deadline_review_required"])

    def test_alternative_flags_and_conflicts(self):
        item=row("Avviso pubblico psicologo.")
        view={"page":1,"engine":"raw","text":"Presentare domanda entro il 20/01/2027."}
        validate(item,[(URL,"Avviso pubblico psicologo.")],original=URL,views=[view,{**view,"engine":"pypdf"}],report={"flags":["page_limit"],"declared_pages":1,"processed_pages":1,"pages":[{"page":1,"flags":[]}]})
        self.assertIsNone(item["deadline"])
        validate(item,[(URL,"Avviso pubblico psicologo.")],original=URL,views=[view,{**view,"engine":"pypdf","text":"Presentare domanda entro il 22/01/2027."}],report={"flags":[],"declared_pages":1,"processed_pages":1,"pages":[{"page":1,"flags":[]}]})
        self.assertIsNone(item["deadline"])


    def test_scoped_deadlines_only_with_application_context(self):
        pair="1) le ore 10:00 del giorno 09/11/2026 per il personale interno e/o appartenente ad altre istituzioni scolastiche (collaborazioni plurime) 2) le ore 10:00 del giorno 12/11/2026 per il personale esterno."
        body="Le domande di partecipazione devono essere presentate entro i seguenti termini: "+pair
        item=row(body)
        validate(item,[(URL,body)],original=URL)
        self.assertEqual(item["deadline"],"2026-11-12")
        self.assertEqual(item["notice_details"]["deadline_time"],"10:00")
        self.assertTrue(item["smart_validation"]["audience_scope_verified"])
        self.assertEqual(len(item["smart_validation"]["audience_deadlines"]),2)
        item=row(pair)
        validate(item,[(URL,pair)],original=URL)
        self.assertIsNone(item["deadline"])
        self.assertFalse(item["smart_validation"]["audience_scope_verified"])
        item=row(body+" Presentare domanda entro il 20/11/2026.")
        validate(item,[(URL,body+" Presentare domanda entro il 20/11/2026.")],original=URL)
        self.assertFalse(item["smart_validation"]["audience_scope_verified"])

    def test_conflicting_view_prevents_false_expiry_and_reminder(self):
        from validity import set_status
        item=row("Presentare domanda entro il 01/12/2026.")
        report={"flags":[],"declared_pages":1,"processed_pages":1,"pages":[{"page":1,"flags":[]}]}
        view={"page":1,"engine":"raw","text":"Presentare domanda entro il 20/01/2027."}
        validate(item,[(URL,"Presentare domanda entro il 01/12/2026.")],original=URL,views=[view],report=report)
        self.assertEqual(set_status(item,"2026-12-10","now")["status"],"da ricontrollare")
        self.assertEqual(item["deadline"],"2026-12-01")

    def test_alternative_time_disagreement_not_confirmed(self):
        item=row("Avviso pubblico psicologo.")
        report={"flags":[],"declared_pages":1,"processed_pages":1,"pages":[{"page":1,"flags":[]}]}
        views=[{"page":1,"engine":"raw","text":"Presentare domanda entro le ore 12:00 del 20/01/2027."},
               {"page":1,"engine":"pypdf","text":"Presentare domanda entro le ore 14:00 del 20/01/2027."}]
        validate(item,[(URL,"Avviso pubblico psicologo.")],original=URL,views=views,report=report)
        self.assertIsNone(item["deadline"])
