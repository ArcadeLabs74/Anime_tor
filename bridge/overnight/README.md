# Offline AutoPosing training

## Tonight on this machine

The 31 verified CMU clips, processed examples, NumPy, ONNX and ONNX Runtime are already on disk. Leave the computer plugged in, the lid open and the terminal running. The launcher requests a sleep inhibitor when supported. Disable automatic sleep yourself if you see the warning. Disconnect Wi-Fi, Ethernet and phone tethering if you want the whole machine offline. The CMU job makes no network requests and runs without Cascadeur or Blender open.

Run these commands from a terminal. The first check validates both datasets and uses temporary numerical tests. The second command starts both models with all the prepared training examples.

```bash
cd "/home/gopik/Projects/Animations Expert"
./train-overnight.sh check && ./train-overnight.sh cmu
```

No additional installation, downloads or GPU are required. The launcher uses the existing project-local Python 3.12 environment directly. Training may finish well before morning. The ETA shown after each epoch is based on the speed of that epoch.

### Monitor, stop or resume

- To monitor from a second terminal in this directory, run `tail -f overnight-runs/cmu.log`. The last successful line starts with `COMPLETE`.
- To stop, press Ctrl+C in the training terminal. Run the same command to resume. The main model saves parameters, Adam moments and step count after each epoch. An interrupted epoch is repeated. The small hand model restarts its six epochs if interrupted.
- The job refuses a second writer, changed training data and incompatible settings. Once complete it verifies checksums on rerun. Move the entire existing output directory to a different name if you intentionally want a fresh run.
- The generated datasets, environment and results are local to this workspace and excluded from Git. Do not delete them or move the environment before the run.

## Optional extra training with Cascadeur

This mode uses **all** the same CMU examples plus 100,000 new local AutoPosing examples and 5,000 additional evaluation examples. The original hand bridge was tested live. The new seven-group collector needs the following live check before a long job. The existing Cascadeur process had its server stopped during preparation.

1. Open Cascadeur with an empty tab, resolve any startup prompts and enable **MCP → Start script server** from the scripts or commands menu. Leave it idle. Use only a trusted local session. The service can execute Python.
2. Disconnect external networks including any phone hotspot. The collector requires no external default route and communicates only with `127.0.0.1:8765`. The route check is a precaution. It does not disable networking. If Cascadeur needs online authorization, complete that separately before disconnecting.
3. From the project folder run the following. The second command runs only after the probe passes. This is an alternative to the CMU command above. There is no need to run both.

```bash
./train-overnight.sh probe && ./train-overnight.sh full
```

4. The probe attempts four movements per controller group, checks acceptance and rolls back the temporary edits. It performs no training. If it fails, use the CMU command for a fully local run. Do not interact with the scratch tab while collecting. Keep Cascadeur open and avoid dialogs or animation playback.
5. Inspect `overnight-runs/full.log` for progress. The earlier wrist-only measurements suggest roughly 3–5 hours of collection, with considerable uncertainty for other controls. A crash, dialog or lost connection can interrupt collection. Restart the service, then run `./train-overnight.sh full` again. Each completed batch of up to 32 trials is retained. Once collection is complete, training can resume without Cascadeur. Stop the server through **MCP → Stop script server** afterward.

The optional collector uses the bundled Manny rig in a scratch tab. It checks rollback and rejects excessive motion or missed fixed pins. It records achieved controller positions for feasible targets. The local cache contains normalized supervised examples, not the original model weights. It is private to the job. Use only as permitted by the applicable Cascadeur license. The test split uses distinct random trials on that same rig.

## What the two models do

| Training examples by controller | CMU | Extra in full mode |
|---|---:|---:|
| Hands | 20,000 | 20,000 |
| Feet | 20,000 | 20,000 |
| Pelvis | 15,000 | 15,000 |
| Head and neck | 10,000 | 10,000 |
| Spine and chest | 10,000 | 10,000 |
| Elbows and knees | 10,000 | 10,000 |
| Multiple | 15,000 | 15,000 |

CMU rows are frame-pair exercises with one or two target joints revealed. They reuse frames across exercises. They measure human motion correlations and do not directly reproduce Cascadeur's controller behavior. The full-body model is a four-hidden-layer residual network with 256 units per layer. Each of 36 epochs visits every training row once. It predicts displacements of 17 landmarks and passes pinned targets through exactly. It does not enforce limb lengths, collision avoidance, axial twist or finger motion. Those need downstream rig constraints.

The second model is the existing Blender-compatible 34-input, 13-output coordinated hand network trained from scratch over 155,332 local reach rows for six full passes. Full mode adds compatible hand trials and their mirrors. Both CMU datasets reserve performers 14 and 15 for testing. The two models use different encodings of overlapping source motions. Do not add their row counts as unique captures.

## In the morning

Look inside `overnight-runs/cmu/` or `overnight-runs/full/`.

| File | Purpose |
|---|---|
| `COMPLETE.json` | Written last, contains final file hashes |
| `metrics.json` | Free-joint errors by controller group and NumPy/ONNX agreement |
| `autopose17.onnx`, `autopose17.npz`, `schema.json` | Standalone full-body network and tensor layout. This model still needs a Blender adapter. |
| `hand/metrics.json` | Held-out hand benchmark on 64,094 pairs against the shipped 0.19.0 model |
| `hand/motion_tools-0.19.2.zip` | Optional Blender candidate using the coordinated hand model only |

Lower free-joint error is better. Compare `mean` with `hold_pose`, the error from leaving all free joints unchanged. Units are fractions of left arm length. Successful export does not guarantee improved motion. Try the hand ZIP in a separate Blender profile because it shares the existing extension ID. Nothing is installed automatically. Use Auto Pose with Learned reach and Coordinated body enabled. Do not put the 17-joint weights in place of body.npz.

## Data and reproduction

The [CMU Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/) was supported by NSF grant 0196217. The [BVH mirror](https://github.com/una-dinosauria/cmu-mocap/tree/master/data) supplies the takes listed in the [existing reach manifest](../../evidence/body-sources.json) and [motion library](../../motion-library/sources.json). Raw files are kept locally. See the [prepared split and checksums](../../training-data/overnight/manifest.json).

The following one-time preparation was already completed. It is **not** part of the overnight command. Only repeat it when rebuilding missing files. Installing packages or fetching missing BVH clips may use the internet.

```bash
uv venv --python 3.12 .venv-autopose
uv pip install --python .venv-autopose/bin/python numpy==2.5.3 onnx==1.24.0 onnxruntime==1.32.0
python3 bridge/overnight/prepare.py
ALSOFT_DRIVERS=null blender -b --factory-startup -noaudio -Y --python-exit-code 1 -P bridge/overnight/tracks.py
.venv-autopose/bin/python bridge/overnight/dataset.py
./train-overnight.sh check
```
