"""Lightweight accidental-secret scan; not a full DLP scanner."""
import re,sys
from pathlib import Path
patterns=[r'sk-(?:proj-)?[A-Za-z0-9_-]{25,}',r'AIza[0-9A-Za-z_-]{35}',r'gh[pousr]_[A-Za-z0-9]{30,}']
files=[*Path('app').rglob('*.py'),*Path('scripts').rglob('*.py'),*Path('docs').rglob('*.md'),Path('.env.example'),Path('README.md')]
found=[]
for p in files:
    if p.exists():
        raw=p.read_text(errors='replace')
        if any(re.search(pattern,raw) for pattern in patterns):found.append(str(p))
if found:print('Possible secret in',found);sys.exit(1)
print('No known token patterns found in scanned source/docs.')
