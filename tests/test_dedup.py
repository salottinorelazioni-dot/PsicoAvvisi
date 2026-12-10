import unittest
from dedup import deduplicate,related_key,notice_id
class DedupTests(unittest.TestCase):
 def row(self,id,title,url,**kw):
  return dict(id=id,title=title,url=url,entity='I.C. C. MORICINO-BORSELLINO',province='Napoli',sector='Scuole',**kw)
 def test_tracking(self):
  a=self.row('a','Psicologo','https://www.example.it/bando/?utm_source=x')
  b=self.row('b','Avviso psicologo','https://example.it/bando')
  out=deduplicate([a,b]);self.assertEqual(len(out),1);self.assertEqual(set([out[0]['id']]+out[0]['alias_ids']),{'a','b'})
 def test_distinct_plessi(self):
  a=self.row('a','Avviso pubblico per la selezione della figura di supporto psicologico','https://example.it/a.pdf')
  b=self.row('b','Avviso per la selezione della figura di supporto psicologico Moricino','https://example.it/b.pdf')
  c=self.row('c','Avviso per la selezione della figura di supporto psicologico Borsellino','https://example.it/c.pdf')
  out=deduplicate([a,b,c]);self.assertEqual(len(out),3);self.assertEqual(len({x['related_key'] for x in out}),1)
 def test_shared_form(self):
  a=self.row('a','Avviso psicologo','https://example.it/a',documents=['https://example.it/allegato-A-bando.pdf'])
  b=self.row('b','Avviso psicologo','https://example.it/b',documents=['https://example.it/allegato-A-bando.pdf'])
  self.assertEqual(len(deduplicate([a,b])),2)
 def test_primary_pdf(self):
  a=self.row('a','Avviso psicologo','https://example.it/a',documents=['https://example.it/bando-psicologo.pdf'])
  b=self.row('b','Avviso psicologo','https://example.it/bando-psicologo.pdf')
  self.assertEqual(len(deduplicate([a,b])),1)
 def test_hash(self):
  a=self.row('a','Avviso psicologo','https://example.it/a.pdf',primary_hashes=['a'*64])
  b=self.row('b','Avviso psicologo','https://example.it/b.pdf',primary_hashes=['a'*64])
  self.assertEqual(len(deduplicate([a,b])),1)
 def test_deadlines(self):
  a=self.row('a','Avviso psicologo','https://example.it/a',deadline='2026-12-10')
  b=self.row('b','Avviso psicologo','https://example.it/a',deadline='2026-12-20')
  self.assertEqual(len(deduplicate([a,b])),2)
 def test_reopening(self):
  a=self.row('a','Avviso psicologo','https://example.it/a')
  b=self.row('b','Riapertura avviso psicologo','https://example.it/a')
  self.assertEqual(len(deduplicate([a,b])),2)
 def test_ids(self): self.assertNotEqual(notice_id('s','https://example.it/a'),notice_id('s','https://example.it/b'))
 def test_distinct_projects(self):
  a=self.row('a','Bando psicologo progetto A','https://example.it/a')
  b=self.row('b','Bando psicologo progetto B','https://example.it/b')
  self.assertNotEqual(related_key(a),related_key(b))
if __name__=='__main__': unittest.main()

 def test_distinct_issuing_protocols_not_merged(self):
  a=self.row('a','Avviso psicologo','https://example.it/bando',smart_protocol_identity=['1305','2022-03-28'])
  b=self.row('b','Avviso psicologo','https://example.it/bando',smart_protocol_identity=['1716','2022-04-27'])
  self.assertEqual(len(deduplicate([a,b])),2)
