import unittest
from scanner import thematic_attachment_candidate, attachment_recruitment


class SchoolProjectDiscovery(unittest.TestCase):
    def test_project_leads(self):
        for title in (
            "Scuola in ascolto", "Screening dei prerequisiti di letto-scrittura",
            "Educazione all’affettività", "Laboratori per DSA",
            "Prevenzione delle dipendenze", "Autismo e inclusione",
            "Neurodiversità", "Progetto psicomotorio con laurea in psicologia",
            "Scuola in ascolto per psicologi o pedagogisti",
        ):
            with self.subTest(title=title):
                self.assertTrue(thematic_attachment_candidate(title))
                self.assertFalse(attachment_recruitment(title, ""))

    def test_unrelated_or_closed(self):
        for title in (
            "Graduatoria Scuola in ascolto", "Scuola in ascolto per pedagogisti",
            "Attivazione sportello Scuola in ascolto", "Laboratorio teatrale",
            "Progetto psicomotorio per laureati in scienze motorie",
            "Avviso interno per screening DSA", "Avviso per le famiglie sul disagio scolastico",
        ):
            with self.subTest(title=title):
                self.assertFalse(thematic_attachment_candidate(title))
