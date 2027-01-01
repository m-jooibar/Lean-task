"""Verify the published release and create/push its immutable version tag."""
import argparse,hashlib,json,re,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def git(*args,optional=False):
    r=subprocess.run(['git',*args],cwd=ROOT,capture_output=True,text=True)
    if r.returncode and not optional:raise RuntimeError('Git command failed: '+args[0])
    return r.stdout.strip() if r.returncode==0 else ''

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--push',action='store_true',help='Create and push the annotated tag')
    a=p.parse_args()
    try:
        if git('status','--porcelain'):raise RuntimeError('Commit all release changes first.')
        if git('branch','--show-current')!='main':raise RuntimeError('Release from main.')
        version=re.search(r'^VERSION = "(\d+\.\d+(?:\.\d+)?)"$',
            (ROOT/'dashboard/lean_task_version.py').read_text(),re.M).group(1)
        meta=json.loads((ROOT/'update-bundle/version.json').read_text())
        raw=(ROOT/'update-bundle/lean-task-update.zip').read_bytes()
        if meta.get('version')!=version or meta.get('sha256')!=hashlib.sha256(raw).hexdigest():
            raise RuntimeError('Release version or bundle checksum mismatch.')
        import io
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if json.loads(z.read('manifest.json')).get('version')!=version:
                raise RuntimeError('Bundle version mismatch.')
        head=git('rev-parse','HEAD')
        remote_main=git('ls-remote','origin','refs/heads/main').split()
        if not remote_main or remote_main[0]!=head:
            raise RuntimeError('Push main to origin before tagging.')
        tag='v'+version;ref='refs/tags/'+tag
        local=git('rev-parse','-q','--verify',ref+'^{commit}',optional=True)
        remote={}
        for line in git('ls-remote','--tags','origin',ref,ref+'^{}').splitlines():
            sha,name=line.split();remote[name]=sha
        remote_commit=remote.get(ref+'^{}',remote.get(ref))
        if local and local!=head:raise RuntimeError('Local tag already points to another commit.')
        if remote_commit and remote_commit!=head:raise RuntimeError('Remote tag already points to another commit.')
        if remote_commit:
            print(tag+' is already published at HEAD.');return
        if not a.push:
            print('Ready to publish '+tag+' at '+head[:12]+'. Run with --push.');return
        if not local:git('tag','-a',tag,'-m','Lean Task '+version)
        git('push','origin',ref)
        print('Published '+tag+' at '+head[:12]+'.')
    except (OSError,ValueError,AttributeError,KeyError,RuntimeError,zipfile.BadZipFile) as e:
        print(str(e),file=sys.stderr);sys.exit(1)
if __name__=='__main__':main()
