# Learned hand reach · Motion Tools 0.11.0

The experimental option predicts how far the body should follow a dragged hand. The existing geometric solver still computes spine lean, limits reach and checks all four wrist and ankle targets. **Start with geometry for general animation.** The learned option is useful for comparing another body response.

## Try it in Blender

1. Install [the extension](../motion_tools-0.21.0.zip) through Preferences → Add-ons → Install from Disk. Open [Zero Point Learned](../Zero-Point-Learned.blend). Play the 25-frame clip and pause at frame 13.
2. In the Action Editor, switch between **Compare | Geometry** and **Compare | Learned**. Watch the hips and torso. Both actions reach the same wrist target. **Compare | Stance** is the unedited starting pose.
3. For your own edit select the Zero Point armature in Pose Mode. Press **N → Motion Tools → Auto Pose**, then choose **Left hand** or **Right hand**. Enable **Learned reach (experimental)**. The demo opens with full mix. New scenes default to geometry with a 50% mix available.
4. Click **Drag to Pose**. Move the pointer and use X, Y or Z to constrain the drag. The viewport header identifies the active method. Escape restores the pose. Click to key an action copy. **Enter Offset** accepts an exact displacement. The demo uses (0.04, −0.12, 0.19) BU.
5. Lower **Learned mix** to reduce the suggestion. **Body follow** still sets overall responsiveness. Keep both leg and arm IK pairs at full strength and disable weapon follow. See [Auto Pose](AUTO_POSE.md) for rig constraints.

![Learned hand drag in Blender](learned.png)

## What the model learned

The [extractor](../tests/reach_data.py) reads the local Zero Point rig from [the terrain example](../Zero-Point-Terrain.blend). It measures forward and backward transitions one to eight frames apart. Training used 800 overlapping transitions from Ledge_Grab (160), Ledge_Climb (330) and Mantle (310). Ledge_Hang produced no eligible transitions. Vault was excluded from training. The dataset contains very little lateral body motion. It represents climbing and grabbing, with few examples of everyday reaches.

The [network](../tests/train_reach.py) takes the [34-value pose vector](PROPOSALS.md), uses 24 tanh hidden units and predicts three sigmoid gains multiplied by the hand displacement. This anchors zero movement at zero. The follow and lean input weights are fixed at zero. Follow is applied in the adapter and lean in the IK solver. Each axis can only follow its own direction. This limits sideways counterbalance. This is a small body-shift predictor, not a full-body generator or an inbetweening model.

The [adapter](../motion_tools/learned.py) uses the [ONNX model](../motion_tools/reach.onnx) if Blender can import ONNX Runtime and initialize its CPU session. Otherwise it uses [the same weights](../motion_tools/reach.npz) with NumPy. The ZIP includes both models. The runtime itself is optional and was tested from a temporary directory. No downloads occur when posing. Suggestions fade toward geometry from 0.24 to 0.32 armature units. Invalid predictions, failed inference and rejected suggested previews trigger a geometric retry. Unreachable geometry can still fail. Terrain and collision passes remain separate.

## Evidence and limitations

The [held-out test](../tests/vault_benchmark.py) measures distance from the solved COG control to its recorded future position. Each edit uses one observed hand displacement while pinning the other three endpoints. The original animation can move all four limbs, so this is an imperfect proxy for pose quality.

| Method | Mean COG error in BU | Successful edits |
|---|---:|---:|
| Geometry | 0.079939 | 234 / 234 |
| 50% learned | 0.090210 | 234 / 234 |
| 100% learned | 0.101967 | 234 / 234 |

Full mix was closer than geometry on 57 edits. It increased mean error by about 28%. No animator preference study has been performed. Future training should use varied, deliberately authored single-hand edits with matching pins.

The [packaged test](../tests/learned_package.py) ran 60 increments per hand per mode. In a Blender 5.2.2 LTS run, median geometric preview took 1.42 ms and learned NumPy preview took 1.57 ms. The largest learned COG step was 0.00272 BU. Maximum learned endpoint error was 0.000040 BU or less with both backends. Timings cover pose evaluation and exclude display refresh. They vary with scene and system load. ONNX Runtime 1.32.0 and NumPy outputs differed by less than 0.000001 across all 1,034 extracted pairs. The [GUI test](../tests/learned_view.py) exercised Escape and click-to-key in a separate Blender window.

## Other approaches reviewed

[Unity Labs ProtoRes](https://github.com/Unity-Technologies/Labs/tree/main/Projects/ProtoRes/code) addresses learned inverse kinematics. Its [evaluation code](https://github.com/Unity-Technologies/Labs/blob/main/Projects/ProtoRes/code/protores/evaluation/eval_model.py) targets different benchmark skeletons. I could not verify a compatible checkpoint with permission to redistribute here. [Human Motion Diffusion Model](https://github.com/GuyTevet/motion-diffusion-model) focuses on motion generation and editing. Its repository lists MIT licensing for code. No external checkpoint or research code is bundled.

## Reproduce

Use the extracted kit. Run the first three commands to test without retraining. To test ONNX in Blender, append `-- /absolute/path/to/compatible/site-packages` to the learned package command. The path must contain packages compatible with Blender's Python. The training commands now write a separate candidate folder next to the dataset. See [expanded training](TRAINING.md) for the current workflow.

```bash
blender -b --factory-startup --command extension validate motion_tools-0.21.0.zip
blender -b --factory-startup -Y Zero-Point-Learned.blend --python-exit-code 1 -P tests/learned_package.py
blender -b --factory-startup -Y Zero-Point-Terrain.blend --python-exit-code 1 -P tests/vault_benchmark.py
blender -b --factory-startup -Y Zero-Point-Terrain.blend --python-exit-code 1 -P tests/reach_data.py -- /tmp/mt11data.npz
uv run --no-project --with numpy==2.5.3 --with onnx==1.24.0 --with onnxruntime==1.32.0 python tests/train_reach.py /tmp/mt11data.npz
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
```
