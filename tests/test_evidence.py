from unittest import TestCase

from evidence import apply_amendments, extract_evidence, linked_amendment
from notice_details import extract_details
from validity import set_status, verify


class DocumentaryEvidenceTests(TestCase):
    def test_deadlines_from_distinct_authoritative_documents_can_conflict(self):
        page='https://ente.it/page/5/details/123'
        pdf='https://ente.it/download/456.html'
        row={'url':page,'title':'Avviso per incarichi','documents':[pdf],'primary_document_url':pdf}
        verify(row,[
            (page,'Scadenza invio domande: 24/12/2026 alle ore 23:59'),
            (pdf,'n. 65 del 23 Novembre 2026. La procedura verrà disattivata alle ore 24.00 del trentesimo giorno successivo alla data di pubblicazione dello stesso sul BURC. Fonte: http://burc.regione.campania.it'),
        ])
        self.assertIsNone(row['deadline'])
        self.assertEqual([item['date'] for item in row['deadline_conflicts']],['2026-12-23','2026-12-24'])
        self.assertEqual({item['source'] for item in row['deadline_conflicts']},{page,pdf})
        self.assertEqual(set_status(row,'2026-12-09',None)['status'],'scadenze in conflitto')

    def test_official_application_deadline_and_time(self):
        page='https://ente.it/avviso'
        row={'url':page,'title':'Avviso pubblico per psicologo'}
        text='Scadenza invio domande: 24/12/2026 alle ore 23:59'
        verify(row,[(page,text)])
        self.assertEqual(row['deadline'],'2026-12-24')
        self.assertEqual(extract_details([(page,text)],row['deadline_evidence'])['deadline_time'],'23:59')

    def test_distinct_qualifications_and_compensation_units_keep_the_source(self):
        source='https://ente.it/bando.pdf'
        text=('n. 65 del 23 Novembre 2026. Avviso per 2 borse di studio a laureati con laurea magistrale in Psicologia; '
              'iscrizione all’albo degli psicologi. Da svolgersi presso l’AOU di Salerno. '
              'Importo annuo pari a € 25.000,00 per una durata di 12 (dodici) mesi con impegno non inferiore alle 33 ore settimanali. '
              'Per il modulo deve inserire come numero di ore 40. '
              'Fonte: http://burc.regione.campania.it')
        fields=extract_evidence([(source,text)],'Salerno')
        self.assertEqual(fields['publication']['value'],'2026-11-23')
        self.assertEqual((fields['positions']['value'],fields['municipality']['value']),(2,'Salerno'))
        self.assertEqual(fields['degree']['source'],source)
        self.assertIn('register',fields)
        details=extract_details([(source,text)])
        self.assertEqual(details['annual'][0]['amount'],25000.0)
        self.assertEqual(details['weekly'][0]['hours'],33)
        self.assertTrue(details['weekly'][0]['minimum'])
        self.assertEqual(details['durations'],[])
        self.assertEqual(details['months'][0]['months'],12)

    def test_revocation_affects_only_an_exact_link_in_same_source(self):
        original='https://ente.it/notice/1'
        supplement='https://ente.it/notice/2'
        update=linked_amendment('Revoca del bando per psicologo',supplement,[('Bando originario',original)])
        rows=[{'source_id':'same','url':original},{'source_id':'other','url':original},{'source_id':'same','url':supplement}]
        apply_amendments(rows,[{'id':'same','amendments':[update]}])
        self.assertEqual(set_status(rows[0],'2026-12-09',None)['status'],'revocato')
        self.assertNotIn('replaced_by',rows[1])
        self.assertNotIn('replaced_by',rows[2])


class ProfessionalProfileEvidenceTests(TestCase):
    def test_explicit_alternatives_and_junior_requirements(self):
        url='https://ente.example.it/avviso.pdf'
        d=extract_evidence([(url,'Titoli di studio ammessi: LM-51 oppure laurea in Sociologia. Non è richiesta esperienza pregressa.')])
        self.assertEqual(d['degree_scope']['value'],'related')
        self.assertEqual(d['experience_status']['value'],'not-required')
        self.assertEqual(d['degree_scope']['source'],url)
        sparse=extract_evidence([(url,'Il progetto prevede psicologia ed educazione. L’esperienza è valutata.')])
        self.assertNotIn('degree_scope',sparse)
        self.assertNotIn('experience',sparse)


class CalendarConflictRegressionTests(TestCase):
    def test_partial_reread_retains_prior_conflict(self):
        page='https://ente.example.it/avviso'
        pdf='https://ente.example.it/bando.pdf'
        row={'url':page,'title':'Avviso','documents':[pdf],'primary_document_url':pdf}
        verified=[(page,'Scadenza presentazione domande: 20/12/2026.'),(pdf,'Scadenza presentazione domande: 21/12/2026.')]
        verify(row,verified)
        before=row['deadline_conflicts']
        verify(row,verified[1:])
        self.assertEqual(row['deadline_conflicts'],before)
        self.assertIsNone(row['deadline'])
