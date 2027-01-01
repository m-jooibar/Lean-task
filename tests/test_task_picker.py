import json,os,subprocess,sys,tempfile,time,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
import task_picker as picker
TASK=Path(__file__).resolve().parents[1]/'dashboard'/'task.py'

class PickerTests(unittest.TestCase):
    def test_project_selection_and_wait(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);a=base/'alpha';b=base/'beta';a.mkdir();b.mkdir()
            env=dict(os.environ,HOME=d,USERPROFILE=d)
            def task(root,title):
                return subprocess.check_output([sys.executable,str(TASK),'new',title],cwd=root,env=env,text=True).split()[0]
            aid=task(a,'Alpha work');bid=task(b,'Beta work')
            with patch.object(picker,'HOME',base/'.lean-task'):
                key='a'*48
                session=dict(created=time.time(),count=8,current_root=str(a),current_project=picker.project_key(a),selection=None)
                picker.write_session(key,session)
                proc=subprocess.Popen([sys.executable,str(TASK.with_name('task_picker.py')),'serve',key],
                    env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
                try:
                    for _ in range(100):
                        s=picker.read_session(key)
                        if s.get('port'):break
                        if proc.poll() is not None:self.fail(proc.stderr.read().decode())
                        time.sleep(.05)
                    else:self.fail('Picker did not start')
                    url='http://127.0.0.1:'+str(s['port'])
                    def request(path,body=None,auth=True):
                        headers={'X-Picker-Key':key} if auth else {}
                        if body is not None:headers.update({'Origin':url,'Content-Type':'application/json'})
                        req=urllib.request.Request(url+path,headers=headers,data=json.dumps(body).encode() if body else None)
                        with urllib.request.urlopen(req,timeout=3) as r:return json.load(r)
                    projects=request('/api/projects')['projects']
                    self.assertEqual({p['name'] for p in projects},{'alpha','beta'})
                    beta=next(p for p in projects if p['name']=='beta')
                    rows=request('/api/tasks?project='+beta['key'])['items']
                    self.assertEqual(rows[0]['id'],bid)
                    self.assertEqual(request('/api/task?project='+beta['key']+'&id='+bid)['goal'],'Beta work')
                    with self.assertRaises(urllib.error.HTTPError):request('/api/projects',auth=False)
                    selected=request('/api/select',dict(project=beta['key'],id=bid))
                    self.assertEqual(selected['task']['id'],bid)
                    self.assertEqual(selected['project']['root'],str(b))
                    self.assertEqual(picker.result(key)['status'],'selected')
                    with self.assertRaises(urllib.error.HTTPError):request('/api/select',dict(project=beta['key'],id=bid))
                    out=subprocess.check_output([sys.executable,str(TASK.with_name('task_picker.py')),'wait',key,'--seconds','1'],env=env,text=True)
                    self.assertEqual(json.loads(out)['task']['id'],bid)
                finally:
                    proc.terminate();proc.wait(timeout=5)
                    if proc.stderr:proc.stderr.close()
