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

    def test_scored_experience_is_not_an_unscoped_requirement(self):
        body="Esperienza professionale di almeno 2 anni: 5 punti."
        item=row(body)
        validate(item,[(URL,body)],original=URL)
        self.assertNotIn("experience",item.get("document_evidence",{}))
        self.assertEqual(item["smart_validation"]["scored_mentions"][0]["source"],URL)
        body+=" È richiesta comprovata esperienza in psicologia scolastica."
        item=row(body)
        validate(item,[(URL,body)],original=URL)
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


    def test_role_hours_are_balanced_not_combined(self):
        item=row("Avviso pubblico psicologo.")
        body="Figure coinvolte: Esperti esterni per 25 ore (10 ore Esperto Ginecologo - 15 ore Esperto Psicologo)."
        validate(item,[(URL,body)],original=URL)
        self.assertEqual([(x["role"],x["hours"]) for x in item["smart_validation"]["role_allocations"]],[("ginecologo",10),("psicologo",15)])
        self.assertTrue(item["smart_validation"]["role_allocation_review_required"])
        self.assertNotIn("role_allocations",validate(row("Avviso pubblico psicologo."),[(URL,body.replace("25 ore","30 ore"))],original=URL).get("smart_validation",{}))

    def test_operative_change_not_historical_or_partial(self):
        from smart_validator import amendment_document
        self.assertIsNone(amendment_document("Revoca parziale avviso",URL,"DISPONE di revocare il seguente avviso di selezione."))
        self.assertIsNone(amendment_document("Avviso pubblico",URL,"Il contratto può essere revocato."))
        result=amendment_document("Proroga avviso",URL,"Vista la precedente data. DISPONE. Il termine ultimo di presentazione della domanda è fissato per il 19 maggio 2022 alle ore 12:30.")
        self.assertEqual(result["deadline"],"2022-05-19")
        self.assertEqual(result["deadline_time"],"12:30")

    def test_co_published_revocation_requires_same_protocol(self):
        from smart_validator import co_published_amendment
        change="https://example.test/revoca.pdf"
        page="https://example.test/dettaglio"
        links=[("Bando psicologo_prot",URL),("Revoca in autotutela bando Psicologo",change)]
        body="Oggetto: revoca. Richiamato avviso Prot. N. 2463 del 23/11/2020. DISPONE di revocare in autotutela il seguente Avviso di selezione Prot. N. 2463 del 23/11/2020."
        parts=[(URL,"Prot. 0002463 del 23/11/2020\nBando psicologo."),(change,body)]
        result=co_published_amendment("Bando sportello",page,links,parts)
        self.assertTrue(result["identity_verified"])
        self.assertEqual(result["original"],URL)
        parts[0]=(URL,"Prot. 0009999 del 23/11/2020\nBando psicologo.")
        self.assertFalse(co_published_amendment("Bando sportello",page,links,parts)["identity_verified"])
        self.assertIsNone(co_published_amendment("Bando sportello",page,links+[( "Avviso psicologo",OTHER)],parts))


    def test_attachment_rectification_does_not_invent_new_deadline(self):
        from smart_validator import amendment_document
        body="Oggetto: Rettifica allegati avviso pubblico. DECRETA la dissociazione del modello B – Dichiarazione dei titoli erroneamente pubblicato e la ripubblicazione del modello esatto."
        r=amendment_document("Rettifica allegati",URL,body)
        self.assertEqual(r["scope"],"attachment_only")
        self.assertNotIn("deadline",r)

    def test_common_rate_computed_not_declared_role_total(self):
        from smart_validator import role_allocations
        body="Figure coinvolte: Esperti esterni per 25 ore (10 ore Esperto Ginecologo - 15 ore Esperto Psicologo). Art. 4 – Importi. L'attività ai tre esperti sarà retribuita per le ore di effettivo impegno, per le quali sarà corrisposto un compenso orario pari a: 70,00 euro/ora."
        r=role_allocations([(URL,body)],URL)
        self.assertEqual({i["role"]:i["calculated_eur"] for i in r["role_allocations"]},{"ginecologo":700,"psicologo":1050})
        self.assertNotIn("declared_total",r)


    def test_fragmented_common_rate_from_layout(self):
        from smart_validator import role_allocations
        body="Figure coinvolte: Esperti esterni per 25 ore (10 ore Esperto Ginecologo - 15 ore Esperto Psicologo). Art. 4 – Importi. L'attività a i t r e e s pe r t i sarà retribuita per le ore di effettivo impegno, per le quali sarà corrisposto un compenso orario pari a: 70,00 euro/ora."
        r=role_allocations([(URL,body)],URL)
        self.assertEqual({i["role"]:i["calculated_eur"] for i in r["role_allocations"]},{"ginecologo":700,"psicologo":1050})


    def test_protocol_cancel_does_not_close_replacement_or_other_date(self):
        from smart_validator import match_verified_cancellations
        from evidence import apply_amendments
        from validity import set_status
        act="DECRETO DI ANNULLAMENTO\nDECRETA\n di annullare d'ufficio le procedure relative all'avviso di selezione (Prot. n. 1305 del 28/03/2022 e Prot. n. 1655 del 22/04/2022); di ripubblicare l'avviso."
        old="Prot. 1305    Comune 28/03/2022\nAvviso di selezione psicologo"
        new="Prot. 1716    Comune 27/04/2022\nAvviso di selezione psicologo"
        other="Prot. 1305    Comune 28/03/2023\nAvviso di selezione psicologo"
        a,b,d=URL,OTHER,"https://example.test/other.pdf"
        updates=match_verified_cancellations([("Annullamento avviso", "https://example.test/act.pdf",act)],[(a,old),(b,new),(d,other)])
        self.assertEqual([x["original"] for x in updates],[a])
        rows=[{"url":u,"source_id":"school","sector":"Scuole","deadline":"2027-01-20","deadline_source":u,"deadline_evidence":"domanda entro il 20/01/2027","last_seen":"now","validity_version":2} for u in (a,b,d)]
        apply_amendments(rows,[{"id":"school","amendments":updates}])
        for item in rows:set_status(item,"2026-12-10","now")
        self.assertEqual([x["status"] for x in rows],["annullato","scadenza rilevata","scadenza rilevata"])
        self.assertFalse(match_verified_cancellations([("Annullamento avviso","https://example.test/act.pdf",act)],[(a,old),(b,old)]))
        self.assertFalse(match_verified_cancellations([("Annullamento parziale avviso","https://example.test/act.pdf",act)],[(a,old)]))

    def test_combined_cancellation_operative_not_recital(self):
        from smart_validator import cancellation_fact
        body="Oggetto: annullamento/revoca avviso.\nDETERMINA\n di disporre, ai sensi della legge, l'annullamento/la revoca in autotutela della Determina di indizione prot. n. 0011893/U del 27/10/2026 e del relativo Avviso pubblico esterno di selezione per esperto psicologo; di disporre la pubblicazione."
        result=cancellation_fact("Annullamento/revoca avviso",URL,body)
        self.assertEqual(result["type"],"annullamento")
        self.assertEqual(result["protocol_refs"],[["11893","2026-10-27"]])
        self.assertIsNone(cancellation_fact("Revoca avviso",URL,"VISTA la revoca dell'avviso. DECRETA di pubblicare il nuovo avviso di selezione."))

    def test_cancellation_title_does_not_match_replacement(self):
        from smart_validator import CANCEL_ACT_TITLE, co_published_amendment
        self.assertIsNotNone(CANCEL_ACT_TITLE.search("Provvedimento di annullamento avviso psicologo"))
        self.assertIsNone(CANCEL_ACT_TITLE.search("Nuovo avviso psicologo a seguito di revoca"))
        self.assertIsNone(CANCEL_ACT_TITLE.search("Avviso selezione psicologo dopo annullamento"))
        from scanner import classify, rejected
        self.assertFalse(rejected('Nuovo avviso selezione psicologo a seguito di revoca'))
        self.assertEqual(classify('Nuovo avviso selezione psicologo a seguito di revoca'),'alta')
        self.assertTrue(rejected('Revoca avviso selezione psicologo'))
        change="https://example.test/revoca.pdf"
        links=[("Bando psicologo_prot",URL),("Revoca avviso psicologo",change)]
        body="Richiamato avviso Prot. N. 2463 del 23/11/2020. DISPONE di revocare il seguente Avviso di selezione."
        parts=[(URL,"Prot. 0002463 del 23/11/2020\nBando psicologo."),(change,body)]
        self.assertFalse(co_published_amendment("Bando sportello",URL,links,parts)["identity_verified"])


    def test_explicit_protocol_revocation_without_selection_words(self):
        from smart_validator import cancellation_fact,match_verified_cancellations
        from evidence import apply_amendments
        from validity import set_status
        act="Oggetto: Decreto di revoca avviso.\nDECRETA\nArt.1 di revocare in autotutela l’avviso prot. 9001 del 25/07/2025 e tutti gli atti consequenziali;\nArt.2 di avviare una nuova procedura di selezione."
        url="https://example.test/act.pdf"
        fact=cancellation_fact("Decreto di revoca",url,act)
        self.assertEqual(fact["type"],"revoca")
        self.assertEqual(fact["protocol_refs"],[["9001","2025-07-25"]])
        old="Prot. 9001 del 25/07/2025\nAvviso di selezione psicologo"
        new="Prot. 9052 del 31/07/2025\nAvviso di selezione psicologo"
        updates=match_verified_cancellations([("Decreto di revoca",url,act)],[(URL,old),(OTHER,new)])
        self.assertEqual([x["original"] for x in updates],[URL])
        rows=[{"url":u,"source_id":"school","sector":"Scuole","deadline":"2027-01-20","deadline_source":u,"deadline_evidence":"domanda entro il 20/01/2027","last_seen":"now","validity_version":2} for u in (URL,OTHER)]
        apply_amendments(rows,[{"id":"school","amendments":updates}])
        for item in rows:set_status(item,"2026-12-10","now")
        self.assertEqual([x["status"] for x in rows],["revocato","scadenza rilevata"])
        self.assertIsNone(cancellation_fact("Revoca avviso",url,act.replace("e tutti gli atti consequenziali","limitatamente al profilo psicologo")))
        self.assertIsNone(cancellation_fact("Revoca avviso",url,act.replace("Art.2 di avviare una nuova procedura di selezione.","Art.2 di revocare in autotutela l’avviso prot. 9052 del 31/07/2025;")))
        self.assertFalse(match_verified_cancellations([("Decreto di revoca",url,act)],[(URL,old),(OTHER,old)]))
