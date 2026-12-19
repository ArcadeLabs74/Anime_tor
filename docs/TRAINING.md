# Motion Tools 0.11.1 · Local training and motion transfer

Install [the Blender extension](../motion_tools-0.18.0.zip) via Preferences → Add-ons → Install from Disk. Open [Zero Point Training](../Zero-Point-Training.blend) and pause at frame 13. In the Action Editor compare **Compare | Geometry**, **Compare | Learned** and **Compare | Expanded CMU**. All three reach the same left wrist target. **Compare | Stance** is the source.

![Expanded reach controls and local recording](training.png)

For this earlier model leave **Coordinated body** off. In Pose Mode open **N → Motion Tools → Auto Pose**, select a hand and enable **Learned reach** and **Use expanded CMU model**. Adjust **Learned mix**. Drag, press Escape to discard, or click to key an action copy. Disabling the CMU option selects the previous model. Disable learned reach for geometry. The demo opens at full expanded mix. New scenes use geometry. No training packages are needed for posing.

## Results and limits

Two complete reach clips from CMU subject 15 were held out. The table compares mean Euclidean error in predicted COG displacement before IK, normalized by active arm length. Lower is better. The observations are overlapping frame pairs from one performer.

| Held-out motion | Pairs | Geometry | Original network | Expanded network |
|---|---:|---:|---:|---:|
| 15_06, lean and reach | 13,514 | 0.03641 | 0.04994 | 0.02039 |
| 15_07, tiptoe and reach | 16,564 | 0.02622 | 0.03907 | 0.01618 |
| Combined | 30,078 | 0.03080 | 0.04396 | 0.01807 |

The expanded model reduced this error by 41.3% relative to geometry. These labels measure approximate body motion after retargeting. They do not establish improved realism or preference.

The separate [Vault benchmark](../tests/vault_benchmark.py) compares actual COG positions after the pinned IK solve, in Blender units. All 234 edits succeeded for each mode. Geometry averaged 0.079939 BU error, half expanded mix 0.086179 and full expanded mix 0.094979. The original full learned mix averaged 0.101967 BU. Full expanded mix beat geometry in 62 of 234 edits. Keep geometry for general use. Vault had no pairs passing the stricter dataset filters and was evaluated separately on its original action.

## Transfer a BVH or FBX

1. Open the [Zero Point terrain example](../Zero-Point-Terrain.blend) and choose **Walk | Flat** at frame 1. Use the current stance as the template. Hide the practice terrain if desired.
2. In Object Mode use Blender **File → Import** for BVH or FBX. For CMU BVH choose Y up, −Z forward and scale FPS to the scene rate. Check playback speed. Use a single animated armature with an active action.
3. Select **Zero Point** again. Under **N → Motion Tools → Training Data**, choose the imported armature as **Source rig**. Click **Transfer to Action Copy**. The new action starts at frame 1. Set the timeline end to the reported length. Hide the source and inspect the feet, hands and torso.
4. Keep the original if an edit needs more work. This transfer uses the template's first selected pose, flattens unrelated channels on the copy, and replaces body, spine and four endpoint motion. Use full IK and an unlocked single-layer template.

[Joint mapping](../motion_tools/mocap.py) recognizes CMU BVH conversions, common Mixamo names and Zero Point style limb names. It identifies hips plus both shoulders, elbows, wrists, hips, knees and ankles. It aligns initial hip heading, scales translation using leg length and reconstructs limb displacement with target segment lengths. It estimates ankle height from the clip minimum. This is partial retargeting for upright rigs. It does not transfer fingers, axial twist, independent foot orientation, full root turns or precise foot plants. Native ASF/AMC files require conversion to BVH. The importer accepts 2–5,000 sampled frames. Ambiguous or missing joints stop the transfer.

## Record a correction locally

1. Start on a whole frame with full IK, a clean pose and either hand IK control selected. Click **Capture Hand Start** in **Training Data**.
2. Adjust the selected hand and body at the same frame. Auto Pose can create a copy and you can refine the result manually. Keep the other wrist and ankles within 0.005 rig units. Hand displacement must be between 0.005 and 0.32 units and body translation at most 0.24.
3. Click **Approve Local Example** or **Discard Capture**. Discard clears the pending sample and leaves pose edits intact. Approval writes one normalized record to an internal text block named **Motion Tools Approved.jsonl**. Save the blend to keep it. There is no continuous recording, upload or automatic retraining. Sharing this blend also shares its approved records.
4. Export from the saved file using the command below. Choose a new output path. The exporter refuses to overwrite existing files.

```bash
blender -b --factory-startup -Y MyEdits.blend --python-exit-code 1 -P tests/export_approved.py -- approved.jsonl
```

## Data provenance

The motion source is the [Carnegie Mellon University Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/), supported by NSF grant 0196217. This experiment used [BVH conversions from the public mirror](https://github.com/una-dinosauria/cmu-mocap/tree/master/data) and its [movement index](https://github.com/una-dinosauria/cmu-mocap/blob/master/cmu-mocap-index-text.txt). The project kit contains normalized examples and weights. Raw source clips are excluded. Respect the source terms, including the restriction on direct resale of motion data.

| Training clip | Motion | Saved examples including mirrors |
|---|---|---:|
| [02_05](https://github.com/una-dinosauria/cmu-mocap/blob/master/data/002/02_05.bvh) | Punch or strike | 8,248 |
| [13_10](https://github.com/una-dinosauria/cmu-mocap/blob/master/data/013/13_10.bvh) | Jump, grab, reach | 5,924 |
| [26_09](https://github.com/una-dinosauria/cmu-mocap/blob/master/data/026/26_09.bvh) | Bend, pick up | 1,104 |
| [01_01](https://github.com/una-dinosauria/cmu-mocap/blob/master/data/001/01_01.bvh) | Playground jumps and turns | 13,820 |
| Solver | 511 accepted of 512 planted trials | 1,022 |
| Total | 15,059 before mirroring | 30,118 |

Held-out files are [15_06](https://github.com/una-dinosauria/cmu-mocap/blob/master/data/015/15_06.bvh) and [15_07](https://github.com/una-dinosauria/cmu-mocap/blob/master/data/015/15_07.bvh). Local filenames in the [hash and mapping report](../evidence/training-sources.json) use an mt prefix. No animator approvals were used to train the shipped model.

[Collection](../tests/collect_training.py) trims up to ten initial frames, checks visible endpoints, bend angles and approximate capsule overlaps, then samples transitions one to eight frames apart in both directions. Other endpoints can move up to 0.08 rig units in motion clips. This rejects large endpoint displacement and does not guarantee a stationary foot. Synthetic trials require both soles near the floor and a tighter 0.0005 pin tolerance. The training partition alone is mirrored. Duplicate rounded inputs are removed with evaluation taking priority. Duplicate file hashes are rejected. For your own runs, keep performers and related takes entirely on one side of the split.

## Run locally from the extracted kit

Use Blender 5.2 and a separate Python environment for training. These examples use uv. The first command retrains from [the included examples](../training-data/examples.npz). The second is an alternative that imports your BVH or FBX files, generates samples, trains the network, exports both formats and tests CPU parity. Replace the example paths and omit the approved argument if there are no corrections. Use new output folders for each run.

```bash
uv run --no-project --with numpy==2.5.3 --with onnx==1.24.0 --with onnxruntime==1.32.0 python tests/train_reach.py training-data/examples.npz candidate
uv run --no-project --with numpy==2.5.3 --with onnx==1.24.0 --with onnxruntime==1.32.0 python tests/train_pipeline.py --output run01 --train clips/02_05.bvh clips/13_10.bvh clips/26_09.bvh clips/01_01.bvh --test clips/15_06.bvh clips/15_07.bvh --synthetic 512 --approved approved.jsonl
```

The [pipeline](../tests/train_pipeline.py) produces examples.npz, sources.json and a model directory containing reach.onnx, reach.npz and metrics.json. It leaves the installed extension untouched. To try a personal candidate, work in a separate copy of the kit. Replace **both** motion_tools/expanded.onnx and motion_tools/expanded.npz with the candidate files, preserving the expanded filenames, rebuild and install the new extension ZIP. Keep the previous kit for comparison.

```bash
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.18.0.zip
blender -b --factory-startup -Y Zero-Point-Terrain.blend --python-exit-code 1 -P tests/vault_benchmark.py -- --expanded
blender -b --factory-startup -Y Zero-Point-Terrain.blend --python-exit-code 1 -P tests/training_package.py -- clips/26_09.bvh
blender -b --factory-startup -Y Zero-Point-Training.blend --python-exit-code 1 -P tests/expanded_package.py
```

The last command compares against the shipped demo and therefore expects the shipped weights. [ONNX](../motion_tools/expanded.onnx) and [NumPy](../motion_tools/expanded.npz) agreed within 0.000001 across 60,196 rows. See [metrics](../evidence/training-metrics.json). The FBX round trip used a 28-frame excerpt of the pickup clip and checked the left wrist on three frames. Maximum observed difference was 0.000691 BU. The UI test verified Escape and click-to-key. Neither the transfer nor the benchmark constitutes a guarantee for other skeletons or clips.
