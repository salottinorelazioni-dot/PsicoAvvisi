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

    def test_scoped_card(self):
        from scanner import canonical, title_route
        from school_navigation import school_cards
        from bs4 import BeautifulSoup
        title='Avviso di selezione psicologo scolastico'
        html=f'<article><h3>{title}</h3><a href="/detail">Leggi tutto</a></article>'
        def extract(markup):
            return list(school_cards(BeautifulSoup(markup,'html.parser'),'https://example.edu.it/',canonical))
        self.assertEqual(extract(html),[(title,'https://example.edu.it/detail')])
        self.assertEqual(title_route(title),'regular')
        self.assertEqual(extract(html.replace('/detail','https://other.it/')),[])
        self.assertEqual(extract(html.replace('</article>','<a href="/other">Dettagli</a></article>')),[])
        self.assertEqual(extract(html.replace('Leggi tutto','Graduatoria definitiva')),[])
        self.assertEqual(extract(html.replace('<h3>','<h2>Altro</h2><h3>')),[])

    def test_card_needs_independent_proof(self):
        base='https://example.edu.it/'
        card=('Avviso di selezione psicologo scolastico',base+'avviso')
        def check(body):
            c=Crawler(60)
            c.card_links.add(card)
            def get(url,**kwargs):
                data=('html',body if url!=base else '',[card] if url==base else [],url)
                c.cache[url]=data
                return data
            c.get=get
            return c.scan(dict(id='sc',sector='Scuole',name='Scuola',province='NA',url=base))[0]
        self.assertFalse(check('Sportello attivo, prenotare i colloqui.'))
        call='Selezione esperto psicologo. Gli aspiranti dovranno far pervenire la propria candidatura entro le ore 12 del giorno 12 giugno 2026.'
        self.assertEqual(len(check(call)),1)
        self.assertFalse(check('Graduatoria definitiva. '+call))
