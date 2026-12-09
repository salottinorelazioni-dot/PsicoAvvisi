import unittest
from scanner import norm, thematic_attachment_candidate, attachment_recruitment, classify
from regional import build_sources

class DiscoverySupervisedTests(unittest.TestCase):
    def test_split_role(self):
        self.assertIn('psicologo',norm('PROFESSIONISTA PSICO-\nLOGO'))
    def test_thematic_discovery_not_classification(self):
        title='Valorizzazione della cultura delle pari opportunità e dell’educazione affettiva'
        self.assertTrue(thematic_attachment_candidate(title))
        self.assertIsNone(classify(title))
        self.assertFalse(thematic_attachment_candidate('Graduatoria definitiva educazione affettiva'))
    def test_independent_attachment(self):
        text='Selezione esperto psicologo. Gli aspiranti dovranno far pervenire la propria candidatura entro le ore 12 del giorno 12 giugno 2026.'
        self.assertTrue(attachment_recruitment('Educazione affettiva',text))
        self.assertFalse(attachment_recruitment('Educazione affettiva','Lo sportello sarà attivo. Gli studenti potranno prenotare i colloqui.'))
        self.assertFalse(attachment_recruitment('Educazione affettiva',text+' La procedura è riservata esclusivamente ai docenti interni.'))
    def test_registry_code_not_name(self):
        directory={'groups':[{'id':'old','url':'https://www.istitutocomprensivotrecase.gov.it/','province':'Napoli','schools':[{'institution_code':'NAIC8GF006'}]},{'id':'different','url':'https://other.example/','province':'Napoli','schools':[{'institution_code':'OTHER'}]}]}
        result=build_sources([],directory)
        self.assertEqual(result[0]['url'],'https://www.istitutocomprensivotrecase.edu.it/')
        self.assertEqual(result[1]['url'],'https://other.example/')
    def test_oprc_additional_sources(self):
        src={'id':'oprc','name':'Ordine','sector':'Ordine professionale','province':'Campania','url':'https://oprc.it/servizi-ai-professionisti/lavoro/concorsi/'}
        result=build_sources([src],{'groups':[]})[0]
        self.assertIn('https://oprc.it/segnalazioni-bandi-psicologia-scolastica/',result['alternate_start_urls'])
        self.assertIn('https://oprc.it/servizio-di-psicologia-scolastica/',result['alternate_start_urls'])
