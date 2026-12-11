"""PIB 0.3: generalizable regressions and counterexamples, no fixture-specific URLs."""
import unittest
from scanner import classify, title_route
from compensation import extract_hourly
from evidence import external_access
from notice_details import extract_details
from validity import deadline, application_time

URL='https://example.edu.it/bando.pdf'

class PIBRegressions(unittest.TestCase):
    def test_annulment_is_not_a_call(self):
        title="Decreto di annullamento in autotutela dell’Avviso pubblico di selezione per uno psicologo"
        self.assertIsNone(title_route(title))
        self.assertIsNone(classify(title,"L’avviso originario prevedeva candidature entro il 20 dicembre 2026."))
        self.assertTrue(classify("Nuovo avviso di selezione per esperto psicologo dopo annullamento della procedura precedente",
                                 "Le domande devono pervenire entro il 20 dicembre 2026."))
    def test_training_admission_not_employment(self):
        body="Laurea magistrale in Psicologia. Contributo di iscrizione € 500."
        self.assertIsNone(classify("Concorso per l’ammissione al Corso di Perfezionamento in Psicologia Scolastica",body))
        self.assertTrue(classify("Avviso pubblico per il reclutamento di uno psicologo formatore per un corso di perfezionamento",
                                 "Le domande devono pervenire entro il 20 dicembre 2026."))
    def test_scientific_collaboration_numbered_role(self):
        title="Selezione pubblica per contratti di collaborazione scientifica per esperti esterni"
        self.assertTrue(classify(title,"A) Psicologo con esperienza in counselling. B) Ricercatore."))
        self.assertIsNone(classify(title,"A) Biologo. B) Ricercatore."))
    def test_ambulatory_branch_requires_role(self):
        title="Avviso di pubblicazione incarichi specialistica ambulatoriale IV trimestre"
        self.assertTrue(classify(title,"Branca Psicologia. Le necessità assistenziali richiedono uno Psicologo."))
        self.assertIsNone(classify(title,"Branca Cardiologia. Le necessità assistenziali richiedono un cardiologo."))
    def test_hourly_formats(self):
        for body,amount in [
            ("Compenso orario onnicomprensivo, pari ad € 40,00.",40),
            ("Compenso: 70,00 (settanta/00) euro/ora omnicomprensivo.",70),
            ("La misura del compenso orario è stabilita in euro 30,00 omnicomprensivi.",30)]:
            with self.subTest(body=body):
                self.assertEqual({r["amount"] for r in extract_hourly(body,URL)},{amount})
        self.assertEqual(extract_hourly("Contributo di iscrizione 500 euro.",URL),[])
    def test_prior_awards_distinct_from_current(self):
        body="VISTI gli incarichi attribuiti a: DSGA, compenso orario € 27,00. Art. 2 Compenso orario € 65,00."
        self.assertEqual({r["amount"] for r in extract_hourly(body,URL)},{65})
        body="Art. 1 Compenso orario psicologo € 65,00. Art. 2 Compenso orario tutor € 30,00."
        self.assertEqual({r["amount"] for r in extract_hourly(body,URL)},{65,30})
    def test_maximum_and_explicit_budget(self):
        d=extract_details([(URL,"L’incarico si compone di massimo 125 ore; compenso orario onnicomprensivo, pari ad € 40,00.")])
        self.assertEqual(d["calculated_totals"][0]["amount"],5000)
        d=extract_details([(URL,"L’importo complessivo per il compenso disponibile in bilancio è pari a € 414,30.")])
        self.assertEqual(d["totals"][0]["amount"],414.3)
        self.assertEqual(extract_details([(URL,"Finanziamento del progetto € 5000.")])["totals"],[])
    def test_access_priorities_and_restrictions(self):
        for body,status in [
            ("Prioritariamente rivolto al personale interno e, in subordine, al personale esterno.","conditional"),
            ("Solo in caso di assenza di candidature interne o in collaborazione plurima sarà escussa la graduatoria per esperti aventi presentato istanza di partecipazione come lavoro autonomo.","conditional"),
            ("Avviso di selezione interna per il reclutamento, tra il personale docente in servizio con contratto a tempo indeterminato presso l’Istituto, di nove tutor.","restricted")]:
            with self.subTest(body=body):
                self.assertEqual(external_access([(URL,body)])["value"],status)
        self.assertIsNone(external_access([(URL,"In futuro si valuterà una nuova procedura per il personale esterno.")]))
    def test_deadline_context_guard_unchanged(self):
        self.assertEqual(deadline("entro le ore 13 del giorno 12 gennaio 2027"),(None,None))
        day,proof=deadline("Le candidature devono pervenire entro le ore 13 del giorno 12 gennaio 2027.")
        self.assertEqual((day,application_time(proof)),("2027-01-12","13:00"))
        self.assertEqual(deadline("L'incarico termina il 12 gennaio 2027."),(None,None))
