from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from telegram_digest import digest_events, find_chat, public_config, send_digest, telegram_result


class TelegramDigestTests(TestCase):
    def setUp(self):
        self.now=datetime(2026,12,9,10,tzinfo=timezone.utc)
        self.row={'id':'one','title':'Avviso','url':'https://ente.example.it/bando',
                  'deadline':'2026-12-10','deadline_source':'https://ente.example.it/bando','deadline_evidence':'Candidature entro 10/12/2026',
                  'first_seen':'2026-12-09T08:13:00+00:00','status':'scadenza rilevata','validity_version':2}

    def test_preview_skip_stale_duplicates_and_preserve_updates(self):
        alias={**self.row,'id':'two','alias_ids':['one']}
        initial=digest_events([self.row,alias],[],self.now)
        self.assertEqual(len(initial),1)
        self.assertEqual(digest_events([alias],initial,self.now),[])
        self.assertFalse(digest_events([{**self.row,'first_seen':'2026-12-01T10:00:00+00:00'}],[],self.now))
        revised={**alias,'replaced_by':{'type':'proroga','url':'https://ente.example.it/proroga','deadline':'2026-12-12'}}
        result=digest_events([revised],initial,self.now)
        self.assertIn('Proroga',result[0]['text'])
        self.assertEqual(digest_events([revised],initial+result,self.now),[])
        conflict={**self.row,'deadline_conflicts':[{'date':'2026-12-11'}]}
        self.assertEqual(digest_events([conflict],[],self.now),[])

    def test_persistence_occurs_before_chat_and_ambiguous_send_is_not_replayed(self):
        events=digest_events([self.row],[],self.now)
        timeline=[]
        persister=Mock(side_effect=lambda path,state,message:timeline.append(('saved',state.copy())))
        sender=Mock(side_effect=lambda *args:timeline.append(('send',None)) or 'uncertain')
        self.assertEqual(send_digest(events,[],Path('state.json'),'hidden','123',self.now,persist=persister,send=sender),'uncertain')
        self.assertEqual([x[0] for x in timeline],['saved','send'])
        state=timeline[0][1]
        self.assertEqual(state[0]['state'],'pending')
        self.assertEqual(digest_events([self.row],state,self.now),[])
        self.assertNotIn('text',state[0])

    def test_definitive_rejection_is_distinct_from_unknown_delivery(self):
        with patch('telegram_digest.requests.post') as request:
            request.return_value.status_code=429
            request.return_value.ok=False
            request.return_value.json.return_value={'ok':False}
            self.assertEqual(telegram_result('hidden','123','test'),'rejected')
            request.return_value.status_code=503
            self.assertEqual(telegram_result('hidden','123','test'),'uncertain')

    def test_reminder_uses_official_document_and_is_sent_only_once(self):
        row={**self.row,'primary_document_url':'https://ente.example.it/originale.pdf'}
        seen=[{**entry,'date':self.now.isoformat()} for entry in digest_events([row],[],self.now)]
        self.assertEqual(digest_events([row],seen,self.now),[])
        tomorrow=self.now+timedelta(days=1)
        reminder=digest_events([row],seen,tomorrow)
        self.assertEqual(len(reminder),1)
        self.assertIn('Scade oggi',reminder[0]['text'])
        self.assertIn(row['primary_document_url'],reminder[0]['text'])
        self.assertEqual(digest_events([row],seen+reminder,tomorrow),[])

    def test_public_config_checks_credentials_without_publishing_them(self):
        token='123:'+'x'*26
        with patch('telegram_digest.telegram_read',side_effect=[
                {'username':'PsicoTestBot','sensitive':'hidden'},{'id':12345,'title':'hidden'}]) as read:
            self.assertEqual(public_config(token,'12345'),{'status':'ready','username':'PsicoTestBot'})
        self.assertEqual([call.args[1] for call in read.call_args_list],['getMe','getChat'])
        self.assertEqual(public_config(None,'12345'),{'status':'missing'})

    def test_pairing_accepts_only_matching_private_chat(self):
        code='Az3x8_abcDEF'
        updates=[
            {'message':{'chat':{'type':'group','id':-77},'text':f'/start {code}'}},
            {'message':{'chat':{'type':'private','id':99},'text':'/start other'}},
            {'message':{'chat':{'type':'private','id':88},'text':f'/start {code}'}}]
        with patch('telegram_digest.telegram_read',return_value=updates):
            self.assertEqual(find_chat('hidden',code),88)
