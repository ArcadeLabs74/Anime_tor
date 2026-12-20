"""Bundle local project artifacts and verify Markdown links and extension contents."""
from pathlib import Path
import hashlib
import re
import tomllib
import zipfile

root=Path(__file__).resolve().parents[1]
version=tomllib.loads((root/'motion_tools/blender_manifest.toml').read_text())['version']
plugin=f'motion_tools-{version}.zip'
kit=root/f'Motion-Tools-{version}-kit.zip'
members=['README.md','TASKS.md','ACTIONS.md','coverage.csv','inventory.py','Footwork.blend',
         'Zero-Point-Multi-Pose.blend','Zero-Point-Blend.blend','Zero-Point-Sequence.blend','Full-Body.blend','Zero-Point-Review.blend','Zero-Point-Auto-Pose.blend',
         'Zero-Point-Jump.blend','Zero-Point-Balance.blend','Zero-Point-Terrain.blend','Zero-Point-Learned.blend','Zero-Point-Training.blend','Zero-Point-Coordinated.blend','Zero-Point-Inbetweens.blend','Zero-Point-Auto-Physics.blend','Zero-Point-Ramp.blend','Zero-Point-Locomotion.blend','Zero-Point-Run.blend','Zero-Point-Natural-Walk.blend','Zero-Point-Natural-Run.blend','Zero-Point-Natural-Jump.blend','Zero-Point-CMU-Library.blend','Zero-Point-CMU-Library-017.blend','Zero-Point-Recorded.blend','Zero-Point-Rhythm-Walk.blend','Zero-Point-Rhythm-Run.blend','Zero-Point-Rhythm-Jump.blend','motion-library',plugin,'motion_tools','tests','docs','evidence','training-data']
include=set()
for member in members:
    p=root/member
    if p.is_dir():
        include.update(q for q in p.iterdir() if q.is_file() and not q.name.startswith('.'))
    else:
        assert p.is_file(),p
        include.add(p)
for file in include:
    if file.suffix=='.md':
        for link in re.findall(r'\]\(([^)]+)\)',file.read_text()):
            if '://' not in link:
                assert (file.parent/link).resolve() in include,(file,link)
with zipfile.ZipFile(root/plugin) as z:
    assert {root/'motion_tools'/n for n in z.namelist()}=={p for p in include if p.parent==root/'motion_tools'}
    for n in z.namelist():
        assert z.read(n)==(root/'motion_tools'/n).read_bytes()
with zipfile.ZipFile(kit,'w',zipfile.ZIP_DEFLATED) as z:
    hashes=[]
    for p in sorted(include):
        filename=str(p.relative_to(root))
        z.write(p,filename)
        hashes.append(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+filename)
    z.writestr('SHA256SUMS','\n'.join(hashes)+'\n')
with zipfile.ZipFile(kit) as z:
    assert z.testzip() is None
    print('Verified',len(z.namelist()),'entries',kit.name)
