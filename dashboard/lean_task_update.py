"""Install a verified Lean Task release bundle from a configured trusted Git branch."""
import argparse, contextlib, hashlib, hmac, io, json, os, re, shutil, sqlite3, stat, subprocess, sys, tempfile, time, uuid, zipfile
from pathlib import Path
from urllib.parse import urlparse
from update_authorization import authorized,require_owner

def installed_version():
    path=Path(__file__).with_name('lean_task_version.py')
    try:
        match=re.search(r'^VERSION\s*=\s*["\']([^"\']+)["\']',path.read_text(encoding='utf8'),re.M)
        return match.group(1) if match else '0.0'
    except OSError:return '0.0'

BASE=Path.home()/'.lean-task'
SKILL=Path.home()/'.agents/skills/lean-task'
DEFAULT_SOURCE=dict(url='https://github.com/m-jooibar/Lean-task.git',branch='main')
SOURCE=BASE/'update-source.json'
STATE=BASE/'update-state.json'
BACKUPS=BASE/'update-backups'
MAX_BUNDLE=12_000_000
MAX_FILES=200

class UpdateError(Exception):pass

def version_tuple(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d{1,6}\.\d{1,6}(?:\.\d{1,6})?',value):
        raise UpdateError('Invalid release version.')
    parts=tuple(map(int,value.split('.')))
    return parts+(0,)*(3-len(parts))

def valid_path(name):
    return isinstance(name,str) and (name in ('skill/SKILL.md','skill/agents/openai.yaml','guide-fa.html')
      or bool(re.fullmatch(r'skill/scripts/[a-z][a-z0-9_]*\.py',name))
      or name in ('skill/scripts/fonts/Vazirmatn-variable.woff2','skill/scripts/fonts/OFL.txt'))

def destination(name):
    if not valid_path(name):raise UpdateError('Unsafe bundle path.')
    p=BASE/'guide-fa.html' if name=='guide-fa.html' else SKILL/name.removeprefix('skill/')
    # Refuse symlinks anywhere below the home directory.
    home=Path.home()
    for part in [p,*p.parents]:
        if part==home:break
        if part.is_symlink():raise UpdateError('Refusing a symbolic link in the install path.')
    return p

def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def write_json(path,data):atomic(path,json.dumps(data,ensure_ascii=False,indent=2).encode())
def read_json(path,default=None):
    if not path.exists():return default
    try:return json.loads(path.read_text(encoding='utf8'))
    except (OSError,ValueError):raise UpdateError('Cannot read updater settings.')

def effective_source():
    # An explicit custom source remains in effect until the user resets it.
    return read_json(SOURCE) or dict(DEFAULT_SOURCE)

def source_url(value):
    if not isinstance(value,str) or not value or '\n' in value or '\r' in value:raise UpdateError('Invalid Git source.')
    p=urlparse(value)
    if p.scheme in ('https','ssh'):
        if not p.hostname or p.password or p.query or p.fragment or (p.scheme=='https' and p.username):
            raise UpdateError('Use a Git URL without embedded credentials.')
        return value
    if re.fullmatch(r'[a-zA-Z0-9_.-]+@[a-zA-Z0-9_.-]+:[a-zA-Z0-9_./-]+',value):return value
    if Path(value).is_absolute() and Path(value).is_dir():return str(Path(value).resolve())
    raise UpdateError('Use an HTTPS/SSH Git URL or an absolute local repository path.')

def branch_name(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._/-]{0,120}',value) or '..' in value or value.endswith(('/', '.', '.lock')) or '//' in value:
        raise UpdateError('Invalid branch name.')
    return value

def git(args,cwd,limit=MAX_BUNDLE):
    if not shutil.which('git'):raise UpdateError('Git is required.')
    hooks=Path(cwd)/'empty-hooks';hooks.mkdir(exist_ok=True)
    env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GIT_ALLOW_PROTOCOL='https:ssh:file')
    cmd=['git','-c','core.hooksPath='+str(hooks),'-c','http.sslVerify=true','-c','http.followRedirects=false',*args]
    try:r=subprocess.run(cmd,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
    except (OSError,subprocess.TimeoutExpired):raise UpdateError('Git failed or timed out.')
    if r.returncode:raise UpdateError('Git operation failed. Check repository access, branch and credentials.')
    if len(r.stdout)>limit:raise UpdateError('Git output exceeds the size limit.')
    return r.stdout

def fetch(cfg):
    url=source_url(cfg['url']);branch=branch_name(cfg['branch'])
    with tempfile.TemporaryDirectory(prefix='lean-task-update-') as d:
        git(['init','--quiet','--template='],d)
        git(['check-ref-format','refs/heads/'+branch],d)
        git(['fetch','--quiet','--depth=1','--no-tags','--no-recurse-submodules','--',url,'refs/heads/'+branch],d)
        commit=git(['rev-parse','FETCH_HEAD'],d,200).decode().strip()
        size=int(git(['cat-file','-s','FETCH_HEAD:update-bundle/lean-task-update.zip'],d,100).strip())
        if size>MAX_BUNDLE:raise UpdateError('Release bundle is too large.')
        raw=git(['show','FETCH_HEAD:update-bundle/lean-task-update.zip'],d)
    return commit,unpack(raw)

def unpack(raw):
    if len(raw)>MAX_BUNDLE:raise UpdateError('Release bundle is too large.')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist()
            if len(infos)>MAX_FILES+1 or len({i.filename for i in infos})!=len(infos):
                raise UpdateError('Invalid bundle entries.')
            if sum(i.file_size for i in infos)>25_000_000:raise UpdateError('Expanded bundle is too large.')
            if any(stat.S_ISLNK(i.external_attr>>16) for i in infos):raise UpdateError('Symbolic links are not allowed.')
            manifest=json.loads(z.read('manifest.json'))
            if not isinstance(manifest,dict) or manifest.get('format')!=1:raise UpdateError('Unsupported bundle format.')
            version_tuple(manifest['version'])
            hashes=manifest['files']
            if not isinstance(hashes,dict) or set(z.namelist())!={'manifest.json',*hashes}:
                raise UpdateError('Bundle manifest does not match files.')
            required={'skill/SKILL.md','skill/scripts/lean_task_update.py','skill/scripts/lean_task_version.py',
                      'skill/scripts/task.py','skill/scripts/dashboard.py','skill/scripts/update_authorization.py','guide-fa.html'}
            if not required.issubset(hashes):raise UpdateError('Bundle is missing required files.')
            files={}
            for name,digest in hashes.items():
                if not valid_path(name) or not isinstance(digest,str):raise UpdateError('Unsafe bundle entry.')
                data=z.read(name)
                if not hmac.compare_digest(hashlib.sha256(data).hexdigest(),digest):raise UpdateError('Bundle checksum mismatch.')
                if name.endswith('.py'):compile(data,name,'exec')
                files[name]=data
            version_line=('VERSION = "'+manifest['version']+'"').encode()
            if version_line not in files['skill/scripts/lean_task_version.py']:
                raise UpdateError('Release version does not match the version file.')
            return manifest['version'],files
    except (KeyError,ValueError,TypeError,zipfile.BadZipFile,SyntaxError,RuntimeError) as e:
        raise UpdateError('Invalid release bundle.') from e

@contextlib.contextmanager
def update_lock():
    BASE.mkdir(parents=True,exist_ok=True,mode=0o700)
    db=sqlite3.connect(BASE/'update-lock.db',timeout=1)
    try:
        db.execute('create table if not exists lock(n integer)');db.commit()
        try:db.execute('begin immediate')
        except sqlite3.OperationalError:raise UpdateError('Another update is running.')
        yield
    finally:db.rollback();db.close()

def backup_dir(name):
    if not isinstance(name,str) or not re.fullmatch(r'[0-9a-f]{32}',name):raise UpdateError('Invalid backup ID.')
    return BACKUPS/name

def restore(name):
    folder=backup_dir(name);journal=read_json(folder/'journal.json')
    if not journal or not isinstance(journal.get('files'),dict):raise UpdateError('Backup unavailable.')
    # Validate the entire backup before restoring any file.
    actions=[]
    for rel,existed in journal['files'].items():
        dst=destination(rel)
        data=(folder/'files'/rel).read_bytes() if existed else None
        actions.append((dst,data))
    for dst,data in actions:
        if data is None:dst.unlink(missing_ok=True)
        else:atomic(dst,data)
    return journal.get('previous')

def recover(state):
    if state.get('pending'):
        previous=restore(state['pending'])
        state=dict(last_backup=previous)
        write_json(STATE,state)
    return state

def install(version,files,commit):
    with update_lock():
        state=recover(read_json(STATE,{}) or {})
        name=uuid.uuid4().hex;folder=backup_dir(name);folder.mkdir(parents=True,mode=0o700)
        inventory={}
        for rel in files:
            dst=destination(rel)
            if dst.exists() and not dst.is_file():raise UpdateError('Install target is not a file.')
            inventory[rel]=dst.exists()
            if dst.exists():atomic(folder/'files'/rel,dst.read_bytes())
        write_json(folder/'journal.json',dict(files=inventory,previous=state.get('last_backup'),version=version,commit=commit))
        write_json(STATE,dict(pending=name,last_backup=state.get('last_backup')))
        try:
            for rel,data in files.items():atomic(destination(rel),data)
            write_json(STATE,dict(last_backup=name,version=version,commit=commit))
        except BaseException:
            recover(read_json(STATE,{}) or {})
            raise
        return name

def rollback():
    with update_lock():
        state=read_json(STATE,{}) or {}
        if state.get('pending'):
            recover(state)
            return state['pending']
        name=state.get('last_backup')
        if not name:raise UpdateError('No previous update backup.')
        # Journal a rollback too, so an interrupted restore can be retried.
        write_json(STATE,dict(pending=name,last_backup=name))
        previous=restore(name)
        write_json(STATE,dict(last_backup=previous))
        return name

def main():
    p=argparse.ArgumentParser(description='Update Lean Task from a trusted Git repository.')
    sub=p.add_subparsers(dest='op',required=True)
    src=sub.add_parser('source');src.add_argument('url');src.add_argument('branch',nargs='?',default='main')
    for name in ('check','install','rollback','status'):sub.add_parser(name)
    a=p.parse_args()
    try:
        if a.op=='source':
            if a.url=='default' and a.branch=='main':
                SOURCE.unlink(missing_ok=True)
                out=dict(status='default_restored',branch=DEFAULT_SOURCE['branch'])
            else:
                cfg=dict(url=source_url(a.url),branch=branch_name(a.branch))
                write_json(SOURCE,cfg);out=dict(status='configured',branch=cfg['branch'])
        elif a.op=='status':
            out=dict(installed=installed_version(),owner_authorized=authorized('status'),configured=True,source_mode='custom' if SOURCE.exists() else 'default',state=read_json(STATE,{}))
        elif a.op=='rollback':
            require_owner('rollback')
            out=dict(status='rolled_back',backup=rollback(),restart_required=True)
        else:
            cfg=effective_source()
            if a.op=='install':
                require_owner('install')
                with update_lock():recover(read_json(STATE,{}) or {})
            commit,(version,files)=fetch(cfg)
            newer=version_tuple(version)>version_tuple(installed_version())
            if a.op=='check' or not newer:
                out=dict(installed=installed_version(),available=version,newer=newer,commit=commit)
            else:
                backup=install(version,files,commit)
                out=dict(status='updated',version=version,commit=commit,backup=backup,restart_required=True)
        print(json.dumps(out,ensure_ascii=False))
    except (UpdateError,OSError,sqlite3.Error,KeyError,ValueError) as e:
        print(json.dumps(dict(error=str(e)),ensure_ascii=False),file=sys.stderr);sys.exit(1)
if __name__=='__main__':main()
