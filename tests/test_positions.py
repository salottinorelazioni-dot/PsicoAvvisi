from unittest import TestCase
from positions import apply_position_scope, position_scope
from validity import set_status

SOURCE = 'https://ente.example.it/bando.pdf'


class PositionTests(TestCase):
    def test_requirements_amounts_and_distinct_dates_are_scoped(self):
        document = '''Avviso di selezione
Profilo A – Educatore
Compenso complessivo di 2500 euro. Scadenza presentazione domande: 20/12/2026.
Profilo B – Psicologo
Laurea magistrale in Psicologia e almeno 2 anni di esperienza.
Possono partecipare i professionisti esterni.
Compenso complessivo di 900 euro. Scadenza presentazione domande: 18/12/2026 ore 12:00.
Profilo C – Psicoterapeuta
Specializzazione in psicoterapia. Scadenza presentazione domande: 21/12/2026 ore 11:00.
'''
        scope=position_scope(SOURCE,document)
        roles=scope[0]
        self.assertEqual(len(roles),2)
        self.assertEqual(roles[0]['notice_details']['totals'][0]['amount'],900)
        self.assertEqual(roles[0]['document_evidence']['external_access']['value'],'allowed')
        self.assertIn('2 anni',roles[0]['document_evidence']['experience']['value'])
        self.assertNotIn('external_access',roles[1]['document_evidence'])
        self.assertEqual([r['deadline'] for r in roles],['2026-12-18','2026-12-21'])
        row={'validity_version':2,'last_seen':'today'}
        apply_position_scope(row,scope)
        set_status(row,'2026-12-19','today')
        self.assertIsNone(row['deadline'])
        self.assertEqual(row['status'],'scadenza rilevata')
        self.assertFalse(row['notice_details'].get('totals'))

    def test_availability_period_is_distinct_from_convocation(self):
        document = '''Pubblicato il 01/12/2026
Gli aspiranti devono presentare, perentoriamente, dal 2 al 16 dicembre 2026 incluso comunicazione di disponibilità.
BRANCA BIOLOGIA
2 incarichi di 8 ore settimanali.
BRANCA PSICOLOGIA per PSICOLOGI
Convocazione il 29/12/2026 ore 15:00.
4 incarichi di 2 ore settimanali.
'''
        roles,common=position_scope(SOURCE,document)
        self.assertEqual(len(roles),1)
        self.assertEqual(roles[0]['deadline'],'2026-12-16')
        self.assertIsNone(roles[0]['notice_details']['deadline_time'])
        self.assertEqual(roles[0]['document_evidence']['positions']['value'],4)
        self.assertEqual(common['publication']['value'],'2026-12-01')
        self.assertEqual(position_scope(SOURCE,'Avviso riservato ai titolari di incarico presso l’ASL.\n'+document)[0],[])
