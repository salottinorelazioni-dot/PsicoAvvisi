from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from bs4 import BeautifulSoup
from evidence import extract_evidence
from institutional_portals import UNISA_TEACHING, unisa_teaching_page
from schedule_guard import scanned_today
from validity import deadline


class ScheduleGuardTests(TestCase):
    def test_uses_rome_day_and_ignores_targeted_updates(self):
        with TemporaryDirectory() as work:
            archived = Path(work) / 'data.json'
            archive = {'last_scan':'2026-12-08T23:15:00+00:00',
                       'last_institutional_scan':'2026-12-09T08:13:00+00:00'}
            archived.write_text(json.dumps(archive))
            self.assertTrue(scanned_today(archived,date(2026,12,9)))
            self.assertFalse(scanned_today(archived,date(2026,12,8)))
            self.assertFalse(scanned_today(archived,date(2026,12,10)))
            archive['last_scan'] = '2026-12-08T23:15:00'
            archived.write_text(json.dumps(archive))
            self.assertFalse(scanned_today(archived,date(2026,12,9)))

    def test_publish_recovery_requires_live_timestamp_to_match_archive(self):
        with TemporaryDirectory() as work:
            archived = Path(work) / 'data.json'
            published = Path(work) / 'live.json'
            archived.write_text('{"last_scan":"2026-12-09T07:13:00+00:00"}')
            published.write_text('{"last_scan":"2026-12-09T07:12:00+00:00"}')
            self.assertFalse(scanned_today(published,date(2026,12,9),reference=archived))
            published.write_text(archived.read_text())
            self.assertTrue(scanned_today(published,date(2026,12,9),reference=archived))
            published.write_text('<html>')
            self.assertFalse(scanned_today(published,date(2026,12,9),reference=archived))


class ExternalAccessTests(TestCase):
    def test_open_clause_not_merely_reference_to_external_service(self):
        url = 'https://example.test/avviso'
        proof = extract_evidence([(url,'Possono partecipare i professionisti esterni.')])
        self.assertEqual(proof['external_access']['value'],'allowed')
        self.assertEqual(proof['external_access']['source'],url)
        self.assertNotIn('external_access',extract_evidence([(url,'Il progetto prevede servizi libero-professionali.')]))

    def test_conditional_and_restricted_are_distinct(self):
        url = 'https://example.test/avviso'
        internal = 'Procedura riservata al personale interno.'
        conditional = 'In mancanza di personale interno si potrà ricorrere a esperti esterni.'
        self.assertEqual(extract_evidence([(url,internal)])['external_access']['value'],'restricted')
        self.assertEqual(extract_evidence([(url,internal+' '+conditional)])['external_access']['value'],'conditional')
        self.assertEqual(extract_evidence([(url,'Non possono partecipare i professionisti esterni.')])['external_access']['value'],'restricted')

    def test_opposing_clauses_never_enter_open_filter(self):
        parts = [('https://example.test/a','Possono partecipare i professionisti esterni.'),
                 ('https://example.test/b','Procedura riservata al personale interno.')]
        self.assertEqual(extract_evidence(parts)['external_access']['value'],'conflict')


class TeachingListingTests(TestCase):
    def test_generic_title_uses_individual_panel_topic_and_deadline(self):
        url = 'https://web.unisa.it'+UNISA_TEACHING
        soup = BeautifulSoup(f'''
            <div class="panel panel-primary anchor">
              <div class="panel-heading"><a href="{url}?anno=2026&amp;bando=15035">Avviso di selezione pubblica</a></div>
              <table>
                <tr><td></td><td>Scadenza</td><td><strong>9 Dicembre 2026 alle ore 12:00</strong> SCADE OGGI</td></tr>
                <tr><td></td><td>Insegnamenti</td><td><table>
                  <tr><td>01 Ergonomia Cognitiva</td></tr><tr><td>02 Diritto romano</td></tr>
                </table></td></tr>
              </table>
              <a href="uploads/rescue/139/15035/bando.pdf">Bando</a>
              <a href="https://elsewhere.test/uploads/rescue/fake.pdf">PDF</a>
            </div>
            <div class="panel panel-default anchor">
              <div class="panel-heading"><a href="{url}?anno=2026&amp;bando=15036">Avviso di selezione pubblica</a></div>
              <table>
                <tr><td></td><td>Scadenza</td><td><strong>20 Dicembre 2026 alle ore 14:00</strong></td></tr>
                <tr><td></td><td>Insegnamenti</td><td>Diritto romano</td></tr>
              </table>
            </div>
        ''','html.parser')
        entries = unisa_teaching_page(soup,url)
        self.assertEqual(list(entries),[url+'?anno=2026&bando=15035'])
        entry = next(iter(entries.values()))
        self.assertEqual(entry['subject'],'01 Ergonomia Cognitiva')
        self.assertEqual(entry['documents'],['https://web.unisa.it/uploads/rescue/139/15035/bando.pdf'])
        self.assertEqual(deadline('Scadenza presentazione domande: '+entry['closing'])[0],'2026-12-09')
