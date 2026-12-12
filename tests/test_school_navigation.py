import unittest
from scanner import Crawler
from school_navigation import school_priority


class SchoolNavigation(unittest.TestCase):
    def run_listing(self, adaptive):
        base='https://example.edu.it/'
        links=[('Progetti europei',base+str(i)) for i in range(8)]
        links.extend([('Tutti gli avvisi',base+'avvisi'),('Notizie recenti RSS',base+'feed'),
                      ('Albo online',base+'albo')])
        seen=[]
        c=Crawler(60,adaptive=adaptive)
        def get(url,**kwargs):
            seen.append(url)
            targets=links if url==base else []
            if url==base+'avvisi':
                targets=[('Avviso pubblico per la selezione di uno psicologo',base+'bando')]
            data=('html','',targets,url)
            c.cache[url]=data
            return data
        c.get=get
        _,diag=c.scan(dict(id='sc',sector='Scuole',name='Scuola',province='NA',url=base))
        return seen,diag

    def test_crowded_home(self):
        old,prior=self.run_listing(False)
        new,after=self.run_listing(True)
        self.assertEqual((prior['pages'],after['pages']),(7,7))
        self.assertEqual((prior['details'],after['details']),(0,1))
        self.assertEqual([u.split('/')[-1] for u in new[1:4]],['albo','feed','avvisi'])
        self.assertNotIn('https://example.edu.it/avvisi',old)

    def test_no_external_archive(self):
        self.assertEqual(school_priority('Tutti gli avvisi','https://a.it','https://b.it'),4)
        self.assertEqual(school_priority('Avviso scaduto','https://a.it','https://a.it'),4)
