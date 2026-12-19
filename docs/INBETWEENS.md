# Inbetween Poses · Motion Tools 0.12.0

[Watch the step comparison](step-comparison.mp4) at one-third speed. The left take holds the starting pose until frame 17. The middle take moves linearly. The right take combines a learned curve, easing and a separate foot lift.

## Try the step

Install [Motion Tools](../motion_tools-0.18.0.zip) via Preferences → Add-ons → Install from Disk. Open [Zero Point Inbetweens](../Zero-Point-Inbetweens.blend). Space plays **Step | Learned**. Choose **Step | Two keys** in the Action Editor to regenerate it.

1. Select the Zero Point armature. Move to frame 9. In the 3D View press **N → Motion Tools → Inbetween Poses**.
2. Click **Find Surrounding Keys**. Check start 1 and end 17. The button finds the nearest supported key at or before the playhead and the next key after it.
3. Click **Preview Inbetweens**. Play or scrub the action copy. Look at the left shoe on frame 9 and the right shoe throughout the step.
4. **Keep Editable Action** retains the copy and original. Adjust individual breakdowns in the Dope Sheet or Graph Editor. **Discard Preview** returns to the source if the preview is active and removes an unused trial. Keep the preview before making edits you want to save.

![Inbetween controls](inbetweens.png)

![Preview with a planted foot](between-preview.png)

For a two-foot stance, open [Zero Point Coordinated](../Zero-Point-Coordinated.blend) and try the same steps from frame 7. The tool finds the interval from 1 to 13.

## Controls

| Setting | Effect |
|---|---|
| Learned arc | Blends in the network’s curved path. A preview can reduce this to half or zero to stay within reach. |
| Ease in and out | Blends linear time toward smoothstep. The demo uses 65%. The two keyed frames set the duration. |
| Step lift | Minimum extra height at mid-swing for an ankle moving horizontally by over 0.035 rig units. The demo uses 0.105. Set zero for sliding or airborne moves. |
| Check planted feet | Compares six world-space points per foot at both ends. If they match within 0.0005 Blender units, the tool skips arc and lift on that foot and checks every generated frame within 0.0006 BU of the initial samples. |
| Replace interior keys on copy | Off by default. Enable only when the existing breakdowns on supported channels may be replaced in the new action. |

For a linear baseline set arc, easing and lift to zero. To isolate the model’s effect, change only the arc. In the saved step the model changed a sampled position by at most 0.00727 BU relative to the same ease and lift. Most of the visible shoe clearance comes from **Step lift**.

## Scope and safeguards

The [operator](../motion_tools/between.py) handles one interval of 2–120 frames. Both ends need a supported control key. Key the complete intended poses for best results. Use a stationary root with body motion on CTRL_COG, a local editable single-layer action, no active NLA, full arm and leg IK, unlocked edited channels and compatible quaternion signs. Disable weapon follow. The pass interpolates the body, four IK controls, pole locations, spine and pelvis controls. Rotations use spherical interpolation. Other animation, including fingers and toe channels, remains on the copy.

The solver checks the evaluated bone matrices at both endpoints, wrist and ankle reach at each whole frame and any detected planted soles. A rejected trial is removed and the original action and time restored. It writes editable linear breakdown keys on changed channels at integer frames. Inspect subframes and neighboring curves before delivery. It does not reconstruct missing contact schedules, detect obstacles, plan a path over stairs, or guarantee collision-free motion. Existing [terrain](TERRAIN.md) and [collision](DYNAMICS.md) tools are separate.

## Training and results

The new [network](../motion_tools/arc.npz) learns two three-dimensional cubic correction coefficients per joint. [Feature code](../motion_tools/arc.py) uses joint type, duration, initial joint position relative to the hips, displacement and hip displacement. Right limbs are reflected into left-side coordinates. A 48-unit tanh layer maps 13 input features to 6 outputs. Each correction vanishes at the endpoints. Coefficient size is capped relative to joint travel and leg length. For identical endpoints it predicts no displacement. The extension uses NumPy locally. The [ONNX export](../motion_tools/arc.onnx) was verified separately.

The [motion sources](../evidence/arc-sources.json) are 21 [CMU Graphics Lab](https://mocap.cs.cmu.edu/) clips using the [BVH conversions](https://github.com/una-dinosauria/cmu-mocap/tree/master/data) described in the [previous guide](COORDINATED.md). The extractor samples the hip, wrists and ankles at 30 fps in leg-length units. The learner uses 83,961 moving joint windows. Subjects 14 and 15 are excluded from training. The durations are 6, 9, 12, 18 and 24 frames. Outside 0.2–0.8 seconds the network uses the nearest trained duration while the user’s endpoint timing remains unchanged.

Mean position error across interior frames and five joints on 12,859 overlapping test windows is shown below. The aggregate weights windows by their number of interior frames. These are source-track comparisons before the artistic lift, extra easing and Blender validation.

| Method | Mean error in leg lengths |
|---|---:|
| Linear | 0.067941 |
| Smoothstep | 0.068301 |
| Learned cubic | 0.066977 |

The learned curve reduced this metric by 1.42% relative to linear. This is a modest aggregate improvement. Individual motions can favor simpler interpolation. [Per-clip results](../evidence/arc-metrics.json) include the ONNX comparison.

The [Blender regression test](../tests/between_package.py) reopened the 17-frame demo, verified 15 breakdown frames and unchanged endpoints, and measured peak planted sole drift of 0.000041 BU. The separate coordinated reach check found two locks and 0.000003 BU peak drift. Tests also covered preview cancellation, forced rejection, source retention and replacement of intermediate keys. The [viewport test](../tests/between_view.py) exercised preview and discard in Blender 5.2.2 LTS.

## Reproduce from the extracted kit

The first command trains a separate candidate from the [normalized tracks](../training-data/arc-tracks.npz). Use a new output directory. The final two optional commands open a temporary Blender window and regenerate the illustrations and video. They require an existing empty directory for the PNG sequence, FFmpeg and a font named DejaVu Sans.

```bash
uv run --no-project --with numpy==2.5.3 --with onnx==1.24.0 --with onnxruntime==1.32.0 python tests/train_arc.py training-data/arc-tracks.npz arc-candidate
blender -b --factory-startup --command extension validate motion_tools-0.18.0.zip
blender -b --factory-startup -Y Zero-Point-Inbetweens.blend --python-exit-code 1 -P tests/between_package.py
blender --factory-startup -Y -p 50 50 1400 940 "$PWD/Zero-Point-Inbetweens.blend" -P "$PWD/tests/between_view.py" -- /tmp/step-frames
bash tests/step_video.sh /tmp/step-frames
```
