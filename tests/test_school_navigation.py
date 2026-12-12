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


    def test_saturated_queue_keeps_published_recruitment(self):
        from school_navigation import bounded_school_enqueue
        root='https://example.edu.it/'
        queue=[(root+'seed',0)]+[(root+'project'+str(i),1) for i in range(23)]
        target=root+'bandi'
        ranks={target:1}
        self.assertTrue(bounded_school_enqueue(queue,target,1,ranks))
        self.assertEqual(len(queue),24)
        self.assertIn((root+'seed',0),queue)
        self.assertIn((target,1),queue)
        self.assertFalse(bounded_school_enqueue(queue,root+'other',1,ranks))
        self.assertFalse(bounded_school_enqueue(queue,target,1,ranks))

    def test_published_recruitment_and_forward_archive(self):
        from school_navigation import school_next_links
        from scanner import canonical
        from bs4 import BeautifulSoup
        base='https://example.edu.it/avvisi/'
        self.assertEqual(school_priority('Bandi e concorsi',base,base+'bandi'),1)
        self.assertEqual(school_priority('Amministrazione trasparente',base,base+'trasparenza'),2)
        self.assertEqual(school_priority('Bandi e concorsi',base,'https://other.it/bandi'),4)
        self.assertEqual(school_priority('Bandi e concorsi',base,base+'bando.pdf'),4)
        soup=BeautifulSoup('<head><link rel="next" href="/avvisi/page/2/"></head>'
            '<a class="next page-numbers" href="/avvisi/page/3/">→</a>'
            '<a rel="next" href="/articolo/altro">Next</a>'
            '<a rel="next" href="https://other.it/avvisi/page/2/">Next</a>','html.parser')
        self.assertEqual(set(school_next_links(soup,base,canonical)),{
            ('Pagina successiva',base+'page/2/'),('Pagina successiva',base+'page/3/')})
    def test_recruitment_route_survives_queue_limit(self):
        base='https://example.edu.it/'
        links=[('Progetti europei',base+'project'+str(i)) for i in range(28)]
        links.append(('Bandi e concorsi',base+'bandi'))
        def replay(adaptive):
            c=Crawler(60,adaptive=adaptive)
            def get(url,**kwargs):
                c.count+=1
                targets=links if url==base else [('Avviso di selezione psicologo',base+'bando')] if url==base+'bandi' else []
                body='Gli aspiranti dovranno far pervenire la propria candidatura per il profilo di psicologo entro le ore 12 del giorno 12 giugno 2026.' if url==base+'bando' else ''
                data=('html',body,targets,url)
                c.cache[url]=data
                return data
            c.get=get
            return c.scan(dict(id='sc',sector='Scuole',name='Scuola',province='NA',url=base))[1]
        old,new=replay(False),replay(True)
        self.assertEqual((old['pages'],new['pages']),(7,7))
        self.assertEqual((old['details'],new['details']),(0,1))
