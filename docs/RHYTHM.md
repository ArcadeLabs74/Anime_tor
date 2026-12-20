# Coordinated motion · 0.18.0

## Play or edit

Install [the extension](../motion_tools-0.21.0.zip) in Blender 5.2 through Preferences → Add-ons → Install from Disk. Open [Walk](../Zero-Point-Rhythm-Walk.blend), [Run](../Zero-Point-Rhythm-Run.blend) or [Jump and landing](../Zero-Point-Rhythm-Jump.blend). Press Space to play the coordinated action.

To reproduce the pass, select the original in the Action Editor. Choose **Walk | Locomotion**, **Run | Corrected** or **Jump | Gravity corrected**. Use **N → Motion Tools → Natural Motion**, set the timeline range, enable **Coordinate full body** and click **Natural Motion on Copy**. Enable terrain only for the walk. Select the original again before trying different settings to avoid stacking corrections.

- **Arm swing** blends wrist targets and elbow guides. **Relax hands** turns the palms and curls the fingers.
- **Hip and shoulder motion** sets pelvis sway, opposing torso rotation and forward lean. **Weight transfer** adjusts support, flight tuck and landing compression.
- **Heel and toe roll** changes foot rotation around sampled heel and toe pivots. **Speed smoothing** eases forward center movement.

The coordinated option is off by default. Use a keyed, upright, forward-moving Zero Point rig with editable quaternion rotations, arm poles, fingers and independent IK targets. Avoid actions with intentional hand contacts. The pass can replace those gestures. Use a separate range for each motion type. An airborne interval of at least a quarter second selects the jump behavior for the range.

## Review

[Walk](rhythm-walk.mp4) · [Run](rhythm-run.mp4) · [Jump and landing](rhythm-jump.mp4)

The three columns show the previous Natural Motion action, the coordinated pass and a retimed CMU take on Zero Point. Each video cycles through side, front and rear at half speed, sampling every second frame. The camera follows travel. CMU uses a separate flat reference view. The walk demo crosses steps and the jump travels farther than the reference.

Mean error against the retargeted reference, previous → coordinated

| Motion | Wrist position relative to shoulder in Blender units | Elbow bend | Knee bend | Foot pitch |
|---|---:|---:|---:|---:|
| Walk | 0.091 → 0.073 | 8.06° → 7.60° | 14.03° → 14.20° | 20.45° → 19.56° |
| Run | 0.128 → 0.087 | 6.74° → 5.44° | 25.38° → 25.42° | 24.14° → 22.50° |
| Jump including recovery | 0.396 → 0.111 | 27.95° → 6.48° | 33.16° → 29.82° | 22.62° → 16.13° |
| Landing, jump frames 31–45 | 0.350 → 0.105 | 28.91° → 5.39° | 5.08° → 4.70° | 18.53° → 17.57° |

[Detailed results](rhythm-results.json) average both sides at integer frames. Wrist distances are Euclidean and angle differences are absolute. CMU 02_01 starts at frame 17. For 02_03 the script maps demo frames 1, 11, 21, 31, 41 to 5, 10, 21, 32, 41. For 02_04 it maps 1, 8, 13, 31, 36, 45 to 1, 16, 25, 42, 49, 71. The same recordings guided tuning. These are comparisons on the development examples. They cannot establish how the pass generalizes.

Walk and run knee errors increased slightly. The run still takes short steps, and the forward jump retains more knee tuck than the vertical reference. All 151 demo frames passed the sampled joint checks and kept the previous contact flags. The largest horizontal movement between adjacent frames of one sole sample within 0.003 units of the surface in both frames was 0.000143 units or less. This measure misses subframe motion, cumulative slip and changes of pivot.

## Implementation and verification

The [motion rules](../motion_tools/rhythm.py) filter foot separation and support. Running arms anticipate foot advance. Jump arms follow a backswing, push, flight and landing schedule. The [bake](../motion_tools/natural.py) updates torso and foot controls before solving arms at the evaluated shoulders, then aligns hands. It retries with reduced strength on joint, IK or clearance failures and restores the source on rejection. These are procedural controls informed by [CMU recordings](../motion-library/README.md). No new model is required.

Run from the project root with Blender 5.2 and FFmpeg. The demo script replaces the generated scenes. The capture script opens temporary Blender windows.

```bash
export ALSOFT_DRIVERS=null
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.21.0.zip
blender -b --factory-startup -Y --python-exit-code 1 -P tests/rhythm_demo.py
blender -b --factory-startup -Y --python-exit-code 1 -P tests/rhythm_package.py
for kind in Walk Run Jump; do
  blender --factory-startup -Y -p 50 50 1120 860 "$PWD/Zero-Point-Rhythm-$kind.blend" -P "$PWD/tests/rhythm_view.py" -- /tmp/rhythm18
done
bash tests/rhythm_video.sh /tmp/rhythm18
python3 tests/release_kit.py
```
