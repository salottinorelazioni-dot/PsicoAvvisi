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

    def test_follow_published_circular_archive_and_opaque_pdf(self):
        from unittest.mock import patch
        from scanner import Crawler

        home = 'https://scuola.example/'
        archive = home + 'circolare/'
        detail = archive + 'selezione/'
        pdf = home + 'dsi-download/100/101/'
        title = 'Avviso pubblico di selezione per esperto psicologo'
        source = {'id': 'school-test', 'name': 'Istituto', 'province': 'Salerno',
                  'sector': 'Scuole', 'url': home}
        responses = {
            home: ('html', '', [('Le circolari', archive)], home),
            archive: ('html', '', [(title, detail)], archive),
            detail: ('html', '', [('Scarica', pdf)], detail),
            pdf: ('pdf', 'Avviso pubblico di selezione per esperto psicologo. '
                    'Le domande devono pervenire entro il 22 dicembre 2026.', [], pdf),
        }

        crawler = Crawler(15)
        self.addCleanup(crawler.session.close)
        crawler.principal_links[detail] = {pdf}
        with patch.object(crawler, 'get', side_effect=responses.__getitem__) as read:
            rows, summary = crawler.scan(source)
        self.assertEqual([call.args[0] for call in read.call_args_list], [home, archive, detail, pdf])
        self.assertEqual(summary['acquisition']['documents_read'], 1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['primary_document_url'], pdf)
        self.assertEqual(rows[0]['deadline'], '2026-12-22')

    def test_prefers_ipa_education_domain_for_same_school_code(self):
        from schools import group_schools

        school = {'code': 'SAIC000001', 'institution_code': 'SAIC000001', 'name': 'Istituto',
                  'institution_name': 'Istituto', 'province': 'Salerno', 'municipality': 'Salerno',
                  'grade': 'comprensivo', 'kind': 'statali', 'url': 'https://vecchio.gov.it/'}
        official = 'https://nuovo.edu.it/'
        group, = group_schools([school], {'SAIC000001': official})
        self.assertEqual(group['url'], official)
        self.assertEqual(group['url_origin'], 'IPA')
        unmatched, = group_schools([school], {'SAIC000002': official})
        self.assertEqual(unmatched['url'], school['url'])

    def test_application_for_service_users_is_not_professional_recruitment(self):
        from scanner import recruitment_signal

        # Review 59: an activation circular and an enrolment form for service users.
        title = 'Avviso pubblico per lo sportello di ascolto psicologico'
        forms = ('Si comunica che lo sportello è attivo presso il plesso e offre colloqui. '
                 'Domanda di partecipazione per utenza adulta. Per accedere ai colloqui è necessaria la prenotazione. '
                 'Domanda di partecipazione per utenza minorenne.')
        self.assertIsNone(recruitment_signal(title, forms))
        self.assertIsNone(classify(title, forms))
        self.assertFalse(attachment_recruitment(title, forms + ' Scadenza: 20 dicembre 2026.'))
        call = ('Il presente avviso indice una selezione per il conferimento di un incarico a esperto psicologo. '
                'Gli aspiranti dovranno far pervenire la propria candidatura entro il 20 dicembre 2026. ')
        self.assertTrue(classify(title, call + forms))
        self.assertTrue(attachment_recruitment(title, call + forms))
