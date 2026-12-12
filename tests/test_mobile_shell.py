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
                         ['home', 'saved', 'profile'])
        self.assertIsNotNone(self.page.select_one('#profile button[data-tab="monitor"]'))
        self.assertIsNotNone(self.page.select_one('#profile [data-tab="notifications"]'))
        self.assertIsNotNone(self.page.select_one('#profile button[data-tab="schools"]'))
        self.assertIsNone(self.page.select_one('#home-aside'))
        self.assertIsNotNone(self.page.select_one('#notifications #telegram-bot'))
        self.assertTrue(self.page.select_one('#profile').has_attr('hidden'))
        self.assertIsNotNone(self.page.select_one('#monitor .metrics'))

    def test_search_and_deadline_are_available_when_advanced_filters_are_closed(self):
        self.assertIsNotNone(self.page.select_one('#filters .search-controls #q'))
        self.assertIsNotNone(self.page.select_one('#filters .primary-filters #status'))
        self.assertFalse(self.page.select_one('#filter-panel').has_attr('open'))
        self.assertEqual(len(self.page.select('#filters #province')), 1)
        self.assertIsNotNone(self.page.select_one('#active-filters'))

    def test_manual_scan_opens_authorized_github_workflow(self):
        action=self.page.select_one('#manual-scan')
        self.assertEqual(action['href'],'https://github.com/salottinorelazioni-dot/PsicoAvvisi/actions/workflows/scan.yml')
        self.assertEqual(action['target'],'_blank')
        self.assertIn('noopener',action['rel'])
        self.assertIn('force_scan',self.page.select_one('#scan-help').get_text())
