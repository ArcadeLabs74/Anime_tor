"""Generate a standalone notebook and optionally test its actual cells locally."""
from pathlib import Path
import json, sys, os, tempfile
import nbformat as nb

root = Path(__file__).resolve().parent
hashes = {n:json.loads((root/(n+'.json')).read_text())['sha256'] for n in ['AutoPose12','TPP_optional']}
source = (root/'recipe.py').read_text().replace('__PACK_HASHES__',repr(hashes))
doc = nb.v4.new_notebook(metadata={'accelerator':'GPU','kernelspec':dict(name='python3',display_name='Python 3',language='python')})
doc.cells.append(nb.v4.new_markdown_cell("""# AutoPose 12 · Train a pose assistant
Put **AutoPose12.npz** in **My Drive / AutoPose12**. Select a GPU runtime and run all cells. Approve the Drive mount when prompted. Internet access is needed for Colab. No Blender or Cascadeur session is needed.

Start with the main pack. For a second experiment, only if authorized to use the extra animations in Colab, add **TPP_optional.npz** in the same folder and set **USE_TPP = True**. This creates a separate run. Reconnect and run all cells to resume the same configuration. Change RUN for a fresh experiment.

The network learns 17 joint positions from pinned controls. Its heading is estimated from joint geometry. It cannot measure twist, finger rotations or true hand orientation. The 12 regressors are our own design. The held-out comparison measures the previous model and this model on recorded tasks. It cannot establish superiority to a live posing tool."""))
for block in source.split('# %% ')[1:]:
    title,code = block.split('\n',1)
    doc.cells.extend([nb.v4.new_markdown_cell('## '+title),nb.v4.new_code_cell(code.strip())])
doc.cells.append(nb.v4.new_markdown_cell("""Find **AutoPose12-result.zip** in your run folder on Drive. Read report.json. Lower mean free-joint error is better. Higher within-threshold fractions are better. A threshold of 0.05 means 5% of the starting left arm length. Whole-pose success requires every joint to pass. Compare the same sources and groups separately. The validation curve uses equal weight per source."""))
dest = root/'AutoPose12.ipynb'
nb.write(doc,dest)
loaded = nb.read(dest,as_version=4)
nb.validate(loaded)
if '--test' in sys.argv:
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(AP12_SMOKE='1',AP12_DATA=str(root),AP12_TMP=tmp)
        for tpp in (False,True):
            os.environ['AP12_TMP']=str(Path(tmp)/str(tpp))
            for attempt in range(2):
                os.environ["AP12_INTERRUPT"] = str(1-attempt)
                ctx = {}
                for cell in loaded.cells:
                    if attempt==0 and "Compare both networks" in cell.source: break
                    if cell.cell_type=="code":
                        exec(cell.source.replace('USE_TPP = False','USE_TPP = '+str(tpp)),ctx)
                assert len(ctx["history"])==attempt+1
                assert all(p.grad is not None for p in ctx['net'].parameters())
                if attempt:
                    assert ctx["out"].joinpath("AutoPose12-result.zip").is_file()
                del ctx
    print('Notebook checks passed')
