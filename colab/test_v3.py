"""Execute the notebook without Drive, using a V2-shaped fixture and temporary outputs."""
from pathlib import Path
import tempfile, os, nbformat, json, zipfile
from v3 import root

doc = nbformat.read(root/'AutoPose12-v3.ipynb',as_version=4)
nbformat.validate(doc)
with tempfile.TemporaryDirectory() as tmp:
    directory = Path(tmp)
    os.environ.update(AP12_SMOKE='1',AP12_DATA=tmp,AP12_TMP=str(directory/'output'))
    for n in ('AutoPose12.npz','AutoPose12-v3-data.npz'):
        (directory/n).symlink_to(root/n)
    for attempt in range(2):
        ctx = {}
        os.environ['AP12_INTERRUPT'] = str(1-attempt)
        for n,cell in enumerate(doc.cells):
            if cell.cell_type!='code':
                continue
            if n==7 and not attempt:
                file = directory/'specialists-v2-main'/'best.pt'
                file.parent.mkdir()
                ctx['torch'].save(dict(epoch=0,model=ctx['Pose12']().state_dict(),
                    config=dict(version=2,packs=[ctx['expected']['AutoPose12']])),file)
            if n==13 and not attempt:
                break
            exec(cell.source,ctx)
        for k in ('motion_info','control_info'):
            assert len(ctx[k]['validation'])==attempt+2
    with zipfile.ZipFile(ctx['out']/'AutoPose12-v3-result.zip') as bundle:
        assert bundle.testzip() is None
        results = json.loads(bundle.read('report.json'))['results']
        for mode in results.values():
            assert sum(v['n'] for k,v in mode.items() if k.endswith('/all'))==192
    if ctx['motion_info']['kind']=='V2':
        # Exercise the new graph even if validation kept the fallback after two tiny epochs.
        ctx['motion'] = ctx['Motion']().eval()
        ctx['motion'].load_state_dict(ctx['read']('motion-last.pt')['model'])
        exec(doc.cells[15].source,ctx)
    print('V3 verification passed')
