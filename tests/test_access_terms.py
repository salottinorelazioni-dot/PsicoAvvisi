import unittest
from scanner import classify_detail
from validity import deadline
from evidence import external_access

class Terms(unittest.TestCase):
    def test_internal(self):
        title='Avviso pubblico di selezione psicologo'
        self.assertEqual(external_access([('doc','Selezione riservata al personale interno.')])['value'],'restricted')
        text='Selezione rivolta al personale interno e, in subordine, a professionisti esterni.'
        self.assertIsNotNone(classify_detail(title,text))
        self.assertEqual(external_access([('doc',text)])['value'],'conditional')
        self.assertIsNone(external_access([('doc','Invito al personale interno e, in subordine, a studenti esterni.')]))

    def test_written_numbers(self):
        for number,expected in [('quindici','2026-12-17'),('trenta','2027-01-01')]:
            clause=f'La domanda deve essere inviata entro {number} giorni dalla pubblicazione.'
            pub='Data di pubblicazione: 02/12/2026. '
            self.assertEqual(deadline(pub+clause)[0],expected)
            self.assertIsNone(deadline('Protocollo 02/12/2026. '+clause)[0])
            self.assertIsNone(deadline(pub+'Pubblicato il 03/12/2026. '+clause)[0])
            self.assertIsNone(deadline(pub+clause.replace('giorni','giorni lavorativi'))[0])
            self.assertIsNone(deadline(pub+clause+' Se il termine è festivo è prorogato.')[0])
            self.assertIsNone(deadline(pub+clause.replace('pubblicazione.', 'pubblicazione della graduatoria.'))[0])
