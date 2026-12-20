# AutoPose 12

1. Create **My Drive / AutoPose12** in Google Drive. Upload **AutoPose12.npz** there (91.9 MB). Keep the filename unchanged.
2. At [Colab](https://colab.research.google.com/), use **File → Upload notebook** to open **AutoPose12.ipynb**. Choose **Runtime → Change runtime type → GPU**.
3. Leave USE_TPP off for the first run. Choose **Runtime → Run all** and authorize Drive access. Colab needs an internet connection. The external drive, Blender and Cascadeur can stay closed.
4. The default run trains from scratch for 60 epochs. This is an epoch budget, with no guaranteed wall time. If interrupted, reconnect and run all again with the same settings. Each completed epoch updates last.pt with optimizer and replay state. best.pt tracks the lowest validation error averaged equally across the three main sources. Use a new RUN name when changing architecture or settings.
5. Look in **My Drive / AutoPose12 / specialists-v1-main** for **AutoPose12-result.zip**. It includes the best weights, one ONNX graph for the 12 networks, schema.json and report.json. Keep last.pt on Drive to resume. The notebook checks pinned controls and compares ONNX Runtime with PyTorch on two batch sizes. Deployment to Blender is separate.

## Experiment design

| Source | Training | Validation | Test |
|---|---:|---:|---:|
| Recorded Manny controller responses | 94,992 | 5,008 | 5,000 |
| CMU motion | 92,996 | 7,004 | 5,000 |
| CMU longer intervals | 49,281 | 719 | 2,500 |
| Main total | 237,269 | 12,731 | 12,500 |
| Optional third-person motion | 27,948 | 0 | 0 |

The main pack includes the previous AutoPose17 weights for evaluation only. Manny splits use separate recording batches on the same rig. CMU holds out subject 06 for validation and subjects 14 and 15 for testing. Longer intervals use the same underlying clips and emphasize hand and multiple-control tasks. Exact duplicate model inputs across main splits are checked during packing. These counts represent tasks, not unique movements.

For a second run, if you have permission to train on the COD motions in Colab, upload **TPP_optional.npz** (10.3 MB) beside the main file, enable USE_TPP and rerun all. Results go to **specialists-v1-tpp**. This pack uses joint positions from 199 qualifying tracks in two curated third-person folders. There is no independent COD test set. Compare both runs on the same main benchmarks. Use validation for tuning and reserve the test report for final comparisons.

Start with mean free-joint error (lower is better) and whole_within_05 (higher is better). The latter measures the fraction of tasks where every joint is within 5% of one left arm length of the recorded pose. Pinned joints pass through exactly. Consider hands and multiple controls separately. The test measures agreement with a recorded answer. Multiple plausible answers exist. The model estimates heading from joint positions and does not recover axial twist or finger rotations.

## Local regeneration and checks

From the project root, using the existing overnight data, model and Python environment with NumPy, PyTorch, nbformat, onnx and onnxruntime installed, run the following commands. The Blender command reads the two curated FBX directories from the mounted G-Drive and caches the tracks locally. Skip extraction if already cached. Regenerate the notebook after rebuilding packs to embed their new hashes.

```bash
python colab/build_data.py
blender --background --factory-startup --python-exit-code 1 --python colab/extract_tpp.py
python colab/build_data.py --tpp
python colab/notebook.py --test
```

The test uses small temporary runs, stops after one epoch, resumes into the second epoch and verifies export. No model is installed. Data packs stay local and are ignored by Git.
