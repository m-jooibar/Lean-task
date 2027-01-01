"""Local provider configuration and explicitly approved, text-only API requests."""
import argparse, hashlib, ipaddress, json, os, re, socket, sys, math, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import urlparse

PRESETS = {
    'deepseek': ('DeepSeek','https://api.deepseek.com','chat','https://api-docs.deepseek.com/'),
    'qwen': ('Qwen / Model Studio','','chat','https://help.aliyun.com/en/model-studio/compatibility-of-openai-with-dashscope'),
    'kimi': ('Kimi / Moonshot','https://api.moonshot.ai/v1','chat','https://platform.kimi.ai/docs/get-your-api-key'),
    'glm': ('GLM / Z.ai','https://api.z.ai/api/paas/v4','chat','https://docs.z.ai/devpack/latest-model'),
    'claude': ('Claude','https://api.anthropic.com/v1','messages','https://platform.claude.com/docs/en/api/overview'),
    'gemini': ('Gemini','https://generativelanguage.googleapis.com/v1beta/openai','chat','https://ai.google.dev/gemini-api/docs/openai'),
    'mistral': ('Mistral','https://api.mistral.ai/openai/v1','chat','https://docs.mistral.ai/inference/conversations/chat-completion'),
    'openai': ('OpenAI API','https://api.openai.com/v1','chat','https://platform.openai.com/overview'),
    'openrouter': ('OpenRouter','https://openrouter.ai/api/v1','chat','https://openrouter.ai/docs/api/reference/overview'),
    'custom': ('Custom API','','chat',''),
}
ID=re.compile(r'^[a-z0-9_-]{1,48}$')
ENV=re.compile(r'^[A-Z][A-Z0-9_]{0,100}$')
class Error(Exception): pass

def store_path():
    return Path(os.environ.get('LEAN_TASK_HOME') or Path.home()/'.lean-task')/'providers.json'

def read_store():
    path=store_path()
    if not path.exists():return {}
    try:return json.loads(path.read_text(encoding='utf8'))
    except (OSError,ValueError):raise Error('Cannot read provider settings.')

def write_store(data):
    path=store_path();path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    import tempfile
    fd,name=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False)
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)

def validate_url(url):
    p=urlparse(url)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.query or p.fragment:
        raise Error('Use an HTTPS base URL without credentials, query or fragment.')
    return url.rstrip('/')

def configure(data):
    key=data.get('id','')
    if not ID.fullmatch(key) or key not in PRESETS:raise Error('Unknown provider ID.')
    name,base,kind,docs=PRESETS[key]
    url=validate_url(data.get('base',base))
    # Presets with fixed endpoints cannot be redirected to another host.
    if base and url!=base:raise Error('Use Custom API for a different endpoint.')
    if key=='qwen' and not (urlparse(url).hostname or '').endswith('.maas.aliyuncs.com'):
        raise Error('Use the regional Model Studio endpoint.')
    kind=data.get('kind',kind)
    if kind not in ('chat','messages'):raise Error('Unsupported API type.')
    if key!='custom' and kind!=PRESETS[key][2]:raise Error('API type is fixed for this preset.')
    env=data.get('env','')
    if env and not ENV.fullmatch(env):raise Error('Invalid environment variable name.')
    model=data.get('model','')
    if model and not re.fullmatch(r'[a-zA-Z0-9._:/-]{1,150}',model):raise Error('Invalid model ID.')
    projects=data.get('projects',[])
    if not isinstance(projects,list) or not all(isinstance(p,str) and Path(p).is_absolute() for p in projects):
        raise Error('Use absolute project paths.')
    price=data.get('pricing') or {}
    pricing={}
    if price:
        currency=price.get('currency','')
        if not re.fullmatch('[A-Z]{3}',currency):raise Error('Invalid currency.')
        pricing['currency']=currency
        for field in ('input','output'):
            try:value=float(price[field])
            except (ValueError,TypeError,KeyError):raise Error('Invalid price.')
            if not math.isfinite(value) or value<0:raise Error('Invalid price.')
            pricing[field]=value
    return dict(id=key,name=name,base=url,kind=kind,env=env,model=model,pricing=pricing,
                projects=[str(Path(p).resolve()) for p in projects],enabled=bool(data.get('enabled',False)),
                fallback='ask')

def keyring_available():
    try:
        import keyring
        backend=keyring.get_keyring()
        module=type(backend).__module__
        return backend.priority>0 and module.startswith(('keyring.backends.macOS','keyring.backends.Windows','keyring.backends.SecretService','keyring.backends.kwallet','keyring.backends.libsecret'))
    except Exception:return False

def credential(cfg):
    key=os.environ.get(cfg.get('env',''),'') if cfg.get('env') else ''
    if key:return key
    if keyring_available():
        import keyring
        try:return keyring.get_password('lean-task-provider',cfg['id']) or ''
        except Exception:pass
    return ''

def store_key(provider,key):
    if provider not in PRESETS or not isinstance(key,str) or not key or len(key)>8192:raise Error('Invalid key.')
    if not keyring_available():raise Error('OS keyring unavailable. Configure an environment variable instead.')
    import keyring
    try:keyring.set_password('lean-task-provider',provider,key)
    except Exception:raise Error('Unable to save key in OS keyring.')

def public_list():
    saved=read_store()
    return [dict(id=k,name=v[0],base=v[1],kind=v[2],docs=v[3],
                 config=saved.get(k),has_key=bool(credential(saved[k])) if k in saved else False)
            for k,v in PRESETS.items()],keyring_available()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise Error('Redirect refused.')

def request(cfg,path,body=None):
    base=validate_url(cfg['base'])
    try:
        addresses=socket.getaddrinfo(urlparse(base).hostname,443,type=socket.SOCK_STREAM)
        if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
            raise Error('Private network endpoints are blocked.')
    except socket.gaierror:raise Error('Provider DNS lookup failed.')
    key=credential(cfg)
    if not key:raise Error('API credential is unavailable.')
    headers={'Content-Type':'application/json','Accept':'application/json'}
    if cfg['kind']=='messages':headers.update({'x-api-key':key,'anthropic-version':'2023-06-01'})
    else:headers['Authorization']='Bearer '+key
    req=urllib.request.Request(base+path,headers=headers,
         data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=45) as response:
            raw=response.read(4_000_001)
            if len(raw)>4_000_000:raise Error('Response too large.')
            return json.loads(raw)
    except urllib.error.HTTPError as e:raise Error('Provider HTTP error '+str(e.code)+'.')
    except (urllib.error.URLError,TimeoutError,ValueError):raise Error('Provider connection failed.')

def models(provider):
    cfg=read_store().get(provider)
    if not cfg or not cfg['enabled']:raise Error('Configure and enable provider first.')
    data=request(cfg,'/models')
    return [x['id'] for x in data.get('data',[]) if isinstance(x,dict) and isinstance(x.get('id'),str)][:1000]

# Defense in depth. Patterns cannot detect every secret. Require preview and approval too.
PATTERNS=[
    re.compile(r'-----BEGIN [^-\n]*PRIVATE KEY-----.*?-----END [^-\n]*PRIVATE KEY-----',re.S),
    re.compile(r'\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9_]{15,}|AKIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]+)\b'),
    re.compile(r'(?im)(\b(?:password|passwd|secret|api[_-]?key|access[_-]?token|token|connection[_-]?string)\b\s*[:=]\s*)([^\s,;]+)'),
    re.compile(r'(?i)(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis)://[^\s]+'),
    re.compile(r'(?i)Bearer\s+[A-Za-z0-9._~+/-]{12,}'),
]
def sanitize(text):
    # Mask quoted multi-word values before the unquoted assignment rule.
    text=re.sub(r'''(?im)(\b(?:password|passwd|secret|api[_-]?key|access[_-]?token|token|connection[_-]?string)\b\s*[:=]\s*)(["'])(.*?)(\2)''',
                lambda m:m.group(1)+'[REDACTED]',text)
    if '-----BEGIN ' in text and 'PRIVATE KEY-----' in text and '-----END ' not in text:
        raise Error('Incomplete private key block. Sending blocked.')
    for i,p in enumerate(PATTERNS):
        text=p.sub((lambda m:m.group(1)+'[REDACTED]') if i==2 else '[REDACTED]',text)
    if len(text)>24000:raise Error('Payload too large. Select a smaller excerpt.')
    return text

def prepare(provider,root,text,model=None):
    cfg=read_store().get(provider)
    root=str(Path(root).resolve(strict=True))
    if not cfg or not cfg['enabled'] or root not in cfg['projects']:
        raise Error('Provider is not enabled for this project.')
    cfg=dict(cfg)
    if model:
        if not re.fullmatch(r'[a-zA-Z0-9._:/-]{1,150}',model):raise Error('Invalid model ID.')
        cfg['model']=model
    if not cfg['model']:raise Error('Select a default model first.')
    clean=sanitize(text)
    digest=hashlib.sha256(json.dumps([provider,root,cfg,clean],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return cfg,clean,digest

def send(provider,root,text,approval,model=None,task=None):
    if task and not re.fullmatch(r'[\w-]{1,80}',task):raise Error('Invalid task ID.')
    cfg,clean,digest=prepare(provider,root,text,model)
    if approval!=digest:raise Error('Preview and approve the exact sanitized payload first.')
    body=dict(model=cfg['model'],messages=[dict(role='user',content=clean)],max_tokens=2048)
    try:
        result=request(cfg,'/messages' if cfg['kind']=='messages' else '/chat/completions',body)
    except Error:
        usage_log(provider,cfg['model'],{},task,'error',None)
        raise
    if cfg['kind']=='messages':
        content='\n'.join(x.get('text','') for x in result.get('content',[]) if isinstance(x,dict) and x.get('type')=='text')
        usage=result.get('usage') or {}
        usage=dict(input=usage.get('input_tokens'),output=usage.get('output_tokens'))
    else:
        content=(result.get('choices') or [{}])[0].get('message',{}).get('content','')
        u=result.get('usage') or {}
        usage=dict(input=u.get('prompt_tokens'),output=u.get('completion_tokens'),total=u.get('total_tokens'),
                   cached=(u.get('prompt_tokens_details') or {}).get('cached_tokens'))
    pricing=cfg.get('pricing') or {}
    cost=None
    if pricing and isinstance(usage.get('input'),(int,float)) and isinstance(usage.get('output'),(int,float)):
        cost=dict(amount=(usage['input']*pricing['input']+usage['output']*pricing['output'])/1_000_000,
                  currency=pricing['currency'])
    usage_log(provider,cfg['model'],usage,task,'ok',cost)
    return dict(content=content,usage=usage)

def usage_log(provider,model,usage,task,status,cost):
    # Only metadata is recorded. No prompt, response, or credential.
    path=store_path().with_name('provider-usage.jsonl');path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    import datetime
    row=dict(at=datetime.datetime.now(datetime.timezone.utc).isoformat(),provider=provider,
             model=model,usage=usage,task=task,status=status,cost=cost)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
    with os.fdopen(fd,'a',encoding='utf8') as f:f.write(json.dumps(row)+'\n')

def usage_report():
    path=store_path().with_name('provider-usage.jsonl')
    if not path.exists():return []
    rows=[]
    for line in path.read_text(encoding='utf8').splitlines():
        try:rows.append(json.loads(line))
        except ValueError:continue
    return rows[-1000:]

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='op',required=True)
    sub.add_parser('list')
    sub.add_parser('redact',help='Redact stdin locally before displaying tool output')
    m=sub.add_parser('models');m.add_argument('provider')
    for op in ('preview','send'):
        q=sub.add_parser(op);q.add_argument('provider');q.add_argument('--root',default='.')
        group=q.add_mutually_exclusive_group(required=True)
        group.add_argument('--file',type=Path)
        group.add_argument('--stdin',action='store_true')
        q.add_argument('--model')
        q.add_argument('--task')
        if op=='send':q.add_argument('--approve',required=True)
    a=p.parse_args()
    try:
        if a.op=='redact':
            print(sanitize(sys.stdin.read(24001)));return
        if a.op=='list':result=public_list()[0]
        elif a.op=='models':result=models(a.provider)
        else:
            root=Path(a.root).resolve(strict=True)
            if a.stdin:
                text=sys.stdin.read(24001)
            else:
                path=a.file.resolve(strict=True)
                if root not in path.parents or not path.is_file() or path.stat().st_size>24000:
                    raise Error('Select a small file within the project.')
                if path.name.startswith('.env') or path.suffix.lower() in ('.pem','.key','.p12','.pfx'):
                    raise Error('Sensitive file blocked.')
                text=path.read_text(encoding='utf8')
            if a.op=='preview':
                _,clean,digest=prepare(a.provider,root,text,a.model);result=dict(payload=clean,approval=digest)
            else:result=send(a.provider,root,text,a.approve,a.model,a.task)
        print(json.dumps(result,ensure_ascii=False))
    except (Error,OSError,UnicodeError) as e:
        print(str(e),file=sys.stderr);sys.exit(1)
if __name__=='__main__':main()
