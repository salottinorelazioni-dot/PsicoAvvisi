from unittest import TestCase
from unittest.mock import patch
from institutional_monitor import PublicReader, ARI

URL = ARI + '/?region=Campania'
CARD = '<a href="https://www.inpa.gov.it/example">Fonte ufficiale</a>'


class ObscuraTests(TestCase):
    def setUp(self):
        self.reader = PublicReader()
        self.reader.browser = True
        self.addCleanup(self.reader.close)
        for name, value in [('obscura_browser.executable', '/test'),
                            ('obscura_browser.render', CARD),
                            ('institutional_browser.arianna', 'chromium')]:
            mock = patch(name, return_value=value)
            setattr(self, name.split('.')[-1], mock.start())
            self.addCleanup(mock.stop)

    def test_valid(self):
        self.assertEqual(self.reader.rendered(URL), CARD)
        self.arianna.assert_not_called()

    def test_empty_or_invalid(self):
        self.render.return_value = '<html>Loading</html>'
        self.assertEqual(self.reader.rendered(URL), 'chromium')

    def test_timeout(self):
        self.render.side_effect = TimeoutError()
        self.assertEqual(self.reader.rendered(URL), 'chromium')

    def test_missing(self):
        self.executable.return_value = None
        self.assertEqual(self.reader.rendered(URL), 'chromium')
        self.render.assert_not_called()

    def test_denial_stops_both(self):
        def refuse(*args):
            self.reader._denied(URL)
            raise TimeoutError()
        self.render.side_effect = refuse
        self.assertEqual(self.reader.rendered(URL), '')
        self.assertEqual(self.reader.rendered(URL), '')
        self.render.assert_called_once()
        self.arianna.assert_not_called()

    def test_browser_disabled(self):
        self.reader.browser = False
        self.assertEqual(self.reader.rendered(URL), '')
        self.executable.assert_not_called()
