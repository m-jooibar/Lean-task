"""Build the shared, platform-independent set of managed Lean Task files."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def managed_files():
    files={}
    for p in (ROOT/'skill-source').rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts:
            files['skill/'+p.relative_to(ROOT/'skill-source').as_posix()]=p.read_bytes()
    for p in (ROOT/'dashboard').glob('*.py'):
        files['skill/scripts/'+p.name]=p.read_bytes()
    for p in (ROOT/'dashboard'/'fonts').iterdir():
        if p.is_file():files['skill/scripts/fonts/'+p.name]=p.read_bytes()
    files['guide-fa.html']=(ROOT/'guide-fa.html').read_bytes()
    return files
