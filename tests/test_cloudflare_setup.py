from unittest import TestCase
from unittest.mock import patch
from cloudflare_setup import discover,subdomain,SetupError

ACCOUNT='a'*32
class SetupTests(TestCase):
    def test_single_account_discovery(self):
        with patch('cloudflare_setup.call',return_value=(200,{'success':True,'result':[{'id':ACCOUNT}],'result_info':{'total_count':1}})):
            self.assertEqual(discover('fake'),ACCOUNT)
    def test_multiple_accounts_fail_closed(self):
        with patch('cloudflare_setup.call',return_value=(200,{'success':True,'result':[{'id':ACCOUNT}],'result_info':{'total_count':2}})):
            with self.assertRaises(SetupError):discover('fake')
    def test_existing_domain_is_preserved(self):
        with patch('cloudflare_setup.call',return_value=(200,{'success':True,'result':{'subdomain':'existing'}})) as call:
            self.assertEqual(subdomain('fake',ACCOUNT),('existing',False))
            self.assertEqual(call.call_count,1)
    def test_missing_domain_only_created_on_specific_not_found(self):
        with patch('cloudflare_setup.secrets.token_hex',return_value='abcde12345'),patch('cloudflare_setup.call',side_effect=[
            (404,{'success':False,'errors':[{'code':10007}]}),
            (200,{'success':True,'result':{'subdomain':'psicoavvisi-abcde12345'}})]) as call:
            self.assertEqual(subdomain('fake',ACCOUNT),('psicoavvisi-abcde12345',True))
            self.assertEqual(call.call_args.args[1],'PUT')
    def test_permission_error_never_mutates(self):
        with patch('cloudflare_setup.call',return_value=(403,{'success':False,'errors':[]})) as call:
            with self.assertRaises(SetupError):subdomain('fake',ACCOUNT)
            self.assertEqual(call.call_count,1)
