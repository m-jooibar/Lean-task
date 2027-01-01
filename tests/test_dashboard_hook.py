import io,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
import dashboard_hook as hook
import dashboard_hook_setup as setup

class HookTests(unittest.TestCase):
    def test_once_and_optout(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ,{'HOME':home}), \
             patch.object(hook,'poll',return_value=None), patch.object(hook,'automatic',return_value=True), patch.object(hook,'ensure') as ensure:
            def invoke(prompt,session='session-1'):
                output=io.StringIO()
                with patch.object(sys,'stdin',io.StringIO(json.dumps(dict(prompt=prompt,session_id=session)))),patch('sys.stdout',output):
                    hook.main()
                return output.getvalue()
            self.assertEqual(invoke('skip lean-task'),'')
            self.assertIn('UserPromptSubmit',invoke('private prompt'))
            self.assertEqual(invoke('another prompt'),'')
            self.assertEqual(ensure.call_count,1)
            files=list((Path(home)/'.lean-task/dashboard-sessions').iterdir())
            self.assertEqual(len(files),1)
            self.assertNotIn('private',files[0].read_text())
    def test_merge_idempotently(self):
        with tempfile.TemporaryDirectory() as home:
            p=Path(home)/'hooks.json';p.write_text('{"hooks":{"Stop":[]}}')
            setup.install(home);setup.install(home)
            hooks=json.loads(p.read_text())['hooks']
            self.assertIn('Stop',hooks)
            self.assertEqual(len(hooks['UserPromptSubmit']),1)
