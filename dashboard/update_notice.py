"""Low-frequency, non-installing Lean Task update notifications for Codex hooks."""
import argparse,hashlib,json,os,sqlite3,subprocess,sys,time,urllib.request
from pathlib import Path
import lean_task_update as updater

DB=Path.home()/'.lean-task'/'update-notices.db'
DAY=86400
RETRY=3600
REMIND=7*DAY
VERSION_URL='https://raw.githubusercontent.com/m-jooibar/Lean-task/main/update-bundle/version.json'

def fingerprint(cfg):
    return hashlib.sha256(json.dumps(cfg,sort_keys=True).encode()).hexdigest()

def connect():
    DB.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    db=sqlite3.connect(DB,timeout=.2)
    db.execute('create table if not exists state(key text primary key,value text not null)')
    return db

def get(db,key,default=None):
    r=db.execute('select value from state where key=?',(key,)).fetchone()
    return json.loads(r[0]) if r else default

def put(db,key,value):
    db.execute('insert or replace into state values(?,?)',(key,json.dumps(value)))

def launch():
    opts=dict(stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)
    if os.name=='nt':opts['creationflags']=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP
    else:opts['start_new_session']=True
    subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'worker'],**opts)

def poll():
    """Return a short notice at most once per version per week. Never wait for network."""
    try:
        cfg=updater.effective_source();fp=fingerprint(cfg);now=time.time();start=False;notice=None
        with connect() as db:
            db.execute('begin immediate')
            if not get(db,'enabled',True):return None
            state=get(db,'check',{})
            if state.get('source')!=fp:state={}
            available=state.get('available')
            installed=updater.installed_version()
            if available and updater.version_tuple(available)>updater.version_tuple(installed):
                notified=get(db,'notified',{})
                if notified.get('version')!=available or now-notified.get('at',0)>=REMIND:
                    notice=available
                    put(db,'notified',dict(version=available,at=now))
            interval=DAY if state.get('ok') else RETRY
            if now-state.get('attempt',0)>=interval or now<state.get('attempt',0):
                state.update(source=fp,attempt=now,ok=False)
                put(db,'check',state);start=True
        if start:
            try:launch()
            except OSError:pass
        return notice
    except (OSError,ValueError,sqlite3.Error,updater.UpdateError):return None

def remote_version(cfg):
    if cfg==updater.DEFAULT_SOURCE:
        req=urllib.request.Request(VERSION_URL,headers={'User-Agent':'Lean-Task-Update-Notice/1'})
        with urllib.request.urlopen(req,timeout=6) as r:
            raw=r.read(4097)
        if len(raw)>4096:raise ValueError('Invalid version metadata.')
        return json.loads(raw)['version']
    _,(version,_)=updater.fetch(cfg)
    return version

def worker():
    try:
        cfg=updater.effective_source();fp=fingerprint(cfg)
        try:
            version=remote_version(cfg);updater.version_tuple(version);ok=True
        except (OSError,ValueError,KeyError,TypeError,updater.UpdateError,subprocess.SubprocessError):
            version=None;ok=False
        with connect() as db:
            db.execute('begin immediate')
            state=get(db,'check',{})
            if state.get('source')!=fp:return
            state.update(ok=ok)
            if ok:state['available']=version
            put(db,'check',state)
    except (OSError,ValueError,sqlite3.Error,updater.UpdateError):pass

def setting(enabled=None):
    with connect() as db:
        if enabled is not None:put(db,'enabled',enabled)
        return dict(enabled=get(db,'enabled',True),check=get(db,'check',{}).get('ok'))

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['worker','on','off','status']);a=p.parse_args()
    if a.action=='worker':worker();return
    print(json.dumps(setting(None if a.action=='status' else a.action=='on')))
if __name__=='__main__':main()
