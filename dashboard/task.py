"""Local checkpoint register and model policy. Python 3.9+."""
import argparse, os, sqlite3, json, hashlib, re, unicodedata
from pathlib import Path

def route(kind, effort):
    model, ceiling = {
        'work': ('gpt-6-luna',2),
        'technical': ('gpt-6.2-sol',1),
        'critical': ('gpt-6.3-astra',1)
    }[kind]
    return model, ('low','medium','high')[min(ceiling,effort)]

def parse_plan(commands):
    """Parse only command lines extracted from the user's current request."""
    models = {('6', 'luna'): 'gpt-6-luna', ('6.2', 'sol'): 'gpt-6.2-sol',
              ('6.3', 'astra'): 'gpt-6.3-astra'}
    if any(line.strip().casefold() == 'skip lean-task'
           for command in commands for line in command.splitlines()):
        return dict(routes=[], actions=['skip lean-task'])
    routes = []
    actions = []
    for line in '\n'.join(commands).splitlines():
        words = line.casefold().replace('٪', '%').split()
        if not words:
            continue
        original=line.split()
        if words[:3]==['show','last','tasks']:
            if len(words)>4 or (len(words)==4 and (not words[3].isdigit() or not 1<=int(words[3])<=2147483647)):
                raise ValueError('expected show last tasks [positive count]')
            actions.append('show last tasks'+(' '+str(int(words[3])) if len(words)==4 else ''))
            continue
        if words[:2]==['resume','task']:
            if len(words)!=3 or not re.fullmatch(r'[\w-]{1,80}',original[2]):
                raise ValueError('expected resume task ID')
            actions.append('resume task '+original[2])
            continue
        if words in (['open','dashboard'],['list','providers']):
            actions.append(' '.join(words));continue
        if len(words)==3 and words[:2]==['list','models']:
            if words[2] not in ('deepseek','qwen','kimi','glm','claude','gemini','mistral','openai','openrouter','custom'):
                raise ValueError('unknown provider')
            actions.append(' '.join(words));continue
        providers=('deepseek','qwen','kimi','glm','claude','gemini','mistral','openai','openrouter','custom')
        if len(words)>=2 and words[0]=='set' and words[1] in providers:
            provider=words[1]
            model=None;share=None
            if len(words)>=4 and words[2]=='model':
                model=original[3]
                if not re.fullmatch(r'[a-zA-Z0-9._:/-]{1,150}',model):raise ValueError('invalid provider model')
                rest=words[4:]
            else:rest=words[2:]
            if rest:
                if len(rest)!=1 or not re.fullmatch(r'\d{1,3}%',rest[0]) or not 1<=int(rest[0][:-1])<=100:
                    raise ValueError('invalid provider share')
                share=int(rest[0][:-1])
            routes.append(dict(model='provider:'+provider+(':'+model if model else ''),effort=None,target_percent=share))
            continue
        if words in (['set', 'goal'], ['code', 'review']):
            action = ' '.join(words)
            if action not in actions:
                actions.append(action)
            continue
        if len(words) == 3 and words[0] == 'set':
            words.append('low')
        if len(words) >= 4 and words[3] == 'medum':
            words[3] = 'medium'
        if len(words) not in (4, 5) or words[0] != 'set':
            raise ValueError('expected set VERSION MODEL EFFORT [PERCENT%], set goal or code review')
        model = models.get(tuple(words[1:3]))
        if not model or words[3] not in ('low', 'medium', 'high'):
            raise ValueError('expected 6 luna, 6.2 sol or 6.3 astra with low, medium or high')
        share = None
        if len(words) == 5:
            if not re.fullmatch(r'\d{1,3}%', words[4]) or not 1 <= int(words[4][:-1]) <= 100:
                raise ValueError('each share must be an integer from 1% to 100%')
            share = int(words[4][:-1])
        routes.append(dict(model=model, effort=words[3], target_percent=share))
    if not routes and not actions:
        raise ValueError('no commands supplied')
    if routes and all(r['target_percent'] is None for r in routes):
        routes = routes[:1]
        routes[0]['target_percent'] = 100
    elif any(r['target_percent'] is None for r in routes):
        raise ValueError('specify percentages on every model line or on none')
    elif routes and sum(r['target_percent'] for r in routes) != 100:
        raise ValueError('model percentages must sum to 100%')
    return dict(routes=routes, actions=actions)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root')
    sub=p.add_subparsers(dest='op',required=True)
    r=sub.add_parser('route')
    r.add_argument('kind',choices=['work','technical','critical'])
    r.add_argument('depth',type=int,choices=range(3),nargs='?',default=0)
    r.add_argument('--model',help='Explicit user model preference')
    r.add_argument('--effort',choices=['low','medium','high'])
    for op in ('plan', 'set'):
        cmd = sub.add_parser(op, help='validate chat commands' if op=='plan' else 'save task routing targets')
        if op == 'set':
            cmd.add_argument('id')
            cmd.add_argument('revision', type=int)
        cmd.add_argument('commands', nargs='+', help='one quoted command per line or argument')
    rec=sub.add_parser('record')
    rec.add_argument('id')
    rec.add_argument('model',help='Observed model ID, or unknown')
    rec.add_argument('note',help='Sanitized evidence or step summary')
    sub.add_parser('project')
    sub.add_parser('list')
    sub.add_parser('open').add_argument('page',type=int,nargs='?',default=1)
    recent=sub.add_parser('recent',help='Read most recently updated tasks in this project')
    recent.add_argument('count',type=int,nargs='?',default=8)
    recent.add_argument('--offset',type=int,default=0)
    sub.add_parser('new').add_argument('goal')
    for op in ('read','save'):
        s=sub.add_parser(op)
        s.add_argument('id')
    s.add_argument('revision',type=int)
    s.add_argument('status',choices=['active','pending','blocked','done'])
    for k in ('goal','evidence','next'):
        s.add_argument(k)
    a=p.parse_args()
    if a.op in ('plan', 'set'):
        try:
            plan = parse_plan(a.commands)
        except ValueError as exc:
            p.error(str(exc))
        if a.op == 'plan':
            print(json.dumps(plan))
            return
        if not plan['routes']:
            p.error('set requires at least one model command')
    if a.op=='route':
        if a.model:
            if not re.fullmatch(r'[a-zA-Z0-9._-]{1,80}',a.model):
                p.error('invalid model identifier')
            print(a.model,a.effort or ('low','medium','high')[a.depth])
        elif a.effort:
            p.error('--effort requires --model')
        else:
            print(*route(a.kind,a.depth))
        return
    root=Path(a.root or '.').resolve(strict=True)
    if not root.is_dir():
        p.error('root must be a directory')
    if not a.root:
        root=next((x for x in (root,*root.parents) if (x/'.git').exists()),root)
    if a.op=='project':
        print(root)
        return
    if a.op=='recent':
        if not 1<=a.count<=2147483647 or not 0<=a.offset<a.count:
            p.error('count must be positive and offset must be smaller than count')
        folder=Path.home()/'.lean-task'
        key=hashlib.sha256(str(root).encode()).hexdigest()
        path=folder/(key+'.db')
        items=[]
        limit=min(50,a.count-a.offset)
        if path.exists():
            with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as db:
                db.row_factory=sqlite3.Row
                items=[dict(r) for r in db.execute(
                    'select id,goal,status,updated from tasks order by updated desc,rowid desc limit ? offset ?',
                    (limit+1,a.offset))]
        more=len(items)>limit and a.offset+limit<a.count
        print(json.dumps(dict(project=root.name,items=items[:limit],next_offset=a.offset+limit if more else None),ensure_ascii=False))
        return
    os.umask(0o077)
    folder=Path.home()/'.lean-task'
    folder.mkdir(mode=0o700,exist_ok=True)
    key=hashlib.sha256(str(root).encode()).hexdigest()
    with sqlite3.connect(folder/(key+'.db')) as db:
        db.execute('pragma synchronous=FULL')
        db.execute('create table if not exists tasks(id text primary key,rev integer,status text,goal text,evidence text,step text,updated text)')
        db.execute('create table if not exists metadata(key text primary key,value text)')
        db.execute("insert or ignore into metadata values('project',?)",(root.name,))
        db.execute("insert or ignore into metadata values('project_root',?)",(str(root),))
        db.execute("""create table if not exists events(seq integer primary key autoincrement,
                    task_id text not null, at text not null, model text, note text not null)""")
        db.commit()
        if a.op=='record':
            if not db.execute('select 1 from tasks where id=?',(a.id,)).fetchone():
                p.error('task not found')
            if not re.fullmatch(r'[a-zA-Z0-9._-]{1,80}',a.model) or not 0<len(a.note.strip())<=1200:
                p.error('invalid model or note')
            db.execute("insert into events(task_id,at,model,note) values(?,strftime('%Y-%m-%d %H:%M:%f','now'),?,?)",
                       (a.id,None if a.model=='unknown' else a.model,a.note))
            print('recorded')
            return
        if a.op=='open':
            if a.page<1:
                p.error('invalid page')
            rows=db.execute("select id,status,substr(goal,1,80),updated from tasks where status!='done' order by updated desc,rowid desc limit 6 offset ?",((a.page-1)*5,)).fetchall()
            print(json.dumps(dict(items=rows[:5],more=len(rows)>5),ensure_ascii=False))
            return
        if a.op=='new':
            if not a.goal.strip() or len(a.goal)>300:
                p.error('invalid goal')
            db.execute('begin immediate')
            db.execute('create table if not exists counter(n integer primary key autoincrement)')
            while True:
                n=db.execute('insert into counter default values').lastrowid
                label=unicodedata.normalize('NFKC',root.name)
                label=re.sub(r'[^\w]+','-',label,flags=re.UNICODE).strip('-_')[:40] or 'project'
                ident=f'T-{label}-{n:05d}'
                if not db.execute('select 1 from tasks where id=?',(ident,)).fetchone():
                    break
            db.execute("insert into tasks values(?,1,'active',?,'-','verify scope',strftime('%Y-%m-%d %H:%M:%f','now'))",(ident,a.goal))
            db.commit()
            print(ident,'revision 1')
            return
        if a.op=='list':
            for row in db.execute('select id,status,substr(goal,1,80),updated from tasks order by updated desc limit 10'):
                print(json.dumps(row,ensure_ascii=False))
            return
        if not re.fullmatch(r'[\w-]{1,80}',a.id):
            p.error('invalid ID')
        if a.op in ('save', 'set'):
            db.execute('begin immediate')
        db.row_factory=sqlite3.Row
        old=db.execute('select * from tasks where id=?',(a.id,)).fetchone()
        if a.op=='read':
            result = dict(old) if old else None
            if result:
                stored = db.execute('select value from metadata where key=?', ('routing:'+a.id,)).fetchone()
                if stored:
                    result['routing_targets'] = json.loads(stored[0])
            print(json.dumps(result,ensure_ascii=False))
            return
        if not old:
            p.error('task not found')
        if a.revision!=(old['rev'] if old else 0):
            p.error('stale revision, read and reconcile')
        if a.op == 'set':
            db.execute('insert or replace into metadata values(?,?)',
                       ('routing:'+a.id, json.dumps(plan['routes'])))
            db.execute("update tasks set rev=rev+1,updated=strftime('%Y-%m-%d %H:%M:%f','now') where id=?", (a.id,))
            print('revision', a.revision+1)
            return
        for v,n in zip((a.goal,a.evidence,a.next),(300,1200,400)):
            if not 0<len(v.strip()) or len(v)>n:
                p.error('empty or oversized field')
        db.execute("insert or replace into tasks values(?,?,?,?,?,?,strftime('%Y-%m-%d %H:%M:%f','now'))",
                   (a.id,a.revision+1,a.status,a.goal,a.evidence,a.next))
        db.execute("insert into events(task_id,at,model,note) values(?,strftime('%Y-%m-%d %H:%M:%f','now'),NULL,?)",
                   (a.id,'['+a.status+'] '+a.evidence+' | Next: '+a.next))
    print('revision',a.revision+1)

if __name__=='__main__':
    main()
