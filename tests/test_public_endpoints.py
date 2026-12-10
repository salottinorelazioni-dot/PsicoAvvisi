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

    def test_hash_router_uses_published_tenant_and_keeps_ordinary_links_canonical(self):
        base = 'https://www.portaleargo.it/'
        self.assertEqual(canonical(base, '/albopretorio/online/#/?customerCode=SS12345'),
                         base + 'albopretorio/online/#/?customerCode=SS12345')
        self.assertEqual(canonical(base, '/avviso.pdf#page=1'), base + 'avviso.pdf')

    def test_recognizes_public_download_routes(self):
        from acquisition import public_attachment

        self.assertTrue(public_attachment('https://scuola.edu.it/dsi-download/7667/7668/'))
        self.assertTrue(public_attachment('https://trasparenza-pa.net/action/download.php?file_id=1234'))
        self.assertTrue(public_attachment('https://gecodoc-argoweb.eu-south-1.portaleargo.it/AWP/SC28747/abc123'))
        self.assertFalse(public_attachment('https://trasparenza-pa.net/?codcli=SS16825'))
