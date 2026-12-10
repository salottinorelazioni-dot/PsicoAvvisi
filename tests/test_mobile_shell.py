from pathlib import Path
import unittest

from bs4 import BeautifulSoup


class MobileShellTests(unittest.TestCase):
    def setUp(self):
        index = Path(__file__).resolve().parents[1]/'site/index.html'
        self.page = BeautifulSoup(index.read_text(), 'html.parser')

    def test_mobile_navigation_keeps_profile_and_diagnostics_reachable(self):
        nav = self.page.select_one('nav')
        self.assertEqual([button['data-tab'] for button in nav.select(':scope > button')],
                         ['home', 'list', 'saved', 'notifications', 'profile'])
        self.assertIsNotNone(self.page.select_one('#profile button[data-tab="monitor"]'))
        self.assertIsNotNone(self.page.select_one('#notifications #telegram-bot'))
        self.assertTrue(self.page.select_one('#profile').has_attr('hidden'))
        self.assertIsNotNone(self.page.select_one('#monitor .metrics'))

    def test_search_and_deadline_are_available_when_advanced_filters_are_closed(self):
        self.assertIsNotNone(self.page.select_one('#filters .search-controls #q'))
        self.assertIsNotNone(self.page.select_one('#filters #filter-panel #status'))
        self.assertFalse(self.page.select_one('#filter-panel').has_attr('open'))
        self.assertEqual(len(self.page.select('#filters #province')), 1)
        self.assertIsNotNone(self.page.select_one('#active-filters'))
