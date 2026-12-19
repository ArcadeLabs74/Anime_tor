"""Refresh the local coverage index without changing the manual task list."""
import csv
from pathlib import Path
import subprocess
from xml.etree import ElementTree

root = Path.home()/'.local/opt/cascadeur/cascadeur-linux'
entries = set()
for qm in sorted((root/'resources/translations').glob('app_*.qm')):
    data = subprocess.check_output(['/usr/lib/qt6/bin/lconvert','-i',str(qm),'-of','ts'])
    for node in ElementTree.fromstring(data).iter('source'):
        key = node.text or ''
        if '.' in key:
            group, label = key.split('.',1)
            entries.add(('UI', group, label))
for path in (root/'csc-lib').glob('libtool_*.so'):
    entries.add(('Library','Tools',path.name))
for directory in ['commands','scripts']:
    base = root/'resources/scripts/python'/directory
    for path in base.rglob('*.py'):
        if path.name != '__init__.py':
            entries.add(('Python',directory,str(path.relative_to(base))))
assert entries and any(row[1]=='Actions' for row in entries)
with open('coverage.csv','w',newline='') as out:
    writer=csv.writer(out)
    writer.writerow(['Source','Group','Identifier'])
    writer.writerows(sorted(entries))
from collections import Counter
print(len(entries), Counter(row[1] for row in entries).most_common(10))
