"""Run the V2 notebook locally with temporary checkpoints and no Drive access."""
from pathlib import Path
import nbformat, tempfile, os, json, zipfile
root = Path(__file__).resolve().parent
doc = nbformat.read(root/'AutoPose12-v2.ipynb',as_version=4)
nbformat.validate(doc)
with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(AP12_SMOKE='1',AP12_DATA=str(root),AP12_TMP=tmp)
    for extra in [False,True]:
        if extra and not (root/'CMU_extra.npz').exists():
            continue
        os.environ['AP12_TMP']=str(Path(tmp)/str(extra))
        for attempt in range(2):
            ctx={}
            os.environ['AP12_INTERRUPT']=str(1-attempt)
            for cell in doc.cells:
                if cell.cell_type!='code':
                    continue
                if 'saved = read' in cell.source and not attempt:
                    break
                src=cell.source.replace('USE_EXTRA = False','USE_EXTRA = '+str(extra)).replace('USE_TPP = False','USE_TPP = '+str(extra))
                if not extra:
                    src=src.replace('val = torch.cat([val[S[val]==i][:128] for i in range(3)])','pass').replace('test = torch.cat([test[S[test]==i][:64] for i in range(3)])','pass')
                exec(src,ctx)
            assert len(ctx['history'])==attempt+2
            assert all(p.grad is not None for p in ctx['net'].parameters())
            if attempt:
                with zipfile.ZipFile(ctx['out']/'AutoPose12-v2-result.zip') as z:
                    report=json.loads(z.read('report.json'))
                    assert report['best_epoch']==max(range(3),key=lambda i:report['validation'][i]['score'])
                    assert z.testzip() is None
            del ctx
print('V2 tests passed')
