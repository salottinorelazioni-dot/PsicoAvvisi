import unittest
from school_coverage import coverage
class CoverageTests(unittest.TestCase):
 def test_source_configuration_never_inherits_obsolete_scan_status(self):
    directory={'groups':[dict(id='x',name='School',province='Napoli',sector='Scuole',url='https://new.edu.it/',
                       schools=[dict(code='NAIC000001',institution_code='NAIC000001')])]}
    refs={'references':[dict(code='NAIC000001',name='School'),dict(code='NAIC000002',name='Missing')],
          'aliases':{},'verified_sites':[]}
    result=coverage([],directory,refs,{'sources':[dict(id='x',url='https://old.edu.it/',status='ok')],'notices':[]})
    self.assertEqual(result['linked_references'],1)
    self.assertEqual(result['not_linked'],1)
    self.assertEqual(result['references'][0]['sources'][0]['status'],'not_scanned')
    self.assertEqual(result['references'][1]['sources'],[])
 def test_empty_url_not_reported_operational(self):
    directory={'groups':[dict(id='x',name='School',province='Napoli',sector='Scuole',url='',
                       schools=[dict(code='NAIC000001',institution_code='NAIC000001')])]}
    refs={'references':[dict(code='NAIC000001',name='School')],'aliases':{},'verified_sites':[]}
    result=coverage([],directory,refs,{'sources':[dict(id='x',url='',status='ok')]})
    self.assertEqual(result['linked_references'],1)
    self.assertEqual(result['linked_with_configured_url'],0)
    self.assertEqual(result['references'][0]['sources'][0]['status'],'missing_url')
