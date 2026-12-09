import unittest
from unittest.mock import Mock, patch

from compare_semantic import measure
from scanner import Crawler, review_allowed, title_route
from semantic import passages


class SemanticPilotTests(unittest.TestCase):
    def setUp(self):
        self.base='https://ente.example.it/albo'
        self.link='https://ente.example.it/bandi/caso'
        self.source={'id':'test','name':'Ente','province':'Napoli','sector':'Enti pubblici','url':self.base,'semantic_pilot':True}
        self.title='Concorso pubblico per il Centro Famiglia'
        self.document='https://ente.example.it/files/bando.pdf'

    def scenario(self,title,body,engine=None,pilot=True):
        crawler=Crawler(10,semantic=engine)
        self.addCleanup(crawler.session.close)
        responses={self.base:('html','',[(title,self.link)],self.base),
                   self.link:('html','', [('Bando',self.document)],self.link),
                   self.document:('pdf',body,[],self.document)}
        with patch.object(crawler,'get',side_effect=responses.__getitem__) as read:
            rows,diag=crawler.scan({**self.source,'semantic_pilot':pilot})
        return rows,diag,[call.args[0] for call in read.call_args_list]

    def test_generic_document_can_confirm_lm51_without_a_profession_in_title(self):
        self.assertEqual(title_route(self.title),'generic')
        rows,diag,reads=self.scenario(self.title,'Requisiti di accesso: laurea magistrale in Psicologia (LM-51).')
        self.assertEqual(reads,[self.base,self.link,self.document])
        self.assertEqual(len(rows),1)
        self.assertEqual(diag['acquisition']['generic_matches'],1)
        self.assertTrue(rows[0]['document_evidence']['degree']['source'].endswith('bando.pdf'))

    def test_model_only_proposal_uses_authentic_source_and_stays_out_of_archive(self):
        body='Requisiti di accesso: colloqui di ascolto, sostegno relazionale e regolazione emotiva.'
        engine=Mock()
        engine.assess.return_value={'margin':0.06,'passage':body}
        rows,diag,_=self.scenario(self.title,body,engine)
        self.assertEqual(rows,[])
        review=diag['semantic_reviews'][0]
        self.assertEqual((review['source'],review['passage']),(self.document,body))
        self.assertNotIn('deadline',review)
        self.assertNotIn('hourly_rates',review)
        self.assertEqual(passages(body),[body])

    def test_pilot_is_bounded_and_excludes_explicitly_reserved_procedures(self):
        engine=Mock()
        title='Graduatoria di concorso pubblico per psicologo'
        self.assertIsNone(title_route(title))
        rows,diag,reads=self.scenario(self.title,'Laurea in Psicologia',engine,pilot=False)
        self.assertEqual(reads,[self.base]);self.assertEqual(rows,[])
        self.assertFalse(review_allowed(self.title,'Riservato al personale già in servizio presso l’ente.'))
        self.assertIsNone(title_route('Concorso Dirigente Psicologo – nessuna banca dati per la prova preselettiva'))
        engine.assess.assert_not_called()

    def test_benchmark_separates_extra_reads_from_review_signals(self):
        engine=Mock(scored=1)
        engine.assess.return_value={'margin':0.06,'passage':'passaggio'}
        result=measure([
            {'id':'a','title':self.title,'expected':True,'source':self.link,'body':'Requisiti: LM-51.'},
            {'id':'b','title':self.title,'expected':True,'source':self.link,'body':'colloqui di ascolto e sostegno relazionale'},
        ],engine)
        self.assertEqual([x['relevant_found'] for x in result['scores'].values()],[0,1,2])
