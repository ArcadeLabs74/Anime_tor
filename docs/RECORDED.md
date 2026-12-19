# Recorded motion · 0.17.0

In Blender 5.2 choose Preferences → Add-ons → Install from Disk and select [the extension](../motion_tools-0.19.0.zip). Both example options are off by default. The saved step demo enables recorded inbetweens.

## Try the controls

1. Open the [step demo](../Zero-Point-Recorded.blend) and play **Step | Recorded**. To regenerate it, select **Step | Two keys** in the Action Editor. With the armature selected open **N → Motion Tools → Inbetween Poses**. Set frames 1–17, enable **Use CMU motion examples**, adjust **Recorded arc** and preview. Check the reported strength and foot drift. Keep the editable action or discard the preview.
2. Open [Auto Pose](../Zero-Point-Auto-Pose.blend). In **N → Motion Tools → Auto Pose** choose a hand, enable **Use CMU reach examples** and use **Drag to Pose**. Try a small reach first. The example option takes precedence over learned hand suggestions. Distant reaches fall back to geometry.
3. Open the [12 takes](../Zero-Point-CMU-Library-017.blend), select the armature and choose a take under **Motion Library**. Duplicate an action before editing.

[Controls](recorded-controls.png) · [Preview](recorded-preview.png) · [Three step variants at one-third speed](recorded-comparison.mp4)

## What changed

The [local lookup](../motion_tools/recorded.py) blends six nearby examples using distance weights. The [builder](../motion-library/examples.py) normalizes motion by limb length. It stores 1,821 short intervals from 02_01, 02_03, 02_04, 15_06, 16_08 and 136_09. All 1,873 reach samples come from 15_06, so coverage is limited. Playback and posing work offline. No new neural network was trained.

For hands, the initial shoulder-relative position and requested displacement guide a bounded center-of-gravity adjustment. For inbetweens, the solver looks for similar starting poses, displacements and durations from 0.1 to 1 second. If there is no close match, turn off recorded examples or shorten the interval. Safety checks can reduce the mix to half or zero. The packaged step preview used full strength and one foot lock with peak drift of 0.000041 Blender units.

## Review and measurements

[Original flags](../motion-library/baseline.json) · [New report](../motion-library/report.json) · [Comparison data](../motion-library/comparison.json)

Across 3,212 sampled frames the revised checks flagged zero. Two take-specific edits cleared 348 previously flagged frames even with fixed axes. The overhead reach 13_10 uses adjusted elbow guidance and 49_18 limits downward foot pitch to 0.85 radians. The other 208 flags cleared because the bend check follows pelvis heading during turns and climbs. The fixed axes still flag 61 frames in 13_33, 120 in 13_35 and 27 in 16_17.

The [front, side and rear samples](../motion-library/review.png) show 13_10, 13_33, 13_35, 16_17 and 49_18 from left to right. These stills cannot establish contact quality. The climbs lack matching props. The step comparison still shows stiff arm carriage. Review full sequences before accepting naturalness.

Mean position error in Blender units on two takes excluded from the example bank

| Take | Matched intervals | Linear | Previous learned arc | Recorded |
|---|---:|---:|---:|---:|
| 16_17 | 100 | 0.04416 | 0.04374 | 0.03498 |
| 16_33 | 57 | 0.04192 | 0.04174 | 0.03096 |

The [measurement script](../motion-library/measure.py) samples intervals of 6, 10, 16 and 22 frames every four frames. It averages Euclidean error over the center of gravity, wrists and ankles at interior frames against the retargeted takes. The 157 matching intervals overlap. Weighted by interval count, recorded proposals reduced error by about 22% versus the previous learned arc. This excludes unmatched intervals, easing, lifts, inverse kinematics and contact corrections. Final animation quality and reach accuracy need separate evaluation.

## Reproduce from the project root

See [CMU attribution and preparation](../motion-library/README.md) for raw files and tracks. They are excluded from the kit. Rebuilding overwrites generated outputs.

```bash
export ALSOFT_DRIVERS=null
blender -b --factory-startup -Y --python-exit-code 1 -P motion-library/build.py
blender -b --factory-startup -Y Zero-Point-CMU-Library-017.blend --python-exit-code 1 -P motion-library/examples.py
blender -b --factory-startup --command extension build --source-dir motion_tools --output-dir .
blender -b --factory-startup --command extension validate motion_tools-0.19.0.zip
bash motion-library/verify.sh
blender -b --factory-startup -Y Zero-Point-CMU-Library-017.blend --python-exit-code 1 -P motion-library/measure.py
blender -b --factory-startup -Y --python-exit-code 1 -P tests/recorded_package.py
blender -b --factory-startup -Y Zero-Point-Inbetweens.blend --python-exit-code 1 -P tests/recorded_demo.py
mkdir -p /tmp/step17
blender --factory-startup -Y -p 50 50 1400 940 "$PWD/Zero-Point-Recorded.blend" -P "$PWD/tests/recorded_view.py" -- /tmp/step17
bash tests/recorded_video.sh /tmp/step17
python3 tests/release_kit.py
```
