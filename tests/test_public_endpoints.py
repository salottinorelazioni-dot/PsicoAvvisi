from unittest import TestCase
from unittest.mock import patch

from scanner import Crawler, canonical


class PublicEndpointTests(TestCase):
    def test_nonpublic_urls_never_send_a_request(self):
        crawler=Crawler()
        self.addCleanup(crawler.session.close)
        with patch.object(crawler.session,'get') as network:
            for url in ('http://10.10.0.50:8080/bando','http://127.0.0.1/','http://localhost/',
                        'http://172.16.0.1/','http://[::1]/','http://10.1/','http://user:pwd@ente.it/'):
                self.assertEqual(canonical('https://ente.it/albo',url),'')
                with self.assertRaisesRegex(RuntimeError,'non pubblico'):
                    crawler.get(url)
            network.assert_not_called()
        self.assertEqual(canonical('https://ente.it/albo','/bando'),'https://ente.it/bando')
