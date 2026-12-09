import unittest

from compare_coverage import evaluate


class RecentCoverageTests(unittest.TestCase):
    def setUp(self):
        self.url = 'https://salerno.example.it/bandi/caso'
        self.reference = {'date':'2026-12-09','as_of_time':'20:00','timezone':'Europe/Rome',
                          'rivelio_page':'https://rivelio.it/psicologi/offerte/campania','selection':'test',
                          'negative_controls':[]}
        self.case = {'id':'reference','sector':'Sanità','group':'recente','title':'Caso',
                     'official':[self.url],'deadline_dates':['2026-12-10'],'deadline_conflict':False}
        self.row = {'id':'indexed','title':'Caso','url':self.url,'status':'scadenza rilevata',
                    'validity_version':2,'deadline':'2026-12-10','deadline_source':self.url,
                    'deadline_evidence':'Candidature entro 10 dicembre'}

    def test_unknown_visibility_is_outside_comparison_denominator(self):
        case = {**self.case,'rivelio_visibility':'non-verificabile'}
        result = evaluate({'notices':[self.row]}, {**self.reference,'positives':[case]})
        self.assertEqual(result['metrics']['coverage']['correct'],1)
        self.assertEqual(result['metrics']['verified_candidates_at_cutoff'],1)
        self.assertEqual(result['metrics']['public_rivelio_overlap']['total'],0)
        self.assertEqual(result['metrics']['rivelio_visibility_unknown'],1)

    def test_open_role_must_be_the_one_linked_to_the_reference(self):
        case = {**self.case,'position_pattern':'psicologia','rivelio_visibility':'osservato'}
        closed = {'title':'Psicologia','deadline':'2026-12-10','source':self.url,'deadline_evidence':'Termine',
                  'document_evidence':{'external_access':{'value':'restricted'}}}
        other = {'title':'Contabilità','deadline':'2026-12-10','source':self.url,'deadline_evidence':'Termine'}
        result = evaluate({'notices':[{**self.row,'positions':[closed, other]}]},
                          {**self.reference,'positives':[case]})
        self.assertEqual(result['metrics']['verified_deadlines']['correct'],1)
        self.assertEqual(result['metrics']['verified_candidates_at_cutoff'],0)
