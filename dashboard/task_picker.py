"""Persistent local project/task picker for Codex. No external requests."""
import argparse, hashlib, hmac, json, os, re, secrets, sqlite3, subprocess, sys, threading, time
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from picker_ui import PICKER_HTML

HOME=Path.home()/'.lean-task'
KEY=re.compile(r'^[a-f0-9]{64}$')
SESSION=re.compile(r'^[a-f0-9]{48}$')
TASK_ID=re.compile(r'^[\w-]{1,80}$')

def project_key(root):
    return hashlib.sha256(str(root).encode()).hexdigest()

def current_root(path):
    root=Path(path or '.').resolve(strict=True)
    if not root.is_dir():raise ValueError('Project root must be a directory.')
    if not path:root=next((p for p in (root,*root.parents) if (p/'.git').exists()),root)
    return root

def session_path(key):
    if not SESSION.fullmatch(key):raise ValueError('Invalid session.')
    return HOME/'picker-sessions'/(key+'.json')

def read_session(key):
    return json.loads(session_path(key).read_text(encoding='utf8'))

def write_session(key,data):
    path=session_path(key);path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    import tempfile
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def connect(key):
    if not KEY.fullmatch(key):raise ValueError('Invalid project.')
    path=HOME/(key+'.db')
    if not path.is_file():raise ValueError('Project database unavailable.')
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    return db

@lru_cache(maxsize=16)
def sibling_roots(root):
    # Match the stored path hash; names alone are never used to infer a project.
    found={}
    try:
        for child in Path(root).parent.iterdir():
            try:
                if child.is_dir():
                    resolved=child.resolve(strict=True)
                    found[project_key(resolved)]=str(resolved)
            except (OSError,RuntimeError):continue
    except OSError:pass
    return found

def project_info(key,session):
    with connect(key) as db:
        meta=dict(db.execute("select key,value from metadata where key in ('project','project_root')"))
        count=db.execute('select count(*) from tasks').fetchone()[0]
    root=meta.get('project_root')
    if key==session['current_project']:root=session['current_root']
    if not root:root=sibling_roots(session['current_root']).get(key)
    if root:
        try:
            p=Path(root).resolve(strict=True)
            root=str(p) if p.is_dir() and project_key(p)==key else None
        except OSError:root=None
    return dict(key=key,name=meta.get('project') or key[:12],count=count,root=root)

def projects(session):
    result=[]
    for path in HOME.glob('*.db'):
        if not KEY.fullmatch(path.stem):continue
        try:result.append(project_info(path.stem,session))
        except (OSError,ValueError,sqlite3.Error):continue
    return sorted(result,key=lambda p:(p['key']!=session['current_project'],p['name'].casefold()))

def tasks(key,count):
    with connect(key) as db:
        return [dict(r) for r in db.execute(
          'select id,goal,status,updated from tasks order by updated desc,rowid desc limit ?',(count,))]

def task_record(key,ident):
    if not TASK_ID.fullmatch(ident):raise ValueError('Invalid task ID.')
    with connect(key) as db:
        row=db.execute('select * from tasks where id=?',(ident,)).fetchone()
    if not row:raise ValueError('Task not found in project.')
    return dict(row)

def start(count,root):
    if not 1<=count<=2147483647:raise ValueError('Count must be positive.')
    root=current_root(root);key=secrets.token_hex(24)
    session=dict(created=time.time(),count=count,current_root=str(root),current_project=project_key(root),selection=None)
    write_session(key,session)
    opts=dict(stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)
    if os.name=='nt':opts['creationflags']=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP
    else:opts['start_new_session']=True
    proc=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'serve',key],**opts)
    for _ in range(80):
        time.sleep(.1)
        session=read_session(key)
        if session.get('port'):return dict(session=key,url=f"http://127.0.0.1:{session['port']}/?key={key}")
        if proc.poll() is not None:break
    raise RuntimeError('Could not start the local picker.')

def result(key):
    s=read_session(key)
    if not s.get('selection'):return dict(status='waiting',session=key)
    sel=s['selection']
    return dict(status='selected',session=key,project=project_info(sel['project'],s),
                task=task_record(sel['project'],sel['id']))

def serve(key):
    session=read_session(key);lock=threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def reply(self,status,value,typ='application/json'):
            body=(json.dumps(value,ensure_ascii=False) if typ=='application/json' else value).encode()
            self.send_response(status)
            self.send_header('Content-Type',typ+'; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
            self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def host_ok(self):
            return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
        def authorized(self):
            return self.host_ok() and hmac.compare_digest(self.headers.get('X-Picker-Key',''),key)
        def do_GET(self):
            u=urlparse(self.path);q=parse_qs(u.query)
            if u.path=='/font.woff2' and self.host_ok():
                font=Path(__file__).parent/'fonts'/'Vazirmatn-variable.woff2'
                if not font.is_file():self.send_error(404);return
                body=font.read_bytes();self.send_response(200);self.send_header('Content-Type','font/woff2')
                self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
            if u.path=='/' and self.host_ok() and hmac.compare_digest(q.get('key',[''])[0],key):
                self.reply(200,PICKER_HTML.replace('__PICKER_KEY__',key),'text/html');return
            if not self.authorized():self.reply(403,dict(error='Access denied.'));return
            try:
                if u.path=='/api/projects':data=dict(projects=projects(session),current=session['current_project'])
                elif u.path=='/api/tasks':
                    # Page large requests locally to keep the browser responsive.
                    project=q.get('project',[''])[0];offset=int(q.get('offset',['0'])[0])
                    if offset<0 or offset>=session['count']:raise ValueError('Invalid offset.')
                    limit=min(100,session['count']-offset)
                    with connect(project) as db:
                        rows=[dict(r) for r in db.execute('select id,goal,status,updated from tasks order by updated desc,rowid desc limit ? offset ?',
                            (limit+1,offset))]
                    data=dict(items=rows[:limit],next_offset=offset+limit if len(rows)>limit and offset+limit<session['count'] else None)
                elif u.path=='/api/task':data=task_record(q.get('project',[''])[0],q.get('id',[''])[0])
                elif u.path=='/api/selection':data=result(key)
                else:self.reply(404,dict(error='Not found.'));return
                self.reply(200,data)
            except (ValueError,OSError,sqlite3.Error,KeyError):self.reply(400,dict(error='Unable to read project or task.'))
        def do_POST(self):
            if not self.authorized() or self.headers.get('Origin')!=f'http://127.0.0.1:{self.server.server_port}' or self.path!='/api/select':
                self.reply(403,dict(error='Access denied.'));return
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=1024:raise ValueError()
                data=json.loads(self.rfile.read(length));project=data['project'];ident=data['id']
                with lock:
                    s=read_session(key)
                    if s.get('selection'):self.reply(409,dict(error='A task was already selected.'));return
                    project_info(project,s);task_record(project,ident)
                    s['selection']=dict(project=project,id=ident);write_session(key,s)
                self.reply(200,result(key))
            except (ValueError,OSError,sqlite3.Error,KeyError,TypeError):self.reply(400,dict(error='Unable to select task.'))
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        session['port']=server.server_port;write_session(key,session)
        server.timeout=1
        while time.time()<session['created']+3600:server.handle_request()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root')
    sub=p.add_subparsers(dest='op',required=True)
    st=sub.add_parser('start');st.add_argument('count',type=int,nargs='?',default=8)
    for op in ('serve','result','wait'):
        q=sub.add_parser(op);q.add_argument('session')
        if op=='wait':q.add_argument('--seconds',type=int,default=120)
    a=p.parse_args()
    try:
        if a.op=='start':out=start(a.count,a.root)
        elif a.op=='serve':serve(a.session);return
        elif a.op=='result':out=result(a.session)
        else:
            if not 1<=a.seconds<=600:raise ValueError('Wait must be 1–600 seconds.')
            deadline=time.monotonic()+a.seconds
            while True:
                out=result(a.session)
                if out['status']=='selected' or time.monotonic()>=deadline:break
                time.sleep(.5)
        print(json.dumps(out,ensure_ascii=False))
    except (ValueError,OSError,sqlite3.Error,RuntimeError) as e:
        print(str(e),file=sys.stderr);sys.exit(1)
if __name__=='__main__':main()
