"""Merge the user-level Codex hook without replacing other hooks."""
import json,os,shlex,subprocess,sys,tempfile
from pathlib import Path

def install(home):
    home=Path(home);home.mkdir(parents=True,exist_ok=True)
    path=home/'hooks.json'
    data=json.loads(path.read_text(encoding='utf8')) if path.exists() else {}
    if not isinstance(data,dict):raise ValueError('Invalid hooks configuration.')
    script=Path(__file__).with_name('dashboard_hook.py').resolve()
    args=[sys.executable,str(script)]
    command=subprocess.list2cmdline(args) if os.name=='nt' else shlex.join(args)
    hooks=data.setdefault('hooks',{}).setdefault('UserPromptSubmit',[])
    for group in hooks:
        for handler in group.get('hooks',[]):
            if handler.get('command')==command:return
    hooks.append({'hooks':[{'type':'command','command':command,'timeout':15}]})
    if path.exists():
        backup=path.with_name('hooks.json.lean-task.bak')
        if not backup.exists():backup.write_bytes(path.read_bytes())
    fd,tmp=tempfile.mkstemp(dir=home)
    try:
        with os.fdopen(fd,'w',encoding='utf8') as f:json.dump(data,f,indent=2,ensure_ascii=False)
        os.replace(tmp,path)
    finally:Path(tmp).unlink(missing_ok=True)
if __name__=='__main__':install(sys.argv[1])
