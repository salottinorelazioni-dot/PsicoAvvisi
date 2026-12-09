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
