import os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
import providers

class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.env=patch.dict(os.environ,{'LEAN_TASK_HOME':str(self.root/'state')})
        self.env.start();self.addCleanup(self.env.stop)
        self.cfg=providers.configure(dict(id='deepseek',base='https://api.deepseek.com',
              model='deepseek-flash',env='TEST_PROVIDER_KEY',projects=[str(self.root)],enabled=True))
        providers.write_store({'deepseek':self.cfg})
    def test_redact(self):
        result=providers.sanitize('password="hello world"\napi_key=sk-abcdefghijklmnop\npostgres://user:pass@host/db')
        self.assertNotIn('hello',result);self.assertNotIn('abcdefghijklmnop',result);self.assertNotIn('user:pass',result)
        with self.assertRaises(providers.Error):providers.sanitize('-----BEGIN PRIVATE KEY-----abc')
    def test_approval_and_scope(self):
        _,clean,digest=providers.prepare('deepseek',self.root,'password=secret')
        self.assertIn('[REDACTED]',clean)
        with self.assertRaises(providers.Error):providers.send('deepseek',self.root,'password=secret','wrong')
        with self.assertRaises(providers.Error):providers.prepare('deepseek',self.root.parent,'hello')
        with patch.object(providers,'request',return_value={'choices':[{'message':{'content':'ok'}}],
                 'usage':{'prompt_tokens':10,'completion_tokens':2,'total_tokens':12}}) as request:
            result=providers.send('deepseek',self.root,'password=secret',digest,task='T-test-1')
            self.assertEqual(result['content'],'ok')
            self.assertNotIn('secret',request.call_args.args[2]['messages'][0]['content'])
        self.assertEqual(providers.usage_report()[0]['task'],'T-test-1')
    def test_endpoint_policy(self):
        with self.assertRaises(providers.Error):providers.configure(dict(id='deepseek',base='https://example.com'))
        with self.assertRaises(providers.Error):providers.validate_url('http://example.com')
        with self.assertRaises(providers.Error):providers.validate_url('https://user:pass@example.com')
