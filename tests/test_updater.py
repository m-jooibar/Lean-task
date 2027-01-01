import hashlib,io,json,os,re,shutil,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CURRENT=re.search(r'VERSION = "([^"]+)"',(ROOT/'dashboard/lean_task_version.py').read_text()).group(1)
NEXT='99.99'
sys.path.insert(0,str(ROOT/'dashboard'))
import lean_task_update as updater

def bundle(version,files):
    manifest=dict(format=1,version=version,files={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json',json.dumps(manifest))
        for k,v in files.items():z.writestr(k,v)
    return out.getvalue()

class UpdaterTests(unittest.TestCase):
    def files(self):
        with zipfile.ZipFile(ROOT/'update-bundle/lean-task-update.zip') as z:
            return {n:z.read(n) for n in z.namelist() if n!='manifest.json'}
    def test_bundle_and_rejection(self):
        files=self.files()
        self.assertEqual(updater.unpack(bundle(CURRENT,files))[0],CURRENT)
        bad=dict(files);bad['../escape.py']=b'print(1)'
        with self.assertRaises(updater.UpdateError):updater.unpack(bundle(CURRENT,bad))
        with self.assertRaises(updater.UpdateError):updater.unpack(bundle('9.99',files))
        with self.assertRaises(updater.UpdateError):updater.source_url('https://user:password@example.org/repo.git')
        with self.assertRaises(updater.UpdateError):updater.branch_name('../main')
    def test_default_source(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d, patch.object(updater,'SOURCE',Path(d)/'source.json'):
            self.assertEqual(updater.effective_source(),dict(url='https://github.com/m-jooibar/Lean-task.git',branch='main'))
    @unittest.skipUnless(shutil.which('git') and shutil.which('ssh-keygen'),'Git and OpenSSH required')
    def test_git_install_and_rollback(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);home=base/'home';home.mkdir()
            scriptdir=home/'.agents/skills/lean-task/scripts';scriptdir.mkdir(parents=True)
            for name in ('lean_task_update.py','lean_task_version.py','update_authorization.py'):
                shutil.copy(ROOT/'dashboard'/name,scriptdir/name)
            (home/'.lean-task').mkdir()
            (home/'.lean-task/guide-fa.html').write_text('original guide')
            repo=base/'repo';repo.mkdir();(repo/'update-bundle').mkdir()
            key=home/'.lean-task/owner/update-signing-key';key.parent.mkdir(mode=0o700)
            env=dict(os.environ,HOME=str(home),USERPROFILE=str(home))
            def raw_cli(*args):
                return subprocess.run([sys.executable,str(scriptdir/'lean_task_update.py'),*args],env=env,capture_output=True,text=True)
            self.assertFalse(json.loads(raw_cli('status').stdout)['owner_authorized'])
            self.assertNotEqual(raw_cli('install').returncode,0)
            self.assertNotEqual(raw_cli('rollback').returncode,0)
            subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-f',str(key)],check=True)
            key.chmod(0o600)
            public=subprocess.check_output(['ssh-keygen','-y','-f',str(key)],text=True).strip()
            auth=(scriptdir/'update_authorization.py').read_text()
            auth=re.sub(r'^OWNER_PUBLIC_KEY = .*$',lambda _: 'OWNER_PUBLIC_KEY = '+repr(public),auth,flags=re.M)
            (scriptdir/'update_authorization.py').write_text(auth)
            files=self.files();files['skill/scripts/update_authorization.py']=auth.encode()
            files['skill/scripts/lean_task_version.py']=('VERSION = "'+NEXT+'"\n').encode()
            (repo/'update-bundle/lean-task-update.zip').write_bytes(bundle(NEXT,files))
            def git(*args):
                subprocess.run(['git',*args],cwd=repo,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            git('init','-b','main');git('add','.');git('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-m','release')
            def cli(*args):
                r=raw_cli(*args)
                self.assertEqual(r.returncode,0,r.stderr);return json.loads(r.stdout)
            self.assertTrue(cli('status')['owner_authorized'])
            cli('source',str(repo),'main')
            self.assertTrue(cli('check')['newer'])
            self.assertEqual(cli('install')['version'],NEXT)
            self.assertEqual(cli('status')['installed'],NEXT)
            self.assertFalse(cli('install')['newer'])
            self.assertEqual(cli('rollback')['status'],'rolled_back')
            self.assertEqual(cli('status')['installed'],CURRENT)
            self.assertEqual((home/'.lean-task/guide-fa.html').read_text(),'original guide')
