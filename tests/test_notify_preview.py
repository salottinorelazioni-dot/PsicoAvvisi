from unittest import TestCase

from notify_preview import select_notices


class NotificationPreviewTests(TestCase):
    def setUp(self):
        self.notice={'id':'one','title':'Avviso','url':'https://ente.it/bando',
                     'deadline':'2026-12-09','deadline_source':'https://ente.it/bando',
                     'deadline_evidence':'Candidature entro 09/12/2026 ore 12:00',
                     'notice_details':{'deadline_time':'12:00'},
                     'status':'scadenza rilevata','validity_version':2}

    def test_deduplicates_an_already_notified_alias(self):
        revised={**self.notice,'id':'two','alias_ids':['one']}
        self.assertEqual(select_notices([revised],['id:one'],'2026-12-09','11:30'),[])
        self.assertEqual(len(select_notices([revised,self.notice],[],'2026-12-09','11:30')),1)

    def test_conflicts_and_expired_times_are_excluded(self):
        conflict={**self.notice,'deadline_conflicts':[{'date':'2026-12-10'}]}
        self.assertEqual(select_notices([conflict],[],'2026-12-09','11:30'),[])
        self.assertEqual(select_notices([self.notice],[],'2026-12-09','12:01'),[])
        self.assertEqual(len(select_notices([self.notice],[],'2026-12-09','11:30')),1)
