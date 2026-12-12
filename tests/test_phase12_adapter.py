import unittest
from page_evidence import scoped_requirements
from pib.phase12_adapter import adapt


class Scoped(unittest.TestCase):
    clause=("A) FUNZIONARIO PSICOLOGO È richiesto il possesso di uno dei seguenti titoli di studio: "
            "a. Diploma di Laurea in Psicologia previgente; b. Laurea magistrale classe LM-51. "
            "e. È inoltre richiesta l'iscrizione all'Albo professionale degli Psicologi, sezione A. "
            "B) EDUCATORE Laurea in Pedagogia.")

    def project(self,items):
        return adapt(dict(id='demo',native_row={'scoped_requirements':items}))['fields']['requirements']

    def test_group_not_conjunction(self):
        items=scoped_requirements('doc','Intro\f'+self.clause)
        self.assertEqual(len(items),2)
        self.assertEqual(items[0]['page'],2)
        self.assertEqual(len(self.project(items+items)),2)
        self.assertNotIn('EDUCATORE',str(items))
        self.assertIn('uno dei',items[0]['requirement'])
        self.assertIn('sezione A',items[1]['requirement'])

    def test_no_inference(self):
        self.assertFalse(scoped_requirements('doc',self.clause.replace('PSICOLOGO','EDUCATORE')))
        self.assertFalse(scoped_requirements('doc',self.clause.replace('È richiesto','È preferito')))
        items=scoped_requirements('doc',self.clause)
        self.assertFalse(self.project([dict(items[0],page=0),dict(items[1],profile='Medico')]))
