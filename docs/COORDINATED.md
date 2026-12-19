# Coordinated hand reach · 0.11.2

[Install the extension](../motion_tools-0.19.0.zip) from Preferences → Add-ons → Install from Disk. Open [the Zero Point comparison](../Zero-Point-Coordinated.blend). This file already has coordinated reach enabled. New scenes start with geometry.

## Compare the same reach

1. Press Space to play the 25-frame edit. Stop on frame 13.
2. In the Action Editor switch between **Compare | Geometry**, **Compare | Learned**, **Compare | Expanded CMU** and **Compare | Coordinated**. Each action uses the same left wrist offset of (0.04, −0.12, 0.19) Blender units. Compare the shoulder line, elbows and hips. The saved actions are independent of the current solver settings.
3. Select **Compare | Stance** to start a fresh edit. In Pose Mode press **N → Motion Tools → Auto Pose**. Select a hand, enable **Learned reach** and **Coordinated body**, then click **Drag to Pose**. X, Y and Z constrain motion. Escape restores the starting pose. Click to key the edit on an action copy.
4. Use **Learned mix** for the amount of assistance, **Body follow** for hip response and **Spine lean** for torso rotation. Keep **Learned knee swivel** off for ordinary use. The knees still bend through IK. Enabling swivel also rotates the knee pole targets.

![Coordinated Auto Pose controls in Blender](coordinated.png)

## What changes

The [model adapter](../motion_tools/body.py) accepts the [34 reach features](PROPOSALS.md). A 48-unit tanh layer feeds 13 outputs. Three describe COG translation, three describe torso tilt, three describe shoulder rotation relative to that tilt and four describe signed changes in the elbow and knee bend planes. Hand direction is normalized for inference. The adapter rescales outputs by normalized drag length. It applies body follow and lean outside the network.

The [solver](../motion_tools/posing.py) rotates spine_01 and spine_03, translates CTRL_COG and moves pole targets around the shoulder-to-wrist and hip-to-ankle axes. Foot and opposite wrist targets stay pinned. It projects body movement into the reach of all four limbs. The controls need full IK, a local editable action, unlocked quaternion spine rotations and editable pole locations on the Zero Point rig. It does not generate finger motion, independent clavicle motion, head tracking or a new footstep.

**Pose match** is a similarity weight, not a success probability. It compares the normalized start pose to 512 training references. A root mean square coordinate distance up to 0.15 gets full weight. Above 0.38 the solver uses geometry. In between, the weight decreases smoothly. Assistance also fades between 0.24 and 0.32 armature units of drag. Invalid responses, failed reach or endpoint checks, and excessive new elbow or knee bend trigger a geometric retry. If geometry cannot reach the target either, reduce the drag. Collision review and terrain fitting remain separate.

## Results on Blender 5.2.2 LTS

| Check | Measured result |
|---|---|
| Training set | 155,332 examples after mirroring and duplicate filtering |
| Test set | 64,094 overlapping pairs from subjects 14 and 15, excluded from training |
| Raw normalized COG prediction error | Geometry 0.035855, previous expanded model 0.030730, coordinated model 0.025069 |
| Vault after constrained IK, mean COG error | Geometry 0.079939 BU, half mix 0.080955 BU, full mix 0.083800 BU |
| Wrist and ankle target drift | Under 0.000061 BU on 120 preview increments per backend |
| Planted feet | Peak sole drift 0.0000024 BU across twelve sole probes and eighty previews |
| Preview timing | About 3.0 ms median NumPy and 3.3 ms ONNX CPU in one local run, excluding viewport refresh |
| Model parity | Largest ONNX versus NumPy response difference below 0.000001 after rescaling |

The held-out COG error fell about 30% against the geometric prior before constraints. On Vault, full mix was closer on 126 of 234 edits but had higher average error. All 234 edits succeeded in all three modes. The solver retried 28 of the 468 assisted attempts with geometry because of bend limits. Vault moves several limbs together, whereas each benchmark edit pins three endpoints. These comparisons measure body-position agreement, not perceived animation quality.

The [held-out measurements](../evidence/body-comparison.json) compare rotations against making no change. Mean torso error dropped from 0.03213 to 0.03027 radians, shoulder error from 0.04598 to 0.04454 and elbow swivel error from 0.07118 to 0.07000. Knee swivel error rose from 0.02738 to 0.02810. This is why learned knee swivel is opt-in. The comparison is between raw predictions and extracted targets. It is not a measurement of final mesh quality or a comparison with an animator.

## Source data and reproduction

The source was the [CMU Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/) supported by NSF grant 0196217, using the [public BVH conversions](https://github.com/una-dinosauria/cmu-mocap/tree/master/data) and [index](https://github.com/una-dinosauria/cmu-mocap/blob/master/cmu-mocap-index-text.txt). See the [21 source hashes and splits](../evidence/body-sources.json) and [per-clip measurements](../evidence/body-metrics.json). Original BVH files are excluded from the kit. The kit includes the [normalized pairs](../training-data/body-pairs.npz) for local reproduction. Respect the original source terms.

[Extraction](../tests/body_pairs.py) uses the flat Zero Point stance and [retargeting workflow](TRAINING.md). It skips the initial ten frames, filters invalid endpoints and overlaps, and compares frames up to eight samples apart. The other endpoints may move up to 0.08 rig units in the source. Torso tilt comes from the hips and shoulder midpoint. Shoulder rotation comes from the shoulder line after tilt. Swivels use transported bend directions. Near-straight or rapidly changing limb axes receive zero swivel labels. Pairs are correlated and mirrored samples are derived data. The split is by performer before augmentation. The older 37-column approval files do not contain the new rotation labels and are kept separate.

The [trainer](../tests/train_body.py) reads the included 47-column archive or a directory of extracted mtNN_NN.npz files. It writes to a new directory and never installs weights automatically. The extension contains [ONNX](../motion_tools/body.onnx) and [NumPy weights plus reference poses](../motion_tools/body.npz). Both files are required for the optional ONNX mode because pose matching uses the same reference set. Auto Pose runs locally with NumPy when ONNX Runtime is absent.

Run these commands from the extracted kit. The first command retrains from the shipped archive. The tests exercise the packaged weights and saved demo.

```bash
uv run --no-project --with numpy==2.5.3 --with onnx==1.24.0 --with onnxruntime==1.32.0 python tests/train_body.py training-data/body-pairs.npz body-candidate
blender -b --factory-startup --command extension validate motion_tools-0.19.0.zip
blender -b --factory-startup -Y Zero-Point-Coordinated.blend --python-exit-code 1 -P tests/body_package.py
blender -b --factory-startup -Y Zero-Point-Terrain.blend --python-exit-code 1 -P tests/body_stance.py
blender -b --factory-startup -Y Zero-Point-Terrain.blend --python-exit-code 1 -P tests/vault_benchmark.py -- --body
```

To check a compatible ONNX installation, append `-- /path/to/site-packages` to the body_package command. The [interactive test](../tests/body_view.py) uses a separate Blender window with event simulation enabled to verify cancel and confirm.
