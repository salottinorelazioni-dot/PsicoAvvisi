import unittest
from scanner import generic_fallback, classify_detail, rejected


class ShortNoticeTests(unittest.TestCase):
    def test_sector_boundaries(self):
        for sector,title in [
                ('health','Mobilità volontaria per titoli e colloquio'),
                ('university','Concorso per esami a tempo indeterminato'),
                ('local','Selezione pubblica per esami per l’assunzione di 4 unità')]:
            self.assertTrue(generic_fallback(sector,title))
            self.assertFalse(generic_fallback('school',title))
            self.assertFalse(classify_detail(title))

    def test_document_suffix(self):
        title='Avviso di selezione psicologo'
        for suffix in ['schema di domanda','individuazione del vincitore']:
            self.assertTrue(rejected(title+' – '+suffix))
        self.assertFalse(rejected(title+' con bando e schema di domanda'))

    def test_mobility_requires_operative_notice(self):
        title='Mobilità volontaria per titoli e colloquio'
        body='Avviso pubblico di mobilità per la copertura di un posto di dirigente psicologo. Laurea in psicologia. '
        self.assertFalse(classify_detail(title,body))
        body+='Inviare domanda di partecipazione.'
        self.assertTrue(classify_detail(title,body))
        self.assertFalse(classify_detail(title,'Graduatoria definitiva. '+body))
