import unittest
from supervised_model import training_rows,fit,predict,evaluate

class SupervisedModelTests(unittest.TestCase):
    def archive(self):
        return {'reviews':[
          {'id':'a','split':'training_candidate','professional_relevance':'eligible','title':'selezione psicologo','evidence':[{'text':'reclutamento esperto psicologo'}],'url':'https://example.org/a'},
          {'id':'b','split':'training_candidate','professional_relevance':'thematically_relevant_not_professional_recruitment','title':'graduatoria','evidence':[{'text':'esito graduatoria conclusa'}],'url':'https://example.org/b'}]}
    def test_learns_both_classes(self):
        model=fit(training_rows(self.archive()))
        self.assertTrue(predict(model,'selezione esperto psicologo'))
        self.assertFalse(predict(model,'graduatoria conclusa'))
    def test_no_answer_leak_or_overlap(self):
        archive=self.archive()
        archive['reviews'][0]['reason']='SECRET_ANSWER'
        self.assertNotIn('SECRET_ANSWER',training_rows(archive)[0]['text'])
        result=evaluate(archive,{'cases':[
          {'id':'overlap','source':'https://www.example.org/a#page=1','title':'x','body':'x','expected':True},
          {'id':'test','source':'https://other.example/c','title':'graduatoria','body':'esito conclusa','expected':False}]})
        self.assertEqual(result['excluded_source_overlap'],['overlap'])
        self.assertEqual(result['validation_examples'],1)
        self.assertEqual(result['supervised']['tn'],1)

    def test_excludes_group_hash_and_exact_normalized_text(self):
        archive = self.archive()
        review = archive['reviews'][0]
        review.update(leakage_group='procedura-a', document_sha256='1'*64)
        source = 'https://other.example/documento'
        sample = {'cases': [
            {'id': 'saved-group', 'source': source, 'leakage_group': 'procedura-a',
             'title': 'Altro titolo', 'body': 'Testo diverso', 'expected': True},
            {'id': 'same-pdf', 'source': source, 'document_sha256': '1'*64,
             'title': 'Altro titolo', 'body': 'Testo diverso', 'expected': True},
            {'id': 'same-text', 'source': source, 'title': 'SELEZIONE  psicologo',
             'body': 'reclutamento esperto psicologo', 'expected': True},
            {'id': 'independent', 'source': source, 'title': 'selezione esperto psicologo',
             'body': 'Avviso per incarico scolastico', 'expected': True},
        ]}
        report = evaluate(archive, sample)
        self.assertEqual(report['excluded_group_or_hash_overlap'], ['saved-group', 'same-pdf'])
        self.assertEqual(report['excluded_text_overlap'], ['same-text'])
        self.assertEqual(report['validation_examples'], 1)
        self.assertEqual(report['supervised']['f1'], 1.0)
