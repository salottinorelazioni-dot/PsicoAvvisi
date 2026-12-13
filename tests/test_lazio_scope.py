from unittest import TestCase
from schools import parse_csv,group_schools
from regional import build_sources
from territory import CAMPANIA,LAZIO,REGIONS,in_scope,school_registry_complete
from institutional_registry import ipa_school_sites,CAMPANIA_ISTAT,LAZIO_ISTAT
from schools import site_url
from io import BytesIO
from openpyxl import Workbook

class LazioScope(TestCase):
 def test_registry_both_regions_complete_and_no_other_region(self):
    header='REGIONE;PROVINCIA;CODICESCUOLA;DENOMINAZIONESCUOLA;SITOWEBSCUOLA;ANNOSCOLASTICO\n'
    values=[(region,p) for region,ps in [('CAMPANIA',['AV','BN','CE','NA','SA']),('LAZIO',['FR','LT','RI','RM','VT']),('TOSCANA',['FI'])] for p in ps]
    body='\n'.join(f'{region};{p};{p}MM000001;Scuola {p};{p.lower()}.example.edu.it;202627' for region,p in values)
    rows=parse_csv((header+body).encode(),'statali',REGIONS)
    self.assertEqual({r['province'] for r in rows},set(CAMPANIA+LAZIO))
    groups=group_schools(rows)
    self.assertTrue(school_registry_complete({'regions':list(REGIONS),'groups':groups}))
    self.assertFalse(school_registry_complete({'regions':['CAMPANIA'],'groups':groups}))
    with self.assertRaises(ValueError):parse_csv((header+body.replace('LAZIO;VT;','TOSCANA;VT;')).encode(),'statali',REGIONS)
 def test_school_only_sources_and_notices(self):
    sources=[dict(id='r',name='Roma',province='Roma',sector='Scuole',url='https://roma.example.edu.it/'),
             dict(id='h',name='ASL Roma',province='Roma',sector='Sanità',url='https://asl.example.it/'),
             dict(id='n',name='ASL Napoli',province='Napoli',sector='Sanità',url='https://asl2.example.it/')]
    self.assertEqual([s['id'] for s in build_sources(sources,{'groups':[]})],['r','n'])
    self.assertTrue(in_scope(sources[0]));self.assertFalse(in_scope(sources[1]));self.assertTrue(in_scope(sources[2]))
 def test_ipa_lazio_school_only(self):
    book=Workbook();sheet=book.active
    sheet.append(['Codice_Categoria','Codice_MIUR','Codice_comune_ISTAT','Sito_istituzionale'])
    sheet.append(['L33','RMIC000001','058091','https://roma.example.edu.it'])
    sheet.append(['L6','RMIC000002','058091','https://comune.example.it'])
    sheet.append(['L33','FIIC000001','048017','https://firenze.example.edu.it'])
    raw=BytesIO();book.save(raw);book.close()
    self.assertEqual(ipa_school_sites(raw.getvalue(),site_url,CAMPANIA_ISTAT+LAZIO_ISTAT),{'RMIC000001':'https://roma.example.edu.it/'})
