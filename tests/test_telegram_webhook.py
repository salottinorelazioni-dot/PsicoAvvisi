from unittest import TestCase
from unittest.mock import patch,Mock
from telegram_webhook import origin,derived,activate,rollback,preferences
from telegram_preferences import DEFAULT,ConfigurationError
from telegram_index import build_index

BASE='https://psicoavvisi-telegram.example.workers.dev'
class WebhookTests(TestCase):
    def test_strict_origin_and_distinct_secrets(self):
        self.assertEqual(origin(BASE+'/telegram'),BASE)
        for url in (BASE+'/other',BASE+'/telegram?x=1',BASE+'.evil.com/telegram','https://other.example/telegram'):
            with self.assertRaises(ConfigurationError):origin(url)
        self.assertNotEqual(derived('fake','123','control'),derived('fake','123','webhook'))
    def test_activation_health_before_switch_and_no_drop(self):
        with patch('telegram_webhook.info',side_effect=['',BASE+'/telegram']),patch('telegram_webhook.load',return_value=DEFAULT),patch('telegram_webhook.worker_call',return_value={'ready':True}) as worker,patch('telegram_webhook.telegram_read',return_value=True) as bot,patch('telegram_webhook.github') as gh:
            activate(BASE,'fake','123','gh')
            self.assertEqual([x.args[1] for x in worker.call_args_list],['/admin/import','/admin/health'])
            self.assertEqual([x.args[1] for x in bot.call_args_list],['setMyCommands','setWebhook'])
            self.assertFalse(bot.call_args.args[2]['drop_pending_updates'])
            self.assertEqual(gh.call_args.args[2],'/actions/workflows/telegram-bot.yml/disable')
    def test_failed_health_never_registers_webhook(self):
        with patch('telegram_webhook.info',return_value=''),patch('telegram_webhook.load',return_value=DEFAULT),patch('telegram_webhook.worker_call',side_effect=[{'ready':True},{'ready':False}]),patch('telegram_webhook.telegram_read') as bot,patch('telegram_webhook.github') as gh:
            with self.assertRaises(ConfigurationError):activate(BASE,'fake','123','gh')
            bot.assert_not_called();gh.assert_not_called()
    def test_no_overwrite_unrelated_webhook(self):
        with patch('telegram_webhook.info',return_value='https://other.example/webhook'),patch('telegram_webhook.worker_call') as worker:
            with self.assertRaises(ConfigurationError):activate(BASE,'fake','123','gh')
            worker.assert_not_called()
    def test_rollback_saves_preferences_before_delete(self):
        p={**DEFAULT,'paused':True}
        timeline=[]
        with patch('telegram_webhook.info',side_effect=[BASE+'/telegram','']),patch('telegram_webhook.worker_call',return_value=p),patch('telegram_webhook.save',side_effect=lambda *a:timeline.append('save')),patch('telegram_webhook.telegram_read',side_effect=lambda *a:timeline.append('delete') or True),patch('telegram_webhook.github',side_effect=lambda *a,**k:timeline.append('enable')):
            rollback('fake','123','gh')
        self.assertEqual(timeline,['save','delete','enable'])
    def test_digest_reads_active_worker_not_stale_git_settings(self):
        with patch('telegram_webhook.info',return_value=BASE+'/telegram'),patch('telegram_webhook.worker_call',return_value={**DEFAULT,'paused':True}),patch('telegram_webhook.load') as load:
            self.assertTrue(preferences('gh','bot','123')['paused']);load.assert_not_called()
    def test_index_only_documented_dates_and_public_fields(self):
        row={'id':'one','title':'Psicologo','url':'https://example.edu.it/bando','deadline':'2026-12-15','deadline_source':'https://example.edu.it/bando','deadline_evidence':'Candidature entro 15 dicembre','status':'scadenza rilevata','validity_version':2,'private_field':'not public'}
        d=build_index({'notices':[row,{**row,'deadline_evidence':''},{**row,'document_evidence':{'external_access':{'value':'restricted'}}}]})
        self.assertEqual(len(d['rows']),1)
        self.assertNotIn('private_field',d['rows'][0]);self.assertEqual(d['rows'][0]['dates'],[('2026-12-15','')])
