"""Build standalone installers and distribution from the local skill and dashboard."""
import base64, re, sys, textwrap, zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
skill=Path.home()/'.agents/skills/lean-task'
version=sys.argv[1]
assert re.fullmatch(r'\d+\.\d+',version)
release=root/'releases'
release.mkdir(exist_ok=True)
bundle=release/f'lean-task-v{version}.zip'
from release_payload import managed_files
entries={}
for name,data in managed_files().items():
    entries[('lean-task/'+name.removeprefix('skill/')) if name.startswith('skill/') else name]=data
entries['local-instructions.txt']=b'For each substantive user task use $lean-task from ~/.agents/skills/lean-task/SKILL.md. Keep all task tracking local. Use Luna as primary when supported. Honor explicit task model preferences. Skip casual chat.\n'
with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
    for name,data in entries.items():z.writestr(name,data)
    z.writestr('codex-lean','#!/bin/sh\nexec codex --enable omit_skill_descriptions --disable plugins --disable apps "$@"\n')
    for p in (root/'platforms').rglob('dashboard-*'):
        z.write(p,str(p.relative_to(root)))
encoded='\n'.join(textwrap.wrap(base64.b64encode(bundle.read_bytes()).decode(),96))
names=sorted(n.removeprefix('lean-task/') for n in entries if n.startswith('lean-task/'))
for path in (root/'platforms').rglob('install-*'):
    s=path.read_text()
    s,n=re.subn(r'(?<=base64.b64decode\(""")[A-Za-z0-9+/=\s]+(?=""")',lambda _:encoded,s,count=1)
    if n!=1: raise ValueError(f'No embedded payload in {path}')
    s,n=re.subn(r'files=\{skill/name:z.read\("lean-task/"\+name\) for name in \([^\n]+\)\}',lambda _: 'files={skill/name:z.read("lean-task/"+name) for name in '+repr(tuple(names))+'}',s,count=1)
    if n!=1: raise ValueError(f'No file manifest in {path}')
    if path.suffix=='.cmd':path.write_bytes(s.replace('\n','\r\n').encode('ascii'))
    else:path.write_text(s)
with zipfile.ZipFile(release/f'Lean-task-distribution-v{version}.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in [root/'guide-fa.html',*(root/'platforms').rglob('*'),bundle]:
        if p.is_file():z.write(p,p.name if p==bundle else str(p.relative_to(root)))
