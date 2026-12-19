"""Extract approved examples only. Never overwrite an existing file."""
import bpy,sys,json
from pathlib import Path
text=bpy.data.texts.get('Motion Tools Approved.jsonl')
if not text:
    raise ValueError('No approved examples in this blend')
rows=[json.loads(line) for line in text.as_string().splitlines() if line.strip()]
if not rows or not all(r['schema']==1 and len(r['row'])==37 for r in rows):
    raise ValueError('Malformed training records')
with Path(sys.argv[-1]).open('x') as output:
    for row in rows:
        output.write(json.dumps(row,allow_nan=False)+'\n')
print('Exported',len(rows),'explicitly approved records')
