"""Create update-bundle/lean-task-update.zip for committing to the trusted Git branch."""
import hashlib,io,json,re,sys,zipfile
from pathlib import Path
from release_payload import ROOT,managed_files
version=sys.argv[1]
if not re.fullmatch(r'\d+\.\d+(?:\.\d+)?',version):raise SystemExit('Invalid version')
files=managed_files()
if ('VERSION = "'+version+'"').encode() not in files['skill/scripts/lean_task_version.py']:
    raise SystemExit('Update dashboard/lean_task_version.py first.')
manifest=dict(format=1,version=version,files={k:hashlib.sha256(v).hexdigest() for k,v in sorted(files.items())})
out=ROOT/'update-bundle';out.mkdir(exist_ok=True)
with zipfile.ZipFile(out/'lean-task-update.zip','w',zipfile.ZIP_DEFLATED) as z:
    for name,data in [('manifest.json',json.dumps(manifest,sort_keys=True).encode()),*sorted(files.items())]:
        info=zipfile.ZipInfo(name,date_time=(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(info,data)
print('Built',out/'lean-task-update.zip')

(out/'version.json').write_text(json.dumps(dict(version=version,sha256=hashlib.sha256((out/'lean-task-update.zip').read_bytes()).hexdigest()),sort_keys=True)+'\n')
