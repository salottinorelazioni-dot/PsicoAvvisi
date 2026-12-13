from datetime import datetime, timezone, timedelta
from unittest import TestCase
from unittest.mock import patch, Mock
from telegram_bot import authorized, listing, process, trigger, reply, MENU
from telegram_preferences import DEFAULT, encode, decode, matches, ConfigurationError, save, load
from telegram_digest import digest_events

class TelegramBotTests(TestCase):
    def setUp(self):
        self.now=datetime(2026,12,13,9,tzinfo=timezone.utc)
        self.row={'id':'one','title':'Psicologo scolastico','url':'https://example.edu.it/bando.pdf',
                  'sector':'Scuole','province':'Napoli','entity':'Istituto',
                  'deadline':'2026-12-15','deadline_source':'https://example.edu.it/bando.pdf',
                  'deadline_evidence':'Candidature entro 15 dicembre','first_seen':self.now.isoformat(),
                  'status':'scadenza rilevata','validity_version':2}
        self.archive={'notices':[self.row],'last_scan':self.now.isoformat()}
    def message(self,id,text,chat=123,kind='private',sender=None,date=None):
        return {'update_id':id,'message':{'chat':{'id':chat,'type':kind},
            'from':{'id':chat if sender is None else sender,'is_bot':False},
            'date':int(self.now.timestamp()) if date is None else date,'text':text}}
    def test_only_configured_private_sender_can_trigger(self):
        self.assertTrue(authorized(self.message(1,'/cerca'),'123'))
        self.assertFalse(authorized(self.message(2,'/cerca',chat=124),'123'))
        self.assertFalse(authorized(self.message(3,'/cerca',kind='group'),'123'))
        self.assertFalse(authorized(self.message(4,'/cerca',sender=124),'123'))
    def test_listing_uses_verified_deadline_sector_and_original(self):
        rows=[self.row,{**self.row,'title':'Unverified','deadline_evidence':''},
              {**self.row,'title':'Closed','deadline':'2026-12-10'},
              {**self.row,'title':'Internal','document_evidence':{'external_access':{'value':'restricted'}}}]
        answer=listing({'notices':rows},'/scuole',self.now)
        self.assertIn('1 bandi verificati',answer)
        self.assertIn('Psicologo scolastico',answer)
        self.assertNotIn('Unverified',answer)
        self.assertNotIn('Closed',answer)
        self.assertNotIn('Internal',answer)
        self.assertIn('Nessun bando',listing({'notices':rows},'/sanita',self.now))
    def test_trigger_only_when_idle_and_fixed_workflow(self):
        with patch('telegram_bot.runs',return_value=[{'status':'in_progress'}]),patch('telegram_bot.github') as gh:
            self.assertIn('già in corso',trigger('fake',self.now));gh.assert_not_called()
        with patch('telegram_bot.runs',return_value=[]),patch('telegram_bot.github',return_value=(204,None)) as gh:
            self.assertIn('richiesta a GitHub',trigger('fake',self.now))
            self.assertEqual(gh.call_args.args[3],{'ref':'main','inputs':{'mode':'force_scan'}})
        with patch('telegram_bot.runs',return_value=[{'status':'completed','event':'workflow_dispatch','created_at':self.now.isoformat()}]),patch('telegram_bot.github') as gh:
            self.assertIn('15 minuti',trigger('fake',self.now));gh.assert_not_called()
    def test_batch_ack_unauthorized_and_duplicate_scan(self):
        calls=[]
        updates=[self.message(1,'/cerca',chat=124),self.message(2,'/start'),
                 self.message(3,'/cerca',date=int((self.now-timedelta(hours=1)).timestamp())),
                 self.message(4,'Nuova ricerca'),self.message(5,'/cerca')]
        def read(token,method,data):
            calls.append((method,data))
            if method=='getUpdates':return [] if 'offset' in data else updates
            if method=='setMyCommands':return True
            return {'message_id':9}
        handler=Mock(return_value=('ok',MENU))
        self.assertEqual(process('fake','123','gh',self.archive,self.now,True,read=read,respond=handler),4)
        self.assertEqual([x.args[0] for x in handler.call_args_list],['/start','Nuova ricerca'])
        self.assertEqual(calls[-1][1]['offset'],6)
        self.assertTrue(all(x[1]['chat_id']==123 for x in calls if x[0]=='sendMessage'))
    def test_cipher_roundtrip_and_rotation(self):
        p={**DEFAULT,'province':'Napoli','paused':True}
        encrypted=encode(p,'fake-bot','123')
        self.assertNotIn('Napoli',encrypted)
        self.assertEqual(decode(encrypted,'fake-bot','123'),p)
        with self.assertRaises(ConfigurationError):decode(encrypted,'rotated','123')
        with self.assertRaises(ConfigurationError):decode(encrypted,'fake-bot','456')
        self.assertTrue(matches(self.row,p))
        self.assertFalse(matches(self.row,{**p,'sector':'Sanità'}))
    def test_preference_writes_only_explicit_setting(self):
        with patch('telegram_bot.load',return_value=dict(DEFAULT)),patch('telegram_bot.save') as persist:
            reply('/impostazioni',self.archive,'gh','bot','123',self.now)
            persist.assert_not_called()
            reply('Provincia: Napoli',self.archive,'gh','bot','123',self.now)
            self.assertEqual(persist.call_args.args[3]['province'],'Napoli')
            reply('Settore: Sanità',self.archive,'gh','bot','123',self.now)
            self.assertEqual(persist.call_args.args[3]['sector'],'Sanità')
    def test_digest_reminders_can_be_disabled(self):
        prior=digest_events([self.row],[],self.now)
        self.assertEqual(len(prior),1)
        for event in prior:event['date']=self.now.isoformat()
        later=self.now+timedelta(days=1)
        self.assertEqual(len(digest_events([self.row],prior,later)),1)
        self.assertEqual(digest_events([self.row],prior,later,reminders=False),[])

    def test_lazio_menu_listing_and_notification_scope(self):
        rows=[self.row,{**self.row,'province':'Roma','title':'Roma scuola'},{**self.row,'province':'Viterbo','title':'Viterbo scuola'},{**self.row,'province':'Roma','sector':'Sanità','title':'Roma sanità'}]
        out=listing({'notices':rows},'/lazio',self.now)
        self.assertIn('Roma scuola',out)
        self.assertIn('Viterbo scuola',out)
        self.assertNotIn('Roma sanità',out)
        self.assertNotIn('Napoli',out)
        p={**DEFAULT,'province':'Lazio','sector':'Scuole'}
        self.assertTrue(matches(rows[1],p))
        self.assertTrue(matches(rows[2],p))
        self.assertFalse(matches(rows[0],p))
        self.assertFalse(matches(rows[3],{**p,'sector':'Tutti'}))
        self.assertFalse(matches(rows[2],{**p,'province':'Roma'}))
        self.assertEqual(decode(encode(p,'fake','123'),'fake','123'),p)
        self.assertIn('Lazio (scuole)',sum(MENU['keyboard'],[]))
        with patch('telegram_bot.load',return_value={**DEFAULT,'sector':'Sanità'}),patch('telegram_bot.save') as persist:
            _,keyboard=reply('/impostazioni',self.archive,'gh','bot','123',self.now)
            for area in ('Lazio','Roma','Frosinone','Latina','Rieti','Viterbo'):
                self.assertIn('Provincia: '+area,sum(keyboard['keyboard'],[]))
            reply('Provincia: Lazio',self.archive,'gh','bot','123',self.now)
            self.assertEqual(persist.call_args.args[3],p)
