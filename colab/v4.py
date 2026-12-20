"""Assemble the self-contained notebook with the verified V2 input contract."""
from pathlib import Path
import json
import nbformat as nb
root=Path(__file__).resolve().parent
old=nb.read(root/'AutoPose12-v3.ipynb',as_version=4).cells
doc=nb.v4.new_notebook(metadata={'accelerator':'GPU','kernelspec':dict(name='python3',display_name='Python 3',language='python')})
def md(s):
    doc.cells.append(nb.v4.new_markdown_cell(s.strip()))
def code(s):
    compile(s.strip(),'V4','exec')
    doc.cells.append(nb.v4.new_code_cell(s.strip()))
md("""# AutoPose V4 · Short and long motion
Upload **AutoPose12-v4-history.npz** to **My Drive / AutoPose12** beside **AutoPose12.npz** and **AutoPose12-v3-data.npz**. Keep **specialists-v2-main/best.pt**. Select GPU and run all. No Blender session required. Use the same RUN to resume from completed epochs. Change it for a fresh start.

This notebook trains four motion models and leaves your V3 control graph untouched. Choose short (1–12 frames) or long (13–24 frames) based on the intended interval. The history versions additionally require preceding frames and an exact forward horizon at 30 Hz.""")
code("EPOCHS = 24\n"+old[1].source.replace("specialists-v3","specialists-v4").replace('BATCH = 1024','BATCH = 512'))
md('## Verify the existing data packs')
loader=old[3].source
code(loader[:loader.index('if SMOKE:')]+loader[loader.index("print('Train,"):])
md('## Load the frozen V2 model')
arch=old[5].source
code(arch[:arch.index('def objective')]+arch[arch.index('def save('):]+
     '\n'+old[7].source.split('class Motion')[0])
digest=json.loads((root/'AutoPose12-v4-history.json').read_text())['sha256']
notes=[
'The history table stores one-frame and three-frame backward differences. Only forward tasks with at least three earlier frames qualify. The table stores no target positions. The single-frame runs do not receive history or exact frame gaps.',
'Each of 17 joint tokens attends to the others through three blocks with four heads each. Zero-initialized corrections start from V2. Limb projection and hard pins remain active.',
'Each model has its own best validation checkpoint and patience counter. Training stops after eight epochs without a new learner peak or at 24 epochs. Epoch 0 keeps the starting model. No test result is used to pick weights.',
'Train on all original and expanded CMU motion rows in each range. The two models have independent weights.',
'Start from the selected single-frame model for each range. Compare with V2 on the same eligible validation subset. A history model may fall back to either.',
'Free-joint accuracy uses a 5% arm-length tolerance. The original single-frame rows and threshold are unchanged. The history rows use extra information and a smaller forward-only subset. Compare models within each row. Earlier versions already reported these benchmarks.',
'The ZIP contains four self-contained motion graphs, residual weights, schema and report. The two history graphs need a second input. V3 controls.onnx remains in your V3 ZIP.']
for n,section in enumerate((root/'v4_training.py').read_text().split('# %% ')[1:]):
    title,src=section.split('\n',1)
    md('## '+title+'\n'+notes[n])
    code((f"history_hash = '{digest}'\n" if n==0 else '')+src)
nb.validate(doc)
nb.write(doc,root/'AutoPose12-v4.ipynb')
