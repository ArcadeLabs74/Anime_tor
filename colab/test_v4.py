"""Local notebook integration test using a temporary V2 architecture fixture."""
from pathlib import Path
import os, json, nbformat, tempfile, zipfile
root=Path(__file__).resolve().parent
doc=nbformat.read(root/'AutoPose12-v4.ipynb',as_version=4)
nbformat.validate(doc)
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    os.environ.update(AP12_SMOKE='1',AP12_DATA=tmp,AP12_TMP=str(folder/'run'))
    for name in ['AutoPose12','AutoPose12-v3-data','AutoPose12-v4-history']:
        (folder/(name+'.npz')).symlink_to(root/(name+'.npz'))
    for attempt in [0,1]:
        ctx={}
        os.environ['AP12_INTERRUPT']=str(1-attempt)
        for i,cell in enumerate(doc.cells):
            if cell.cell_type!='code':
                continue
            if i==5 and not attempt:
                exec(cell.source.split('import copy')[0],ctx)
                p=folder/'specialists-v2-main'/'best.pt'
                p.parent.mkdir()
                ctx['torch'].save(dict(epoch=0,model=ctx['Pose12']().state_dict(),
                    config=dict(version=2,packs=[ctx['expected']['AutoPose12']])),p)
            if not attempt and i>13:
                break
            exec(cell.source,ctx)
            if i==9:
                exec("""
ids = train[H[train]>0][:16]
x = inputs(P[ids],D[ids],L[ids])
model0 = Correction().to(device).eval()
torch.testing.assert_close(predict(model0,ids,False).flatten(1),v2(x))
torch.testing.assert_close(predict(model0,ids,True).flatten(1),v2(x))
""",ctx)
        assert all(len(v['curve'])==attempt+2 for v in ctx['summary'].values())
        if attempt:
            with zipfile.ZipFile(ctx['out']/'AutoPose12-v4-result.zip') as z:
                assert z.testzip() is None and len(z.namelist())==10
            for name,net in ctx['nets'].items():
                net.load_state_dict(ctx['read'](name+'-last.pt')['model'])
            exec("""
for k,name in [(1,'short'),(2,'long')]:
    i = subset(test,k,True)
    x = inputs(P[i],D[i],L[i])
    m = nets[name+'-history']
    h = context(i)
    assert not torch.equal(m(x,cache[i],h),m(x,cache[i],h*0))
""",ctx)
        del ctx
print('V4 integration checks passed')
