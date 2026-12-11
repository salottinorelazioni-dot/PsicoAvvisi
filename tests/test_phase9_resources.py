import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from threading import Lock
from protego import Protego
from robots_cache import RobotsCache
from scanner import Crawler,UA
from publish_guard import static_only

ORIGIN='https://shared.example.it'
ALLOW=Protego.parse('User-agent: *\nDisallow: /blocked\nCrawl-delay: 2')
DENY=Protego.parse('User-agent: *\nDisallow: /')

class ResourceTests(unittest.TestCase):
    def test_expiry_and_exact_origin_and_agent(self):
        now=[0]
        cache=RobotsCache(clock=lambda:now[0])
        calls=[]
        def fetch():
            calls.append(1)
            return ALLOW,2,''
        self.assertEqual(cache.resolve(ORIGIN,UA,fetch)[1:],(2,'',0))
        self.assertEqual(cache.resolve(ORIGIN,UA,fetch)[1:],(0,'',2))
        cache.resolve('http://shared.example.it',UA,fetch)
        cache.resolve(ORIGIN,'OtherAgent',fetch)
        self.assertEqual(len(calls),3)
        now[0]=300
        self.assertEqual(cache.resolve(ORIGIN,UA,fetch)[1],2)
        self.assertEqual(len(calls),4)

    def test_refusal_expires_and_transient_errors_never_shared(self):
        now=[0]
        cache=RobotsCache(clock=lambda:now[0])
        first=lambda:(DENY,1,'robots.txt HTTP 403')
        recovery=lambda:(ALLOW,1,'')
        self.assertEqual(cache.resolve(ORIGIN,UA,first)[1:],(1,'robots.txt HTTP 403',0))
        p,n,err,saved=cache.resolve(ORIGIN,UA,recovery)
        self.assertFalse(p.can_fetch(ORIGIN+'/open',UA))
        self.assertEqual((n,err,saved),(0,'robots.txt HTTP 403',1))
        now[0]=30
        self.assertTrue(cache.resolve(ORIGIN,UA,recovery)[0].can_fetch(ORIGIN+'/open',UA))
        for error in ('robots.txt HTTP 503','robots.txt redirect non verificabile','robots.txt: timeout'):
            cache=RobotsCache()
            self.assertEqual(cache.resolve(ORIGIN,UA,lambda:(DENY,1,error))[1],1)
            self.assertEqual(cache.resolve(ORIGIN,UA,recovery)[1],1)

    def test_single_flight_and_bounds(self):
        cache=RobotsCache(maximum=2)
        calls=[]
        lock=Lock()
        def fetch():
            with lock:calls.append(1)
            return ALLOW,1,''
        with ThreadPoolExecutor(max_workers=8) as pool:
            rows=list(pool.map(lambda i:cache.resolve(ORIGIN,UA,fetch),range(30)))
        self.assertEqual(len(calls),1)
        self.assertEqual(sum(r[1] for r in rows),1)
        self.assertEqual(sum(r[3] for r in rows),29)
        for i in range(3):cache.resolve(ORIGIN+str(i),UA,fetch)
        self.assertEqual(len(cache.entries),2)

    def test_native_crawler_counts_denial_cookie_and_separate_runs(self):
        cache=RobotsCache()
        crawlers=[Crawler(10,robots_cache=cache) for _ in range(3)]
        try:
            crawlers[2].session.cookies.set('session','test')
            with patch('scanner.load_robots',return_value=(ALLOW,1,'')) as fetch:
                self.assertTrue(crawlers[0].allowed(ORIGIN+'/open'))
                self.assertFalse(crawlers[1].allowed(ORIGIN+'/blocked'))
                self.assertTrue(crawlers[2].allowed(ORIGIN+'/open'))
                self.assertEqual(fetch.call_count,2)
                self.assertEqual([x.count for x in crawlers],[1,0,1])
                self.assertEqual([x.robots_avoided_requests for x in crawlers],[0,1,0])
                new=Crawler(10,robots_cache=RobotsCache())
                try:
                    self.assertTrue(new.allowed(ORIGIN+'/open'))
                    self.assertEqual(fetch.call_count,3)
                finally:new.session.close()
        finally:
            for c in crawlers:c.session.close()

    def test_static_only_allowlist(self):
        self.assertTrue(static_only(['site/style.css','site/index.html','version.py']))
        self.assertTrue(static_only(['site/app.js']))
        for paths in ([],['site/data.json'],['site/style.css','scanner.py'],['site/style.css','sources.json'],
                      ['site/../scanner.py'],['site/unknown.js'],['.github/workflows/scan.yml']):
            self.assertFalse(static_only(paths),paths)
