"""Build the standalone V3 training notebook from V2 representation and training code."""
import json
from pathlib import Path
import nbformat as nb

root = Path(__file__).resolve().parent
def generate(hashes):
    old = nb.read(root/'AutoPose12-v2.ipynb',as_version=4).cells
    doc = nb.v4.new_notebook(metadata={'accelerator':'GPU','kernelspec':dict(name='python3',display_name='Python 3',language='python')})
    def md(s):
        doc.cells.append(nb.v4.new_markdown_cell(s.strip()))
    def code(s):
        doc.cells.append(nb.v4.new_code_cell(s.strip()))
    md("""# AutoPose V3 · Motion and controller editing
Upload **AutoPose12-v3-data.npz** beside **AutoPose12.npz** in **My Drive / AutoPose12**. Keep your V2 checkpoint at **specialists-v2-main/best.pt**. Choose a GPU and run all. Outputs go in **specialists-v3**. Rerun to resume from completed epochs. Change RUN to start fresh.

Choose **motion** for predicting another frame from sparse pins, or **controls** for stationary character editing. Each mode runs without a source ID or a future frame. The report shows both on all benchmarks. These are different tasks. A sparse edit can correspond to many valid poses, so exact reconstruction is not guaranteed.""")
    setup = old[1].source
    code("PATIENCE = 8\nBATCH = 1024\nRUN = 'specialists-v3'\n"+setup[setup.index('import sys'):setup.index('USE_TPP')]+
         setup[setup.index('SMOKE ='):setup.index('    if USE_EXTRA:')]+"    out = folder / RUN\n"+setup[setup.index('    if not torch.cuda'):])
    md('## Verify both packs and keep the original validation and test splits')
    loader = old[3].source
    code('expected = '+repr(hashes)+'\nnames = list(expected)\n'+loader[loader.index('arrays ='):].replace(
        'val = torch.cat([val[S[val]==i][:128] for i in range(3)])','val = val'))
    md('## Reconstruct the V2 architecture and limb constraints')
    code(old[5].source+'\n\n'+old[7].source.split('@torch.no_grad()\ndef validate(')[0])
    notes = [
        'The motion model learns displacement from visible targets and joint geometry. The control model starts from your saved V2 weights.',
        'Short and long moves each get half the motion validation score. Both must match or exceed V2 on validation to replace it. Train up to 36 epochs, with eight epochs of patience.',
        'Use the original controller tasks and mirrored variants. Require validation performance to match or improve on V2 for whole poses, hands and multiple controls. Train up to 14 epochs.',
        'A joint passes within 5% of arm length. Higher is better. A whole pose passes only if every joint passes. Inspect the ZIP report for cross-mode results. These tests have already been used in earlier comparisons.',
        'Two separate graphs preserve the original 119-input and 51-output interface. If a mode retained V2, its graph contains V2. See report.json for the selected epochs.'
    ]
    for n,block in enumerate((root/'v3_training.py').read_text().split('# %% ')[1:]):
        title,source = block.split('\n',1)
        md('## '+title+'\n'+notes[n])
        code(source)
    nb.validate(doc)
    for cell in doc.cells:
        if cell.cell_type=='code':
            compile(cell.source,'V3','exec')
    return doc

if __name__=='__main__':
    hashes = {n:json.loads((root/(n+'.json')).read_text())['sha256'] for n in ('AutoPose12','AutoPose12-v3-data')}
    nb.write(generate(hashes),root/'AutoPose12-v3.ipynb')
