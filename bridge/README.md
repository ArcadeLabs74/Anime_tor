# Live AutoPosing reach training

For the prepared offline full-body and hand jobs see the [overnight instructions](overnight/README.md). The rest of this page covers the earlier wrist experiment.

This experiment trains a new Motion Tools coordinated hand reach network from random initialization. The bridge uses the local script service included with Cascadeur 2026.3.2. No original Cascadeur weights are read. The runner opens UE5 Manny in a temporary tab and restores the previous tab after the job. Each trial changes both wrist positions, holds both feet, then moves one wrist. It measures the response at frame zero and rolls back. The temporary examples stay in Cascadeur's memory. Only model parameters and aggregate metrics return to the client.

## Run it again on Linux

Start one Cascadeur instance with its built-in **MCP → Start script server** command. Alternatively launch it as below. Use an idle session and leave the scratch tab alone until training finishes. The local service executes Python, so stop it from the MCP menu when done. Use a license appropriate to your use. See the [Cascadeur agreement](https://cascadeur.com/agreement).

```bash
CASCADEUR_MCP_AUTOSTART=1 ~/.local/opt/cascadeur/cascadeur-linux/cascadeur
```

From this project root in another terminal, choose an unused output directory. This uses the release ZIP, the training archive, the shipped body model, and the trainer in tests. Verification also needs Blender 5.2 and the original Coordinated and Terrain demos.

```bash
uv run --no-project --python 3.12 --with numpy==2.5.3 --with onnx==1.24.0 --with onnxruntime==1.32.0 python bridge/train.py my-reach
python3 bridge/verify.py my-reach
```

For a short smoke test append `--batches 2 --holdout 1 --batch-size 24` to the training command. For a full run the defaults are 32 training batches and 6 evaluation batches, each with 32 distinct random trials. A lost connection before the fit completes requires a new run. If packaging alone fails after live.json and body.npz have been written, use the same uv environment with `python bridge/package.py my-reach`. This recomputes the validation report without collecting again.

## What the model learns

The 34 inputs and 13 responses use the existing [coordinated reach adapter](../docs/COORDINATED.md). The sampling code maps Cascadeur's Y-up mannequin to the add-on's Z-up axes. It uses the pelvis and spine_02 controllers as approximations for the Zero Point COG and spine pivot. Trials fail if a pin or target misses by over 0.5% of arm length, the torso or shoulder turns over 0.45 radians, or the displacement falls outside the accepted range.

Only training trials are mirrored. Each of 1,800 optimizer updates uses 192 CMU training examples and 64 live or mirrored responses, sampled with replacement. The 512 reference poses for the familiarity check come from CMU training data only. The shipped weights are used solely for comparison. Separate random trials on the same mannequin test similar edits. The CMU test set uses held-out performers. Scores measure raw prediction errors before pinned IK. They do not establish generalization to other characters or animation quality.

## Try the result

Open Zero-Point-Bridge.blend and compare **Compare | Coordinated** with **Compare | Previous 0.19.0** at frame 13. The baked comparison works without installation. For new edits, install the candidate ZIP in a separate Blender profile, enable **Learned reach** and **Coordinated body**, and select a hand in Auto Pose. The ZIP uses the existing motion_tools ID and will replace that extension if installed into the same profile. The original 0.19.0 release remains available in the project.

## First measured run

[Candidate package](../reach-candidate/motion_tools-0.19.1.zip) · [Baked example](../reach-candidate/Zero-Point-Bridge.blend) · [Training report](../reach-candidate/metrics.json) · [Blender checks](../reach-candidate/blender.log)

From a running Cascadeur session, the bridge took 143.493 seconds including 1.448 seconds for preparation and fitting inside Cascadeur. This excludes app startup and the separate Blender tests. Out of 1,216 trials, 1,014 trained the model, 189 were held out and 13 failed filters. CMU contributed 155,332 training rows and 64,094 evaluation rows. No live samples were saved as an animation or a dataset.

| Held-out mean error | Shipped 0.19.0 | Candidate 0.19.1 |
|---|---:|---:|
| Cascadeur pelvis shift, arm lengths | 0.03571 | 0.02563 |
| Cascadeur torso rotation, radians | 0.04124 | 0.03145 |
| Cascadeur shoulder rotation, radians | 0.10629 | 0.05510 |
| Cascadeur swivel, mean absolute radians | 0.08949 | 0.05483 |
| CMU body shift, arm lengths | 0.02507 | 0.02627 |
| Vault body position after IK, Blender units at full mix | 0.08380 | 0.08516 |

The new model matches these mannequin trials better. Retain the earlier version for general use. On Vault, geometry alone averaged 0.07994 BU. All 234 edits succeeded at each strength. Of 468 assisted attempts, 102 used fallback geometry, including 74 outside the reference poses and 28 exceeding bend limits. Maximum ONNX versus NumPy difference on the CMU test set was 2.09e-7. Both hand tests and planted-foot checks passed. Blender reported a thumbnail-cache write error while saving the demo. Reopening the saved scene and matching its keyed pose passed.
