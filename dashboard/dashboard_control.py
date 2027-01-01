"""Start or reuse the local dashboard without running an additional agent."""
import argparse,json,os,subprocess,sys,time,urllib.request,webbrowser
from pathlib import Path

PORT=18763
URL=f'http://127.0.0.1:{PORT}/'
def settings():
    return Path.home()/'.lean-task'/'dashboard-settings.json'
def automatic():
    try:return json.loads(settings().read_text()).get('auto_open',True) is True
    except (OSError,ValueError):return True
def healthy():
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(URL+'health',timeout=1) as r:
            data=json.load(r)
            return data.get('service')=='lean-task-dashboard' and data.get('version')==2
    except (OSError,ValueError):return False
def ensure():
    if healthy():return 'reused'
    opts={'stdin':subprocess.DEVNULL,'stdout':subprocess.DEVNULL,'stderr':subprocess.DEVNULL,'close_fds':True}
    if os.name=='nt':opts['creationflags']=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP
    else:opts['start_new_session']=True
    proc=subprocess.Popen([sys.executable,str(Path(__file__).with_name('dashboard.py')),
                           '--no-browser','--port',str(PORT)],**opts)
    for _ in range(80):
        if healthy():return 'started'
        if proc.poll() is not None:break
        time.sleep(.1)
    if healthy():return 'reused'
    raise RuntimeError('Dashboard could not start. Check port 18763 and run dashboard.py manually.')
def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['ensure','open','auto-on','auto-off','status'])
    p.add_argument('--browser',action='store_true')
    a=p.parse_args()
    if a.action in ('auto-on','auto-off'):
        path=settings();path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        path.write_text(json.dumps({'auto_open':a.action=='auto-on'}))
        print(json.dumps(dict(auto_open=automatic())));return
    if a.action=='status':
        print(json.dumps(dict(running=healthy(),auto_open=automatic(),url=URL)));return
    if a.action=='ensure' and not automatic():
        print(json.dumps(dict(status='disabled')));return
    try:status=ensure()
    except (OSError,RuntimeError) as e:print(str(e),file=sys.stderr);sys.exit(1)
    if a.browser:webbrowser.open(URL+'#commands')
    print(json.dumps(dict(status=status,url=URL+'#commands')))
if __name__=='__main__':main()
