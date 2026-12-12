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


    def test_school_role_table_does_not_mix_journalist_and_psychologist(self):
        from positions import school_role_table_scope
        document="""EMANA
il seguente avviso ESTERNO per Esperti per la selezione delle figure:
- ESPERTO PSICOLOGO
- ESPERTO GIORNALISTA
                 Durata       Figura richiesta
Nome modulo          Esperto
                 (h)
Laboratori di educazione affettiva    23    1    Psicologo
Incontro con giornalista    2    1    Giornalista
Articolo 1 – oggetto dell’incarico
Avviso di selezione.
Articolo 2 – Destinatari
Il presente avviso è destinato esclusivamente a persone fisiche interne o in subordine esterne alla scuola.
Articolo 3 – Requisiti e criteri di selezione
Per l’esperto psicologo i requisiti da possedere al momento della candidatura sono:
- Diploma di laurea in psicologia;
- Essere iscritti da almeno due anni all’albo professionale degli Psicologi;
- Essere titolari di Partita IVA.
Per l’esperto giornalista i requisiti da possedere al momento della candidatura sono:
- Diploma di laurea;
- Essere iscritti all’albo dei giornalisti.
Articolo 4 – Durata dell’incarico
Entro la chiusura del progetto.
Articolo 5 – Corrispettivo e modalità di remunerazione
Gli Esperti saranno pagati € 80,00 per ora omnicomprensivi di ogni onere previdenziale e fiscale.
Articolo 6 – Modalità e termini di presentazione delle candidature
La domanda di partecipazione dovrà essere trasmessa improrogabilmente entro le ore 24:00 del 19/11/2026.
Articolo 7 – Selezione
Reclami entro sette giorni.
"""
        roles,_=school_role_table_scope(SOURCE,document)
        self.assertEqual(school_role_table_scope(SOURCE,document.replace('\nArticolo 3','\fArticolo 3').replace('\nArticolo 8','\fArticolo 8')),(roles,{}))
        self.assertEqual(len(roles),1)
        role=roles[0]
        self.assertEqual(role['document_evidence']['positions']['value'],1)
        self.assertIn('registration_seniority',role['document_evidence'])
        self.assertIn('vat_requirement',role['document_evidence'])
        self.assertEqual(role['notice_details']['durations'][0]['hours'],23)
        self.assertEqual(role['hourly_rates'][0]['amount'],80)
        self.assertEqual(role['notice_details']['calculated_totals'][0]['amount'],1840)
        self.assertEqual(role['deadline'],'2026-11-19')
        self.assertEqual(role['document_evidence']['external_access']['value'],'conditional')
        self.assertIsNone(school_role_table_scope(SOURCE,document.replace('Figura richiesta','Figura')))
        self.assertIsNone(school_role_table_scope(SOURCE,document.replace('Per l’esperto giornalista','Per l’esperto psicologo')))
