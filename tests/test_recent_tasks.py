import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
TASK=Path(__file__).resolve().parents[1]/'dashboard'/'task.py'
class RecentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.project=self.root/'project';self.project.mkdir()
    def cli(self,*args,ok=True):
        r=subprocess.run([sys.executable,str(TASK),*args],cwd=self.project,
            env=dict(os.environ,HOME=str(self.root),USERPROFILE=str(self.root)),capture_output=True,text=True)
        self.assertEqual(r.returncode,0 if ok else 2,r.stderr)
        return r.stdout
    def test_commands(self):
        p=json.loads(self.cli('plan','show last tasks','show last tasks 12','resume task T-demo-00001'))
        self.assertEqual(p['actions'],['show last tasks','show last tasks 12','resume task T-demo-00001'])
        for cmd in ('show last tasks 0','show last tasks nope','resume task','resume task bad/id'):
            self.cli('plan',cmd,ok=False)
    def test_recent(self):
        self.assertEqual(json.loads(self.cli('recent'))['items'],[])
        self.assertFalse((self.root/'.lean-task').exists())
        ids=[self.cli('new','Title '+str(i)).split()[0] for i in range(10)]
        self.cli('save',ids[-1],'1','done','Title 9','Verified','none')
        recent=json.loads(self.cli('recent'))
        self.assertEqual(len(recent['items']),8)
        self.assertEqual(recent['items'][0]['id'],ids[-1])
        self.assertEqual(recent['items'][0]['status'],'done')
        self.assertEqual(len(json.loads(self.cli('recent','3'))['items']),3)
        self.assertEqual(len(json.loads(self.cli('recent','10','--offset','8'))['items']),2)
        self.cli('recent','0',ok=False)
        self.cli('recent','8','--offset','8',ok=False)
