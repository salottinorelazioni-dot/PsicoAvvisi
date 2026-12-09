import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup

from acquisition import institutional_listing
from scanner import Crawler, canonical


class InstitutionalListingTests(unittest.TestCase):
    def setUp(self):
        self.base = 'https://ente.example.it/albo'
        self.detail = 'https://ente.example.it/avvisi/32'
        self.file = 'https://documenti.example.it/download?id=32'
        self.title = 'Concorso pubblico per il Centro Famiglia'
        self.source = {'id': 'test', 'name': 'Ente', 'province': 'Salerno',
                       'sector': 'Enti pubblici', 'url': self.base, 'read_generic_notices': True}

    def test_title_and_named_download_are_associated_with_the_correct_row(self):
        soup = BeautifulSoup("""
            <table><thead><tr><th>Numero</th><th>Oggetto</th><th>Documenti</th></tr></thead>
            <tbody><tr><td>32</td><td><a href="/avvisi/32">Concorso pubblico per il Centro Famiglia</a></td>
            <td><a href="https://documenti.example.it/download?id=32" download>Bando</a>
                <a href="/modulo.pdf">Domanda</a><a href="file:///tmp/test.pdf">Allegato</a></td></tr>
            <tr><td>33</td><td>Altro avviso</td><td><a href="/avviso-33.pdf">Bando</a></td></tr></tbody></table>
        """, 'html.parser')
        links, attachments = institutional_listing(soup, self.base, canonical)
        self.assertIn((self.title, self.detail), links)
        self.assertEqual(attachments[self.detail],
                         (self.file, [self.file, 'https://ente.example.it/modulo.pdf']))
        self.assertIn(('Altro avviso', 'https://ente.example.it/avviso-33.pdf'), links)

    def test_opaque_named_file_proves_requirement_for_enrolled_source(self):
        crawler = Crawler(15)
        self.addCleanup(crawler.session.close)
        crawler.institutional_attachments[self.base] = {self.detail: (self.file, [self.file])}
        responses = {
            self.base: ('html', '', [(self.title, self.detail)], self.base),
            self.detail: ('html', '', [], self.detail),
            self.file: ('pdf', 'Requisiti di accesso: laurea magistrale in Psicologia (LM-51).', [], self.file),
        }
        with patch.object(crawler, 'get', side_effect=responses.__getitem__):
            rows, summary = crawler.scan(self.source)
        self.assertEqual(summary['acquisition']['generic_matches'], 1)
        self.assertEqual(rows[0]['primary_document_url'], self.file)
        self.assertEqual(rows[0]['document_evidence']['degree']['source'], self.file)

    def test_generic_budget_prioritizes_context_over_earlier_generic_matches(self):
        crawler = Crawler(15)
        self.addCleanup(crawler.session.close)
        earlier = [(f'Concorso pubblico amministrativo {i}', f'{self.base}/{i}') for i in range(5)]
        responses = {url: ('html', '', [], url) for _, url in [*earlier, (self.title, self.detail)]}
        responses[self.base] = ('html', '', [*earlier, (self.title, self.detail)], self.base)
        with patch.object(crawler, 'get', side_effect=responses.__getitem__) as read:
            _, summary = crawler.scan(self.source)
        self.assertEqual(read.call_args_list[1].args[0], self.detail)
        self.assertEqual(summary['acquisition']['generic_read'], 3)
