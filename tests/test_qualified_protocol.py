"""Development regressions for qualified issuing protocols (synthetic)."""
import unittest
from smart_validator import cancellation_fact, match_verified_cancellations, protocol_identity, co_published_amendment

ACT="https://example.test/act.pdf"
OLD="https://example.test/old.pdf"
NEW="https://example.test/new.pdf"
TITLE="Annullamento avviso pubblico"
BODY=("Oggetto: annullamento avviso pubblico.\n"
      "PREMESSO che in data 04/02/2025 è stato pubblicato l’avviso per un incarico professionale prot. n. 315/IV-6;\n"
      "DETERMINA\n1. L’annullamento dell’avviso pubblico per il servizio professionale prot. n. 315/IV-6.\n"
      "2. Di pubblicare un nuovo avviso.")
ORIGINAL="Prot. n. 315/IV-6 del 04/02/2025\nOGGETTO: Avviso pubblico"
REPLACEMENT="Prot. n. 618/IV-6 del 12/02/2025\nOGGETTO: Nuovo avviso pubblico"

class QualifiedProtocolTests(unittest.TestCase):
    def test_header_and_operational_target(self):
        self.assertEqual(protocol_identity(ORIGINAL),("315","2025-02-04"))
        fact=cancellation_fact(TITLE,ACT,BODY)
        self.assertEqual(fact["type"],"annullamento")
        self.assertEqual(fact["protocol_refs"],[["315","2025-02-04"]])
        self.assertEqual(fact["protocol_qualifier"],"IV-6")
        updates=match_verified_cancellations([(TITLE,ACT,BODY)],[(OLD,ORIGINAL),(NEW,REPLACEMENT)])
        self.assertEqual([x["original"] for x in updates],[OLD])

    def test_no_association_without_dispositive_ref_or_exact_suffix(self):
        for body in (BODY.replace("prot. n. 315/IV-6.\n",".\n"),
                     BODY.replace("prot. n. 315/IV-6.\n","prot. n. 315/IV-7.\n"),
                     BODY.replace("L’annullamento","L’annullamento parziale"),
                     BODY.replace("2. Di pubblicare un nuovo avviso.","2. Di revocare un altro avviso.")):
            self.assertIsNone(cancellation_fact(TITLE,ACT,body))
        self.assertFalse(match_verified_cancellations([(TITLE,ACT,BODY)],[(OLD,ORIGINAL.replace("IV-6","IV-7"))]))
        self.assertFalse(match_verified_cancellations([(TITLE,ACT,BODY)],[(OLD,ORIGINAL),(NEW,ORIGINAL)]))

    def test_date_in_premise_must_be_unique(self):
        extra="PREMESSO che in data 05/02/2025 è stato pubblicato l’avviso per il servizio prot. n. 315/IV-6;\n"
        self.assertIsNone(cancellation_fact(TITLE,ACT,BODY.replace("DETERMINA\n",extra+"DETERMINA\n")))

    def test_flattened_pdf_dispositive(self):
        body=" ".join(BODY.split())
        fact=cancellation_fact(TITLE,ACT,body)
        self.assertIsNotNone(fact)
        self.assertEqual(fact["protocol_refs"],[["315","2025-02-04"]])

    def test_co_published_qualified_suffix_must_match(self):
        links=[("Bando psicologo",OLD),("Revoca",ACT)]
        matched=co_published_amendment(TITLE,"https://example.test/page",links,[(OLD,ORIGINAL),(ACT,BODY)])
        self.assertTrue(matched["identity_verified"])
        mismatched=co_published_amendment(TITLE,"https://example.test/page",links,[(OLD,ORIGINAL.replace("IV-6","IV-7")),(ACT,BODY)])
        self.assertFalse(mismatched["identity_verified"])
